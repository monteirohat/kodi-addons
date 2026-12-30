"""The state of the server, shared by the service, which runs it, and the window, which shows it: whether it runs, on
which port, why it could not start, and the last calls of the assistant. Kept in state.json in the profile, written by
the service only."""

import json
import os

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
