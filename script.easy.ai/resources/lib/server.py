"""The background service: runs the MCP server while it is turned on, on the port and with the secret key of the
settings, keeps in the settings the address to give the assistant, and in state.json what the window of Easy AI shows:
whether it runs, and the last calls of the assistant.

The server stops when Kodi quits or it is turned off, and starts again when the port or the key change. The first time
it is turned on, it makes a long random key. A key shorter than MIN_SECRET characters, as one typed by hand or a key
cleared in the settings, is replaced by a new one.

It also runs the assistants of the window, Claude Code, Codex and Antigravity (see assistants.py), whose pages, /ask,
/signin, /siri, /pair and /phone, the server serves beside /mcp. The pages of the phone, /pair and /phone, are also
served with HTTPS, on the first free port after the port of the server, once the certificate of the TV is made for its
address (see tls.py).
"""

import collections
import errno
import os
import secrets
import socket
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import addon_tools, assistants, kodi_tools, mcp, state, tls


ADDON_ID = "script.easy.ai"
HOST = "0.0.0.0"
MIN_SECRET = 24
# A new key is made of groups of letters and digits that cannot be taken for one another, so it can be read on the TV
# and typed elsewhere: 30 of them hold about 148 bits.
KEY_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"
KEY_GROUPS, KEY_GROUP_SIZE = 6, 5
# Seconds between reads of the settings, which the window of Easy AI changes, and of the address of the device, which
# may change, as when the network starts after Kodi.
CHECK_SECONDS = 2
# Seconds before a server that could not start, as on a port in use, is tried again.
RETRY_SECONDS = 30
# Ports after the port of the server that may serve HTTPS, the first free one, and seconds before trying again when
# none was.
SECURE_PORTS = 10
SECURE_RETRY_SECONDS = 300
IP_ADDRESS = kodi_tools.IP_ADDRESS
INSTRUCTIONS = ("These tools control Kodi on the TV of the user, a media center. get_status tells what plays and what "
                "the screen shows. Tools whose title starts with the name of an add-on, as Easy Movie or Easy Channel, "
                "belong to that add-on: use them for its catalog, downloads and channels, rather than pressing buttons. "
                "Ask the user before restarting Kodi or the device, and before stopping or replacing what plays when "
                "they did not ask for it. Answer in the language of the user.")


def log(message, level=xbmc.LOGINFO):
    xbmc.log("Easy AI: %s" % message, level)


class Monitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.changed = threading.Event()
        self.changed.set()

    def onSettingsChanged(self):
        self.changed.set()


def new_secret():
    return "-".join("".join(secrets.choice(KEY_LETTERS) for _ in range(KEY_GROUP_SIZE)) for _ in range(KEY_GROUPS))


def wanted(addon):
    """The settings the server runs with: (on, port, key, tools of other add-ons). Makes a key when it is on without
    one."""
    enabled = addon.getSettingBool("enabled")
    secret = addon.getSetting("secret").strip()
    if enabled and len(secret) < MIN_SECRET:
        secret = new_secret()
        addon.setSetting("secret", secret)
        log("made a new secret key")
    return enabled, addon.getSettingInt("port"), secret, addon.getSettingBool("addon_tools")


class Record:
    """What the window shows of the server, written to state.json as it changes."""

    def __init__(self):
        self.lock = threading.Lock()
        self.value = {"running": False, "port": 0, "error": "", "calls": []}
        self.calls = collections.deque(maxlen=state.MAX_CALLS)

    def set(self, **changes):
        with self.lock:
            self.value.update(changes)
            self.save()

    def call(self, name, outcome, seconds):
        with self.lock:
            self.calls.appendleft({"time": time.time(), "tool": name, "result": outcome, "seconds": round(seconds, 1)})
            self.save()

    def save(self):
        try:
            state.write(dict(self.value, calls=list(self.calls)))
        except (OSError, RuntimeError) as error:
            log("the state could not be saved: %s" % error, xbmc.LOGWARNING)


class Assistant:
    """One run of the server, with its tools."""

    def __init__(self, addon, port, secret, with_addons, record, routes=None):
        self.port = port
        self.secure_failed = 0
        self.kodi = kodi_tools.KodiTools(log=log, heading=addon.getLocalizedString(30005))
        self.builtin = self.kodi.tools()
        self.server = None
        self.addons = addon_tools.AddonTools(kodi_tools.rpc, [tool.name for tool in self.builtin], log,
                                             lambda: self.server is None or self.server.stopped)
        self.with_addons = with_addons
        if with_addons:
            self.kodi.addon_names = self.safe_names
        self.server = mcp.Server(secret, self.tools, "easy-ai", addon.getAddonInfo("version"), "Kodi",
                                 INSTRUCTIONS, log, record.call, routes)
        addon_tools.clean()
        self.server.start(HOST, port)

    def tools(self):
        if not self.with_addons:
            return self.builtin
        try:
            return self.builtin + self.addons.tools()
        except Exception as error:
            log("the tools of other add-ons could not be read: %s" % mcp.scrubbed(error), xbmc.LOGWARNING)
            return self.builtin

    def safe_names(self):
        try:
            return self.addons.names()
        except Exception:
            return []

    def serve_securely(self, certificates, ip):
        """Serve the pages of the phone with HTTPS too, once the certificate of the TV is ready for ip, its address."""
        # Made again first when the address changed, or as it nears its end, while it serves.
        if self.server.stopped or not certificates.ready(ip) or self.server.secure_port or \
                time.time() - self.secure_failed < SECURE_RETRY_SECONDS:
            return
        ports = range(self.port + 1, min(self.port + 1 + SECURE_PORTS, 65536))
        try:
            port = self.server.start_secure(HOST, ports, certificates.context, assistants.SECURE_ROUTES)
        except OSError as error:
            self.secure_failed = time.time()
            log("could not serve HTTPS: %s" % (error.strerror or error), xbmc.LOGWARNING)
            return
        if port:
            log("serving the page of the phone with HTTPS on port %d" % port)
        else:
            self.secure_failed = time.time()
            log("no free port for HTTPS after port %d" % self.port, xbmc.LOGWARNING)

    def stop(self):
        self.server.stop()


def notify(addon, string_id, *values):
    xbmcgui.Dialog().notification(addon.getAddonInfo("name"), addon.getLocalizedString(string_id).format(*values),
                                  addon.getAddonInfo("icon"), 6000)


def start(addon, port, secret, with_addons, record, announce, quiet=False, routes=None):
    """Start the server. Says why on the TV when it cannot, unless quiet, and returns None then."""
    try:
        assistant = Assistant(addon, port, secret, with_addons, record, routes)
    except OSError as error:
        reason = addon.getLocalizedString(30201).format(port) if error.errno == errno.EADDRINUSE else \
            addon.getLocalizedString(30202).format(error.strerror or error)
        record.set(running=False, port=port, error=reason)
        if quiet:
            return None
        log("could not start on port %d: %s" % (port, error), xbmc.LOGWARNING)
        if error.errno == errno.EADDRINUSE:
            notify(addon, 30201, port)
        else:
            notify(addon, 30202, error.strerror or error)
        return None
    log("listening on port %d" % port)
    record.set(running=True, port=port, error="")
    if announce:
        notify(addon, 30200, port)
    return assistant


def keep_address(addon, port, secret, running):
    """Write the address to give the assistant in the settings, or clear it while the server is off. It waits for
    the device to have an address of its network."""
    address = ""
    if running:
        ip = xbmc.getInfoLabel("Network.IPAddress")
        if not IP_ADDRESS.match(ip) or ip.startswith(("0.", "127.")):
            return
        address = "http://%s:%d%s/%s" % (ip, port, mcp.ENDPOINT, secret)
    if addon.getSetting("address") != address:
        addon.setSetting("address", address)


def network_ip():
    """The address of the device on the network, as Kodi says it, else as the system routes to the internet: Kodi
    may say none for a moment while it reads the network again."""
    ip = xbmc.getInfoLabel("Network.IPAddress")
    if not IP_ADDRESS.match(ip) or ip.startswith(("0.", "127.")):
        try:
            # Connecting a UDP socket sends nothing: it only chooses the address it would leave from.
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect(("192.0.2.1", 9))
                ip = probe.getsockname()[0]
        except OSError:
            ip = ""
    return ip if IP_ADDRESS.match(ip) and not ip.startswith(("0.", "127.")) else ""


def language():
    """The language of Kodi, as its English name, for the assistants, and its code, for the pages."""
    code = xbmc.getLanguage(xbmc.ISO_639_1, True) or "en"
    # Kodi names Brazilian Portuguese pb, which browsers do not know.
    if code.split("-")[0] == "pb":
        code = "pt-" + (code.split("-")[1] if "-" in code else "BR")
    return xbmc.getLanguage(xbmc.ENGLISH_NAME) or "English", code


def manager(running, certificates):
    """The assistants of the window, which reach the server through running: its port, key and tools while it runs,
    and certificates, its HTTPS."""
    addon = xbmcaddon.Addon(ADDON_ID)

    def text(number, *values):
        # Without values the string comes as it is, as the pages fill in its {name} and {account} themselves.
        string = addon.getLocalizedString(number)
        return string.format(*values) if values else string

    def shown(message, heading=None, milliseconds=6000):
        xbmcgui.Dialog().notification(heading or addon.getAddonInfo("name"), message, addon.getAddonInfo("icon"),
                                      milliseconds)

    def endpoint():
        server = running.get("assistant")
        return (running["port"], running["secret"]) if server and not server.server.stopped else None

    def tool_names():
        server = running.get("assistant")
        return [tool.name for tool in server.tools()] if server else []

    def tool_titles():
        server = running.get("assistant")
        return {tool.name: getattr(tool, "short_title", None) or tool.title or tool.name
                for tool in server.tools()} if server else {}

    def secure():
        server = running.get("assistant")
        port = server.server.secure_port if server and not server.server.stopped else None
        if not port or not certificates.serves(network_ip()):
            return None
        return {"port": port, "authority": certificates.authority(), "name": certificates.name()}

    return assistants.Manager(xbmcvfs.translatePath(addon.getAddonInfo("profile")), text, language, log, shown,
                              endpoint, network_ip, tool_names, tool_titles, secure)


def run():
    monitor = Monitor()
    record = Record()
    record.save()
    # What the assistants of the window reach the server by.
    serving = {"assistant": None, "port": 0, "secret": ""}
    profile = xbmcvfs.translatePath(xbmcaddon.Addon(ADDON_ID).getAddonInfo("profile"))
    certificates = tls.Certificates(os.path.join(profile, "tls"), log)
    helpers = manager(serving, certificates)
    helpers.start()
    assistant, running, checked, first, failed_at = None, None, 0, True, 0
    while not monitor.abortRequested():
        if monitor.changed.is_set() or time.time() - checked > CHECK_SECONDS:
            monitor.changed.clear()
            checked = time.time()
            try:
                addon = xbmcaddon.Addon(ADDON_ID)
                settings = wanted(addon)
                changed = settings != running
                if changed and assistant:
                    serving["assistant"] = None
                    assistant.stop()
                    assistant = None
                    log("stopped")
                running = settings
                enabled, port, secret, with_addons = settings
                if changed and not enabled:
                    record.set(running=False, port=port, error="")
                # A server that could not start, as on a port in use, is tried again now and then, quietly.
                if enabled and assistant is None and (changed or time.time() - failed_at > RETRY_SECONDS):
                    # Turned on in the settings, rather than with Kodi, it says so on the TV.
                    assistant = start(addon, port, secret, with_addons, record, announce=changed and not first,
                                      quiet=not changed, routes=helpers.routes())
                    failed_at = 0 if assistant else time.time()
                    serving.update(assistant=assistant, port=port, secret=secret)
                keep_address(addon, port, secret, assistant is not None)
                if assistant:
                    assistant.serve_securely(certificates, network_ip())
            except Exception as error:
                log("the settings could not be applied: %s" % mcp.scrubbed(error), xbmc.LOGWARNING)
            first = False
        if monitor.waitForAbort(1):
            break
    helpers.stop()
    serving["assistant"] = None
    if assistant:
        assistant.stop()
        log("stopped")
    record.set(running=False, error="")
