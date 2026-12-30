"""Easy AI window: the sections and the switch of the assistant on the left, and its status, tools, last calls or how to
connect it on the right. The service runs the server; this window changes its settings and reads what the service
writes in state.json."""

import os
import socket
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import addon_tools, kodi_tools, mcp, server, state


ADDON = xbmcaddon.Addon()
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN = 1, 2, 3, 4
ACTION_BACK = (10, 92)
GROUPS, DETAILS, TOOLS, CALLS = 200, 300, 400, 450
POWER_BUTTON, KEY_BUTTON, NEW_KEY_BUTTON, PORT_BUTTON, ADDON_TOOLS_BUTTON = 210, 501, 502, 503, 504
SECTIONS = [("status", 30001), ("tools", 30002), ("activity", 30003), ("help", 30004)]
# How often the state of the server is read again, and the tools of the add-ons, which come and go with them.
UPDATE_SECONDS = 2
TOOLS_SECONDS = 15
HIDDEN = "••••••••"
OUTCOMES = {"ok": 30051, "failed": 30052, "invalid": 30052, "refused": 30053}
MIN_PORT, MAX_PORT = 1024, 65535


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def notify(message):
    xbmcgui.Dialog().notification(TITLE, message, ADDON.getAddonInfo("icon"), 4000)


def settings():
    """The settings as they are now: the service may have changed them, as when it made a key."""
    addon = xbmcaddon.Addon()
    return {"enabled": addon.getSettingBool("enabled"), "port": addon.getSettingInt("port"),
            "secret": addon.getSetting("secret").strip(), "addon_tools": addon.getSettingBool("addon_tools")}


def network_ip():
    ip = xbmc.getInfoLabel("Network.IPAddress")
    return ip if server.IP_ADDRESS.match(ip) and not ip.startswith(("0.", "127.")) else ""


def listening(port):
    """Whether the server answers on this device: state.json says it runs until the service stops, which it cannot
    write when Kodi stops unexpectedly."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def all_tools(with_addons):
    """The tools the assistant gets, as (group name, [tool]): those of Kodi, then those of each add-on."""
    kodi = kodi_tools.KodiTools().tools()
    groups = [("Kodi", kodi)]
    if with_addons:
        by_addon = {}
        for tool in addon_tools.AddonTools(kodi_tools.rpc, [tool.name for tool in kodi]).tools():
            by_addon.setdefault(tool.addon_name, []).append(tool)
        groups += sorted(by_addon.items(), key=lambda group: group[0].casefold())
    return groups


class MainWindow(xbmcgui.WindowXML):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loaded = False
        self.closing = False
        self.section = "status"
        self.show_key = False
        self.tools = []
        self.tool_rows = []
        self.tools_time = 0
        self.calls = []
        self.lock = threading.RLock()
        self.monitor = xbmc.Monitor()

    def onInit(self):
        if self.loaded:
            return
        self.loaded = True
        self.group_list = self.getControl(GROUPS)
        self.details = self.getControl(DETAILS)
        self.tool_list = self.getControl(TOOLS)
        self.call_list = self.getControl(CALLS)
        self.getControl(NEW_KEY_BUTTON).setLabel(text(30032))
        self.getControl(PORT_BUTTON).setLabel(text(30033))
        self.group_list.addItems([xbmcgui.ListItem(text(label)) for _, label in SECTIONS])
        self.load_tools()
        self.show_section("status")
        self.setFocusId(GROUPS)
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        while not self.closing and not self.monitor.waitForAbort(UPDATE_SECONDS):
            if self.closing:
                break
            try:
                if time.time() - self.tools_time > TOOLS_SECONDS:
                    self.load_tools()
                self.update()
            except Exception as error:
                xbmc.log("Easy AI: the window was not updated: %s" % mcp.scrubbed(error), xbmc.LOGWARNING)

    # State

    def update(self):
        with self.lock:
            now, record = settings(), state.read()
            record["running"] = bool(record.get("running") and record.get("port") == now["port"] and
                                     listening(now["port"]))
            self.calls = record.get("calls") or []
            self.show_power(now, record)
            self.show_status(now, record)
            if self.section == "tools":
                self.show_tools(now)
            elif self.section == "activity":
                self.show_calls()
            elif self.section == "help":
                self.show_help(now)
            self.show_title(now)

    def state_name(self, now, record):
        if not now["enabled"]:
            return text(30011)
        if record["running"]:
            return text(30010)
        return text(30013) if record.get("error") else text(30012)

    def show_power(self, now, record):
        self.setProperty("link_icon", os.path.join(MEDIA, "sparkles.png" if now["enabled"] else "sparkles-off.png"))
        self.setProperty("link_title", self.state_name(now, record))
        self.setProperty("link_detail", text(30014, now["port"]))
        self.getControl(POWER_BUTTON).setLabel(text(30018 if now["enabled"] else 30017))

    def addresses(self, now):
        """The address of the server on the network, and the private one, with the key. Empty without a network."""
        ip = network_ip()
        if not ip:
            return "", ""
        address = "http://%s:%d%s" % (ip, now["port"], mcp.ENDPOINT)
        return address, address + "/" + now["secret"] if now["secret"] else ""

    def show_status(self, now, record):
        address, private = self.addresses(now)
        rows = [(text(30020), self.state_name(now, record))]
        if now["enabled"] and record.get("error") and not record.get("running"):
            rows.append((text(30039), record["error"]))
        rows.append((text(30021), address or text(30028)))
        if not now["secret"]:
            rows.append((text(30022), text(30029)))
        else:
            rows.append((text(30022), private if self.show_key and private else HIDDEN if private else text(30028)))
        rows.append((text(30024), str(now["port"])))
        kodi = len(self.tools[0][1]) if self.tools else 0
        others = sum(len(tools) for _, tools in self.tools[1:])
        rows.append((text(30002), text(30027, kodi, others)))
        if self.calls:
            last = self.calls[0]
            rows.append((text(30026), "%s  ·  %s  ·  %s" % (time.strftime("%H:%M", time.localtime(last["time"])),
                                                         self.tool_title(last["tool"]), text(OUTCOMES.get(last["result"], 30052)))))
        else:
            rows.append((text(30026), text(30038)))
        if self.details.size() != len(rows):
            self.details.reset()
            self.details.addItems([xbmcgui.ListItem() for _ in rows])
        for number, (name, value) in enumerate(rows):
            item = self.details.getListItem(number)
            item.setLabel(name)
            item.setLabel2(value)
        self.getControl(KEY_BUTTON).setLabel(text(30031 if self.show_key else 30030))

    # Tools

    def load_tools(self):
        try:
            tools = all_tools(settings()["addon_tools"])
        except Exception as error:
            xbmc.log("Easy AI: the tools could not be listed: %s" % mcp.scrubbed(error), xbmc.LOGWARNING)
            tools = self.tools
        self.tools, self.tools_time = tools, time.time()

    def tool_title(self, name):
        for _, tools in self.tools:
            for tool in tools:
                if tool.name == name:
                    return getattr(tool, "short_title", None) or tool.title or name
        return name

    def show_tools(self, now):
        rows = []
        for group, tools in self.tools:
            rows.append(("header", group, "", ""))
            for tool in tools:
                rows.append(("tool", getattr(tool, "short_title", None) or tool.title or tool.name,
                             tool.description.split(" (add-on ")[0], tool.name))
        if rows != self.tool_rows:
            position = self.tool_list.getSelectedPosition()
            self.tool_list.reset()
            items = []
            for kind, name, detail, value in rows:
                item = xbmcgui.ListItem(name, detail)
                item.setProperty("header", "true" if kind == "header" else "false")
                item.setProperty("value", value)
                items.append(item)
            self.tool_list.addItems(items)
            if items:
                self.tool_list.selectItem(min(max(position, 0), len(items) - 1))
            self.tool_rows = rows
        self.getControl(ADDON_TOOLS_BUTTON).setLabel(text(30040 if now["addon_tools"] else 30041))

    def open_tool(self, position):
        if not 0 <= position < len(self.tool_rows) or self.tool_rows[position][0] != "tool":
            return
        _, name, detail, value = self.tool_rows[position]
        xbmcgui.Dialog().textviewer(name, "%s[CR][CR]%s" % (value, detail))

    # Activity

    def show_calls(self):
        rows = [(self.tool_title(call["tool"]), "%s  ·  %.1f s" % (time.strftime("%H:%M:%S", time.localtime(call["time"])),
                                                                  call.get("seconds", 0)),
                 call.get("result") == "ok", text(OUTCOMES.get(call.get("result"), 30052))) for call in self.calls]
        if self.call_list.size() != len(rows):
            self.call_list.reset()
            self.call_list.addItems([xbmcgui.ListItem() for _ in rows])
        for number, (name, detail, ok, outcome) in enumerate(rows):
            item = self.call_list.getListItem(number)
            item.setLabel(name)
            item.setLabel2(detail)
            item.setArt({"icon": os.path.join(MEDIA, "check.png" if ok else "failed.png")})
            item.setProperty("value", outcome)
            item.setProperty("header", "false")

    # How to connect

    def show_help(self, now):
        address, _ = self.addresses(now)
        self.setProperty("help", text(30060, address or text(30028)))

    # Sections

    def show_section(self, name):
        if name != "status":
            # The key does not stay on the screen after leaving it.
            self.show_key = False
        self.section = name
        self.setProperty("section", name)
        self.group_list.selectItem([key for key, _ in SECTIONS].index(name))
        self.update()

    def show_title(self, now):
        self.setProperty("title", text(dict(SECTIONS)[self.section]))
        self.setProperty("empty", "")
        if self.section == "status":
            self.setProperty("subtitle", text(30015 if now["enabled"] else 30016))
        elif self.section == "tools":
            self.setProperty("subtitle", text(30042, sum(len(tools) for _, tools in self.tools)))
        elif self.section == "activity":
            self.setProperty("subtitle", text(30055))
            self.setProperty("empty", "" if self.calls else text(30050))
        else:
            self.setProperty("subtitle", text(30061))

    def follow_group(self):
        index = self.group_list.getSelectedPosition()
        if 0 <= index < len(SECTIONS) and SECTIONS[index][0] != self.section:
            self.show_section(SECTIONS[index][0])

    def focus_section(self):
        self.follow_group()
        if self.section == "status":
            self.setFocusId(KEY_BUTTON)
        elif self.section == "tools":
            self.setFocusId(TOOLS if self.tool_rows else ADDON_TOOLS_BUTTON)
        elif self.section == "activity" and self.calls:
            self.setFocusId(CALLS)

    def onAction(self, action):
        action_id = action.getId()
        try:
            focus = self.getFocusId()
        except RuntimeError:
            focus = 0
        if action_id in ACTION_BACK:
            if focus in (GROUPS, POWER_BUTTON, 0):
                self.close_window()
            else:
                self.setFocusId(GROUPS)
        elif focus == GROUPS and action_id in (ACTION_UP, ACTION_DOWN):
            self.follow_group()
        elif focus == GROUPS and action_id == ACTION_RIGHT:
            self.focus_section()

    def onClick(self, control_id):
        if control_id == GROUPS:
            self.focus_section()
        elif control_id == POWER_BUTTON:
            self.toggle_power()
        elif control_id == KEY_BUTTON:
            self.show_key = not self.show_key
            self.update()
        elif control_id == NEW_KEY_BUTTON:
            self.new_key()
        elif control_id == PORT_BUTTON:
            self.change_port()
        elif control_id == ADDON_TOOLS_BUTTON:
            ADDON.setSettingBool("addon_tools", not settings()["addon_tools"])
            self.load_tools()
            self.update()
        elif control_id == TOOLS:
            self.open_tool(self.tool_list.getSelectedPosition())

    # Actions

    def toggle_power(self):
        now = settings()
        if not now["enabled"] and len(now["secret"]) < server.MIN_SECRET:
            ADDON.setSetting("secret", server.new_secret())
        ADDON.setSettingBool("enabled", not now["enabled"])
        self.update()

    def new_key(self):
        if not xbmcgui.Dialog().yesno(TITLE, text(30034)):
            return
        ADDON.setSetting("secret", server.new_secret())
        notify(text(30035))
        self.update()

    def change_port(self):
        current = settings()["port"]
        typed = xbmcgui.Dialog().numeric(0, text(30036), str(current))
        if not typed:
            return
        try:
            port = int(typed)
        except ValueError:
            port = 0
        if not MIN_PORT <= port <= MAX_PORT:
            xbmcgui.Dialog().ok(TITLE, text(30037))
            return
        if port != current:
            ADDON.setSettingInt("port", port)
            self.update()

    def close_window(self):
        self.closing = True
        self.close()


def run():
    window = MainWindow("script-easy-ai-main.xml", PATH, "default", "1080i")
    window.doModal()
    del window
