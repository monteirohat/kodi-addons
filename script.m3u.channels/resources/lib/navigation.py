"""Requests to show a screen of Easy Channel, made by the AI assistant of Easy AI or by starting Easy Channel while it is
open, and how the Easy Channel on screen takes them. Easy Channel runs once: a start while it is open passes its request
to the one on screen, rather than opening a second one over it.

A request is JSON with an action and its details, see MainWindow.handle in gui.py. It waits in a property of the home
window, REQUEST_PROPERTY, and a notification of Kodi, sent with JSONRPC.NotifyAll, tells the Easy Channel on screen.
Kodi hands the notification to its Listener on the thread of its windows, while that thread waits in one of them. One of
Kodi's own dialogs, as the keyboard of the search or a confirmation, keeps that thread waiting until it closes, so send
first closes the ones open over Easy Channel. Its own windows over the list, as the TV player or the list manager, are
closed by the list, see MainWindow.take_request.

A request names a channel by a digest of its address, which may hold a password, as any add-on can read the properties
of the home window.
"""

import hashlib
import json
import re
import time
import unicodedata

import xbmc
import xbmcgui

from resources.lib.tv_menu import ADDON_ID, RUNNING_PROPERTY

HOME_WINDOW = 10000
REQUEST_PROPERTY = ADDON_ID + ".request"
# The id of the full window of Easy Channel on top, the list or the TV player, once it shows.
WINDOW_PROPERTY = ADDON_ID + ".window"
NOTIFICATION = "request"
# The windows of Easy Channel, by their files.
WINDOWS = ("script-m3u-channels-main.xml", "script-m3u-channels-player.xml", "script-m3u-channels-manager.xml",
           "script-m3u-channels-repos.xml")
# Kodi's own dialogs that Easy Channel opens and waits for: the keyboard, lists to choose from, confirmations, menus, the
# file browser and the settings.
DIALOGS = ("virtualkeyboard", "numericinput", "selectdialog", "yesnodialog", "contextmenu", "okdialog", "filebrowser",
           "addonsettings")
# A request not taken after this many seconds, as one left by an Easy Channel that closed meanwhile, is dropped.
REQUEST_SECONDS = 60
# Words of RunScript(script.m3u.channels,<name>=<value>,...) and the details of the request they give.
ARGUMENTS = {"screen": "action", "group": "group", "special": "special", "query": "query"}


def home():
    return xbmcgui.Window(HOME_WINDOW)


def normalized(text):
    """Text to compare names: without accents, case or punctuation."""
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def channel_key(channel_id):
    """The name of a channel in a request."""
    return hashlib.sha256(channel_id.encode("utf-8")).hexdigest()[:20]


def from_arguments(arguments):
    """The request of the arguments of RunScript: "play" and the id of a channel, or words such as screen=lists, or
    screen=channels and group=Sports. None without any."""
    arguments = list(arguments or ())
    if len(arguments) >= 2 and arguments[0] == "play":
        return {"action": "play", "channel": channel_key(arguments[1])}
    request = {}
    for argument in arguments:
        name, equals, value = argument.partition("=")
        if equals and name in ARGUMENTS:
            request[ARGUMENTS[name]] = value
    if request and "action" not in request:
        request["action"] = "search" if "query" in request else "channels"
    return request or None


def state():
    """"closed", "starting" while Easy Channel opens and before its window shows, or "open". An Easy Channel that ended
    without clearing its properties counts as closed."""
    window = home()
    if not window.getProperty(RUNNING_PROPERTY):
        return "closed"
    window_id = window.getProperty(WINDOW_PROPERTY)
    if not window_id:
        return "starting"
    try:
        # Raises when no window has that id.
        xbmcgui.Window(int(window_id))
    except Exception:
        return "closed"
    return "open"


def close_dialogs():
    """Close Kodi's own dialogs open over a window of Easy Channel, which keep it from taking a request."""
    if not any(xbmc.getCondVisibility("Window.IsVisible(%s)" % name) for name in WINDOWS):
        return
    for name in DIALOGS:
        if xbmc.getCondVisibility("Window.IsActive(%s)" % name):
            xbmc.executebuiltin("Dialog.Close(%s,true)" % name, True)


def send(request):
    """Pass a request to the Easy Channel on screen, or to the one opening, which takes it once its window shows."""
    close_dialogs()
    home().setProperty(REQUEST_PROPERTY, json.dumps(dict(request, time=time.time())))
    ring()


def ring():
    """Tell the Easy Channel on screen that a request waits."""
    call = {"jsonrpc": "2.0", "id": 1, "method": "JSONRPC.NotifyAll",
            "params": {"sender": ADDON_ID, "message": NOTIFICATION}}
    xbmc.executeJSONRPC(json.dumps(call))


def waiting():
    """Whether a request waits, so what keeps the window busy, as checking a group, stops for it."""
    return bool(home().getProperty(REQUEST_PROPERTY))


def take():
    """The request that waits, once, or None."""
    window = home()
    text = window.getProperty(REQUEST_PROPERTY)
    if not text:
        return None
    window.clearProperty(REQUEST_PROPERTY)
    try:
        request = json.loads(text)
    except ValueError:
        return None
    if not isinstance(request, dict) or not 0 <= time.time() - request.get("time", 0) < REQUEST_SECONDS:
        return None
    return request


def on_top(window_id):
    """Note that window_id, a full window of Easy Channel, is the one on top of the others of Easy Channel."""
    home().setProperty(WINDOW_PROPERTY, str(window_id))


def to_front():
    """Show again the full window of Easy Channel on top, when another one is in front of it, as after the Home key, or
    Kodi's own full screen player, opened with Menu in the TV player. Whether it shows."""
    window_id = home().getProperty(WINDOW_PROPERTY)
    if not window_id or str(xbmcgui.getCurrentWindowId()) == window_id:
        return True
    xbmc.executebuiltin("ActivateWindow(%s)" % window_id, True)
    # Kodi refuses it under a modal dialog of another add-on.
    return str(xbmcgui.getCurrentWindowId()) == window_id


def clear():
    """Forget the window and the request, when Easy Channel closes."""
    window = home()
    for name in (WINDOW_PROPERTY, REQUEST_PROPERTY):
        window.clearProperty(name)


class Listener(xbmc.Monitor):
    """Hands the requests to the window. Made on the thread of the windows, so Kodi calls it there."""

    def __init__(self, take_request):
        super().__init__()
        self.take_request = take_request

    def onNotification(self, sender, method, data):
        if sender == ADDON_ID and method.rpartition(".")[2] == NOTIFICATION:
            self.take_request()
