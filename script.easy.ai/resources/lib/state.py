"""The state of the server, shared by the service, which runs it, and the window, which shows it: whether it runs, on
which port, why it could not start, and the last calls of the assistant. Kept in state.json in the profile, written by
the service only.

The assistants of the service keep theirs beside it, in assistants.json and chat.json, and read the commands of the
window from the commands folder (see assistants.py): file() and command() reach them."""

import json
import os
import time
import uuid

import xbmcaddon
import xbmcvfs


ADDON_ID = "script.easy.ai"
MAX_CALLS = 20
EMPTY = {"running": False, "port": 0, "error": "", "calls": []}


FOUND = []


def path():
    """state.json in the profile. Found once: Kodi no longer knows the add-on while it is being disabled, when the
    service still writes that it stopped."""
    if not FOUND:
        FOUND.append(os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ADDON_ID).getAddonInfo("profile")), "state.json"))
    return FOUND[0]


def read():
    try:
        with open(path(), encoding="utf-8") as source:
            value = json.load(source)
    except (OSError, ValueError):
        return dict(EMPTY)
    return dict(EMPTY, **value) if isinstance(value, dict) else dict(EMPTY)


def write(value):
    target = path()
    os.makedirs(os.path.dirname(target), exist_ok=True)
    temporary = target + ".tmp"
    with open(temporary, "w", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False)
    os.replace(temporary, target)


def file(name):
    """A file of the profile, beside state.json."""
    return os.path.join(os.path.dirname(path()), name)


def read_file(name):
    """What the service wrote in a file of the profile, as a dict, empty when there is none yet."""
    try:
        with open(file(name), encoding="utf-8") as source:
            value = json.load(source)
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def command(action, **values):
    """Ask the service to do something: a file in the commands folder, which it reads a few times a second."""
    folder = file("commands")
    os.makedirs(folder, exist_ok=True)
    # Named by the time in nanoseconds, so that the service does them in the order they were asked.
    name = "%020d-%s" % (time.time_ns(), uuid.uuid4().hex[:8])
    temporary = os.path.join(folder, name + ".tmp")
    with open(temporary, "w", encoding="utf-8") as output:
        json.dump(dict(values, action=action, time=time.time()), output, ensure_ascii=False)
    os.replace(temporary, os.path.join(folder, name + ".json"))
