"""Answers the AI assistant of Easy AI (script.easy.ai), which lets an assistant such as Claude or ChatGPT
control this device. resources/mcp.json declares the tools. For each call, the service writes a request file and runs
RunScript(script.m3u.channels,mcp,<request file>), and run writes the answer in the response file the request names.

The assistant gets the names of channels, groups and lists, never their addresses, which may hold passwords.
"""

import json
import os
import re
import unicodedata

import xbmc
import xbmcgui

from resources.lib import gui, m3u, storage, tv_menu
from resources.lib.watcher import Watcher


ADDRESS = re.compile(r"(?:\b[a-z][a-z0-9+.-]*://|\bmagnet:\?)\S*", re.IGNORECASE)
# Channels named when a name matches several.
MAX_CANDIDATES = 10


class Failure(Exception):
    """What the assistant asked cannot be done. The message says why, for the assistant to tell the user."""


class Answer:
    """A result, and what to do once it is sent, as opening Easy Channel on a channel."""

    def __init__(self, result, after=None):
        self.result, self.after = result, after


def plain(value):
    return ADDRESS.sub("[address]", str(value or ""))


def normalized(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def log(message, level=xbmc.LOGINFO):
    xbmc.log("Easy Channel: assistant: %s" % message, level)


def cached_channels(item):
    """The channels of a list, from its copy on the device, so the assistant does not wait for the internet. Easy
    Channel reads the list again when it opens."""
    path = storage.cache_path(item["id"])
    if not os.path.exists(path):
        return storage.load_channels(item, storage.ADDON.getSettingInt("refresh_hours"))
    with open(path, encoding="utf-8") as source:
        return m3u.parse(source.read())


def entries():
    """The channels of the lists, as Easy Channel shows them in All channels, with their groups as shown."""
    removed = storage.get_removed()
    names = storage.get_group_names()
    found = []
    for item in storage.get_lists():
        try:
            channels = cached_channels(item)
        except Exception:
            continue
        found += [{"channel": channel, "list": item["id"], "list_name": item["name"],
                   "groups": [name for name in gui.shown_groups(channel, names) if name]}
                  for channel in channels if channel["id"] not in removed]
    return found


def describe(entry, favorites):
    return {"name": plain(entry["channel"]["name"]), "groups": [plain(group) for group in entry["groups"]],
            "list": plain(entry["list_name"]), "favorite": entry["channel"]["id"] in favorites}


def list_channels(arguments):
    query = normalized(arguments.get("query", ""))
    group = normalized(arguments.get("group", ""))
    limit = arguments.get("limit", 50)
    found = entries()
    favorites = set(storage.get_favorites())
    counts = {}
    for entry in found:
        for name in entry["groups"] or [""]:
            counts[name] = counts.get(name, 0) + 1
    chosen = [entry for entry in found
              if (not query or query in normalized(entry["channel"]["name"]))
              and (not group or any(group == normalized(name) for name in entry["groups"]))
              and (not arguments.get("favorites") or entry["channel"]["id"] in favorites)]
    result = {"total": len(found), "matching": len(chosen), "channels": [describe(entry, favorites) for entry in chosen[:limit]]}
    if not query and not group:
        result["groups"] = [{"name": plain(name), "channels": count} for name, count in counts.items() if name]
    if not storage.get_lists():
        result["note"] = "Easy Channel has no lists yet. Lists are added in Easy Channel."
    return result


def find(name, group=""):
    """The channel with a name: the one named so, or else the only one whose name starts with it or holds it. A name
    shared by channels of several lists is the same channel, and the first one is taken. Raises Failure."""
    wanted, group = normalized(name), normalized(group)
    if not wanted:
        raise Failure("Say which channel to play.")
    found = [entry for entry in entries() if not group or any(group == normalized(each) for each in entry["groups"])]
    favorites = storage.get_favorites()
    # Favorites first, as the channels the user watches.
    found.sort(key=lambda entry: entry["channel"]["id"] not in favorites)
    for test in (lambda text: text == wanted, lambda text: text.startswith(wanted), lambda text: wanted in text):
        matches = [entry for entry in found if test(normalized(entry["channel"]["name"]))]
        names = list(dict.fromkeys(normalized(entry["channel"]["name"]) for entry in matches))
        if len(names) == 1:
            return matches[0]
        if len(names) > 1:
            shown = list(dict.fromkeys(plain(entry["channel"]["name"]) for entry in matches))
            raise Failure("Several channels match %s: %s. Ask the user which one, and call again with its full name."
                          % (name, "; ".join(shown[:MAX_CANDIDATES]) + ("; ..." if len(shown) > MAX_CANDIDATES else "")))
    raise Failure("No channel is named %s. channels_list finds channels by part of their name." % name)


def play_channel(arguments):
    entry = find(arguments["name"], arguments.get("group", ""))
    home = xbmcgui.Window(10000)
    result = {"playing": plain(entry["channel"]["name"]), "list": plain(entry["list_name"])}
    if home.getProperty(tv_menu.RUNNING_PROPERTY):
        # Easy Channel is on screen, or starting: its window cannot be reached from here, so Kodi plays the channel in
        # its own full screen player, as Easy Channel would.
        result["player"] = "Kodi full screen"
        return Answer(result, lambda: play_here(entry))
    result["player"] = "Easy Channel TV player"
    return Answer(result, lambda: gui.run(["play", entry["channel"]["id"]]))


def play_here(entry):
    watcher = Watcher(lambda watched: log("%s did not play" % plain(watched["channel"]["name"])))
    try:
        watcher.play_channel(entry)
    finally:
        watcher.shutdown()
    # This watcher stops before the video starts, so the channel goes into Recent when it is asked for, as Easy Channel
    # puts it there when it starts. Easy Channel shows it in Recent the next time it builds its groups.
    storage.add_recent(entry["channel"]["id"])


TOOLS = {
    "channels_list": list_channels,
    "channels_play": play_channel,
}


def write(path, value):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False)
    os.replace(temporary, path)


def run(request_path):
    """Answer a request of Easy AI: read it, run its tool, and write the response file it names, next to it."""
    try:
        with open(request_path, encoding="utf-8") as source:
            request = json.load(source)
        response = request["response"]
        # The response goes next to the request, and nowhere else.
        if os.path.dirname(os.path.abspath(response)) != os.path.dirname(os.path.abspath(request_path)) \
                or not response.endswith(".response.json"):
            raise ValueError("unexpected response path")
    except (OSError, ValueError, KeyError, TypeError) as error:
        log("a request could not be read: %s" % error, xbmc.LOGWARNING)
        return
    tool, after = request.get("tool"), None
    try:
        if request.get("version") != 1:
            raise Failure("This version of Easy Channel does not understand the request. Update Easy Channel.")
        if tool not in TOOLS:
            raise Failure("Easy Channel has no tool %s. Update Easy Channel." % tool)
        value = TOOLS[tool](request.get("arguments") or {})
        if isinstance(value, Answer):
            value, after = value.result, value.after
        answer = {"result": value}
    except Failure as error:
        answer = {"error": str(error)}
    except Exception as error:
        log("%s failed: %s" % (tool, plain(error)), xbmc.LOGWARNING)
        answer = {"error": "Easy Channel could not do it: %s" % plain(error)}
    try:
        write(response, answer)
    except OSError as error:
        log("the answer could not be written: %s" % error, xbmc.LOGWARNING)
        return
    if after:
        after()
