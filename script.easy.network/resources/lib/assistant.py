"""Answers the AI assistant of Easy AI (script.easy.ai), which lets an assistant such as Claude or ChatGPT control this
device. resources/mcp.json declares the tools. For each call, the service of Easy AI writes a request file and runs
RunScript(script.easy.network,mcp,<request file>), and run writes the answer in the response file the request names.

network_devices answers from the devices Easy Network keeps, which its service looks for every few minutes; only before
the first search it searches, once. network_scan searches now and tells what it found. network_open answers at once:
the screen shows on the TV after the answer, in the Easy Network on screen, see navigation.py, or in one this call
opens.
"""

import json
import os
import time

import xbmc

from resources.lib import discovery, gui, kodi, navigation, store
from resources.lib.kodi import PROFILE

# A list older than this has its age said in the answer.
OLD_SECONDS = 3600


class Failure(Exception):
    """What the assistant asked cannot be done. The message says why, for the assistant to tell the user."""


class Answer:
    """A result, and what to do once it is sent, as opening Easy Network on a device."""

    def __init__(self, result, after=None):
        self.result, self.after = result, after


def log(message, level=xbmc.LOGINFO):
    kodi.log("assistant: %s" % message, level)


def scan(announce=False):
    """Search the network now. Returns (data, result, new keys). Raises Failure."""
    try:
        return kodi.run_scan(announce=announce)
    except discovery.ScanError as error:
        if "no network" in str(error):
            raise Failure("This device is not connected to a network.")
        raise Failure("The search could not be done: %s" % error)


def describe(device):
    """A device, in short."""
    found = {"name": kodi.name_of(device), "kind": kodi.kind_name(device.get("kind")), "maker": kodi.maker(device) or None,
             "ip": device.get("ip"), "online": bool(device.get("online")), "new": store.is_new(device)}
    if device.get("user_name"):
        found["named_by_user"] = True
    if not device.get("online"):
        found["last_seen"] = kodi.when(device.get("last_seen"))
    if device.get("mac"):
        found["mac"] = device["mac"]
    services = kodi.service_names(device)
    if services:
        found["services"] = services
    return found


def about(data):
    """The network and when it was last searched."""
    net = data.get("network") or {}
    found = {"network": "%s/%s" % (net["address"], net.get("prefix")) if net.get("address") else None,
             "router": net.get("gateway"), "last_search": kodi.when(data.get("last_scan")),
             "last_search_minutes_ago": int(max(0, time.time() - (data.get("last_scan") or 0)) // 60),
             "counts": store.counts(data)}
    if time.time() - (data.get("last_scan") or 0) > OLD_SECONDS:
        found["note"] = "This list is old. network_scan searches the network again."
    return found


# The tools ------------------------------------------------------------------------------------------------------------

def filter_of(arguments):
    which = arguments.get("filter") or "all"
    if which not in store.FILTERS:
        raise Failure("The filter is one of all, online, new or offline.")
    return which


def network_devices(arguments):
    which = filter_of(arguments)
    try:
        limit = max(1, min(200, int(arguments.get("limit", 50))))
    except (TypeError, ValueError):
        limit = 50
    data = store.load(PROFILE)
    if not data.get("scans"):
        # Before the first search, as just after Easy Network is installed.
        data = scan()[0]
    devices = store.ordered(data, which)
    found = about(data)
    found["filter"] = which
    found["devices"] = [describe(device) for _, device in devices[:limit]]
    if len(devices) > limit:
        found["more"] = len(devices) - limit
    return found


def network_scan(arguments):
    started = time.monotonic()
    data, result, new = scan()
    found = about(data)
    found.pop("note", None)
    found["seconds"] = round(time.monotonic() - started, 1)
    if result is None:
        found["note"] = "A search already running elsewhere in Easy Network was waited for; this is its result."
    elif result.get("light"):
        found["note"] = "Something plays, so the search did not check the services of the devices."
    found["new_devices"] = [describe(data["devices"][key]) for key in new if key in data["devices"]]
    found["online"] = [describe(device) for _, device in store.ordered(data, "online")]
    if navigation.state() == "open":
        navigation.send({"action": "refresh"})
    return found


def show(request, result):
    """Answer at once, and show the request on the TV once the answer is sent: in the Easy Network on screen, or in one
    that this call opens."""
    if navigation.state() == "closed":
        result["easy_network"] = "opens now"
        return Answer(result, lambda: gui.run(request))
    result["easy_network"] = "was open"
    return Answer(result, lambda: navigation.send(request))


def network_open(arguments):
    wanted = str(arguments.get("device") or "").strip()[:80]
    which = filter_of(arguments)
    if not wanted:
        return show({"action": "main", "filter": which}, {"screen": "devices", "filter": which})
    data = store.load(PROFILE)
    keys = store.find(data, wanted)
    if not keys:
        raise Failure("Easy Network knows no device named %s. network_devices lists the devices with their names and "
                      "addresses." % wanted)
    device = data["devices"][keys[0]]
    result = {"screen": "device", "device": describe(device),
              "note": "Back on the remote returns to the list of devices."}
    if len(keys) > 1:
        result["also_matching"] = [kodi.name_of(data["devices"][key]) for key in keys[1:6]]
    return show({"action": "device", "key": keys[0]}, result)


TOOLS = {
    "network_devices": network_devices,
    "network_scan": network_scan,
    "network_open": network_open,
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
            raise Failure("This version of Easy Network does not understand the request. Update Easy Network.")
        if tool not in TOOLS:
            raise Failure("Easy Network has no tool %s. Update Easy Network." % tool)
        value = TOOLS[tool](request.get("arguments") or {})
        if isinstance(value, Answer):
            value, after = value.result, value.after
        answer = {"result": value}
    except Failure as error:
        answer = {"error": str(error)}
    except Exception as error:
        log("%s failed: %s" % (tool, error), xbmc.LOGWARNING)
        answer = {"error": "Easy Network could not do it: %s" % error}
    try:
        write(response, answer)
    except OSError as error:
        log("the answer could not be written: %s" % error, xbmc.LOGWARNING)
        return
    if after:
        after()
