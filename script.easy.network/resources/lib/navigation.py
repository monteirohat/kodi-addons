"""Requests to show a screen of Easy Network, made by the AI assistant of Easy AI or by starting Easy Network while it
is open, and how the Easy Network on screen takes them. Easy Network runs once: a start while it is open passes its
request to the one on screen, rather than opening a second one over it.

A request is JSON with an action and its details, see MainWindow.handle in gui.py. It waits in a property of the home
window, REQUEST_PROPERTY, and a notification of Kodi, sent with JSONRPC.NotifyAll, tells the Easy Network on screen.
Kodi hands the notification to its Listener on the thread of its windows, while that thread waits in one of them. Kodi's
keyboard and questions, opened by the modal of a device, keep that thread waiting until they close, so send first
closes them when they are open over Easy Network. The modal of a device is closed by the main window, see
MainWindow.take_request.
"""

import json
import time

import xbmc
import xbmcgui

ADDON_ID = "script.easy.network"
HOME_WINDOW = 10000
# Set while Easy Network is open, and the id of its main window once it shows.
RUNNING_PROPERTY = ADDON_ID + ".running"
WINDOW_PROPERTY = ADDON_ID + ".window"
REQUEST_PROPERTY = ADDON_ID + ".request"
NOTIFICATION = "request"
# The windows of Easy Network, by their files.
WINDOWS = ("script-easy-network-main.xml", "script-easy-network-device.xml")
# Kodi's own dialogs that Easy Network opens and waits for: the keyboard and the questions.
DIALOGS = ("virtualkeyboard", "yesnodialog")
# A request not taken after this many seconds, as one left by an Easy Network that closed meanwhile, is dropped.
REQUEST_SECONDS = 60
# Words of RunScript(script.easy.network,<name>=<value>,...) and the details of the request they give.
ARGUMENTS = {"filter": "filter", "device": "device"}


def home():
    return xbmcgui.Window(HOME_WINDOW)


def from_arguments(arguments):
    """The request of the arguments of RunScript, as filter=new, or device=192.168.0.20. None without any."""
    request = {}
    for argument in arguments or ():
        name, equals, value = argument.partition("=")
        if equals and name in ARGUMENTS and value:
            request[ARGUMENTS[name]] = value
    if not request:
        return None
    request["action"] = "device" if "device" in request else "main"
    return request


def state():
    """"closed", "starting" while Easy Network opens and before its window shows, or "open". An Easy Network that ended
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
    """Close Kodi's own dialogs open over a window of Easy Network, which keep it from taking a request."""
    if not any(xbmc.getCondVisibility("Window.IsVisible(%s)" % name) for name in WINDOWS):
        return
    for name in DIALOGS:
        if xbmc.getCondVisibility("Window.IsActive(%s)" % name):
            xbmc.executebuiltin("Dialog.Close(%s,true)" % name, True)


def send(request):
    """Pass a request to the Easy Network on screen, or to the one opening, which takes it once its window shows."""
    close_dialogs()
    home().setProperty(REQUEST_PROPERTY, json.dumps(dict(request, time=time.time())))
    ring()


def ring():
    """Tell the Easy Network on screen that a request waits."""
    call = {"jsonrpc": "2.0", "id": 1, "method": "JSONRPC.NotifyAll",
            "params": {"sender": ADDON_ID, "message": NOTIFICATION}}
    xbmc.executeJSONRPC(json.dumps(call))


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


def opened():
    home().setProperty(RUNNING_PROPERTY, "open")
    home().clearProperty(WINDOW_PROPERTY)


def on_top(window_id):
    """Note the id of the main window of Easy Network."""
    home().setProperty(WINDOW_PROPERTY, str(window_id))


def to_front():
    """Show the main window of Easy Network again when another one is in front of it, as after the Home key."""
    window_id = home().getProperty(WINDOW_PROPERTY)
    if window_id and str(xbmcgui.getCurrentWindowId()) != window_id:
        xbmc.executebuiltin("ActivateWindow(%s)" % window_id, True)


def closed():
    """Forget the window and the request, when Easy Network closes."""
    window = home()
    for name in (RUNNING_PROPERTY, WINDOW_PROPERTY, REQUEST_PROPERTY):
        window.clearProperty(name)


class Listener(xbmc.Monitor):
    """Hands the requests to the window. Made on the thread of the windows, so Kodi calls it there."""

    def __init__(self, take_request):
        super().__init__()
        self.take_request = take_request

    def onNotification(self, sender, method, data):
        if sender == ADDON_ID and method.rpartition(".")[2] == NOTIFICATION:
            self.take_request()
