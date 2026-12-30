"""Easy AI window: the sections and the switch of the assistant on the left; on the right the conversation with the
assistant, with the QR code that opens it on a phone, the assistants to install and sign in, Siri, the status of the
server, its tools, last calls or how to connect it. The service runs the server and the assistants; this window
changes the settings, reads what the service writes in the profile, and asks it to do things by command files (see
assistants.py).

ChatWindow is the conversation alone, which RunScript(script.easy.ai,chat) opens, as the home screen of the Monteiro
skin does. In both, the keyboard opens again by itself after an answer to a message typed on the TV, with the answer in
it, so the reply can be typed at once."""

import os
import socket
import textwrap
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import addon_tools, agents, assistants, kodi_tools, mcp, server, state


ADDON = xbmcaddon.Addon()
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN = 1, 2, 3, 4
ACTION_BACK = (10, 92)
GROUPS, DETAILS, TOOLS, CALLS = 200, 300, 400, 450
POWER_BUTTON, KEY_BUTTON, NEW_KEY_BUTTON, PORT_BUTTON, ADDON_TOOLS_BUTTON = 210, 501, 502, 503, 504
CHAT, ASK_BUTTON, STOP_BUTTON, NEW_CHAT_BUTTON, CHOOSE_BUTTON = 600, 601, 602, 603, 604
PHONE_BUTTON, CLOSE_PHONE_BUTTON = 605, 606
AGENTS, UPDATE_BUTTON, SIGN_OUT_BUTTON, CHECK_BUTTON = 700, 701, 702, 703
TYPE_CODE_BUTTON, CANCEL_SIGN_IN_BUTTON = 711, 712
SIRI_BUTTON, CLOSE_SIRI_BUTTON = 721, 722
SECTIONS = [("chat", 30005), ("assistants", 30006), ("siri", 30007), ("status", 30001), ("tools", 30002),
            ("activity", 30003), ("help", 30004)]
# How often the state of the server is read again, and the tools of the add-ons, which come and go with them. What the
# service writes of the assistants is looked at more often, so the conversation shows as it goes.
UPDATE_SECONDS = 2
TOOLS_SECONDS = 15
FOLLOW_SECONDS = 0.5
HIDDEN = "••••••••"
OUTCOMES = {"ok": 30051, "failed": 30052, "invalid": 30052, "refused": 30053}
MIN_PORT, MAX_PORT = 1024, 65535
# Letters of a line of the conversation, and of a step, whose font is smaller.
CHAT_COLUMNS, STEP_COLUMNS = 74, 92
# What the steps of the tools of Kodi are called in the conversation, as on the page of the phone.
STEPS = assistants.STEPS
# Where a message was asked, when not on the TV: what the conversation says of it.
VIA = {"voice": 30613, "phone": 30622}
# The plans of each assistant, and about how many MB its program is.
PLANS = {"claude": 30730, "codex": 30731, "antigravity": 30732}
SIZES = {"claude": 350, "codex": 130, "antigravity": 120}
# Seconds the window waits for the server it turned on.
SERVER_WAIT = 10
# The home screen, and what Kodi says of the dialog on top when there is none.
HOME_WINDOW, NO_DIALOG = 10000, 9999
# While the keyboard waits for the reply to an answer, the answer and the name of the assistant are in these properties
# of the home screen, which the Monteiro skin shows over the keys. Other skins show the answer as the heading.
REPLY, REPLY_NAME = "EasyAI.Reply", "EasyAI.ReplyName"


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def notify(message):
    xbmcgui.Dialog().notification(TITLE, message, ADDON.getAddonInfo("icon"), 4000)


def clear_reply():
    home = xbmcgui.Window(HOME_WINDOW)
    home.clearProperty(REPLY)
    home.clearProperty(REPLY_NAME)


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


def ready_key(service):
    """The assistant the service asks, as it chooses it: the chosen one while it is installed, else the first that
    is signed in."""
    found = service.get("agents") or {}
    chosen = found.get(service.get("chosen")) or {}
    if chosen.get("installed") and chosen.get("signed_in") is not False:
        return service["chosen"]
    return next((key for key in agents.ORDER if (found.get(key) or {}).get("installed") and
                 (found.get(key) or {}).get("signed_in")), None)


def wrapped(value, columns):
    """A text in lines of at most columns letters, each paragraph on lines of its own."""
    lines = []
    for paragraph in (value or "").splitlines():
        lines += textwrap.wrap(paragraph, columns, break_long_words=True, break_on_hyphens=False) if paragraph.strip() else []
    return lines or [""]


class MainWindow(xbmcgui.WindowXML):
    # Letters of a line of the conversation, and of a step, in the width of its list.
    chat_columns, step_columns = CHAT_COLUMNS, STEP_COLUMNS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loaded = False
        self.closing = False
        # The section it opens on, and an assistant to sign in then, as the conversation alone asks (see run). And
        # where the window asks to go once it is closed.
        self.opening = ("chat", None)
        self.detour = None
        self.window_id = None
        # A keyboard of the window is open; the answer the keyboard opens by itself with, as (assistant, answer); when
        # the last message ended, as last seen; Stop or New chat chosen since a message was typed; and what was typed
        # while the assistant answered another message, as one by Siri, offered in the next keyboard.
        self.typing = False
        self.reply = None
        self.ended = None
        self.ends_seen = False
        self.quiet = False
        self.draft = ""
        self.section = "chat"
        self.show_key = False
        self.tools = []
        self.tool_rows = []
        self.tools_time = 0
        self.calls = []
        self.service = {}
        self.chat = {}
        self.chat_lines = []
        self.following = True
        self.agent_rows = []
        self.seen = {}
        self.updated = 0
        self.signing = False
        self.siri_on = False
        self.phone_on = False
        self.lock = threading.RLock()
        self.monitor = xbmc.Monitor()

    def onInit(self):
        if self.loaded:
            return
        self.loaded = True
        # The window is the active one now: the keyboard opens by itself only while it still is.
        self.window_id = xbmcgui.getCurrentWindowId()
        clear_reply()
        self.group_list = self.getControl(GROUPS)
        self.details = self.getControl(DETAILS)
        self.tool_list = self.getControl(TOOLS)
        self.call_list = self.getControl(CALLS)
        self.chat_list = self.getControl(CHAT)
        self.agent_list = self.getControl(AGENTS)
        for control, string_id in ((NEW_KEY_BUTTON, 30032), (PORT_BUTTON, 30033), (ASK_BUTTON, 30610),
                                   (STOP_BUTTON, 30611), (NEW_CHAT_BUTTON, 30612), (UPDATE_BUTTON, 30711),
                                   (SIGN_OUT_BUTTON, 30712), (CHECK_BUTTON, 30713), (TYPE_CODE_BUTTON, 30714),
                                   (CANCEL_SIGN_IN_BUTTON, 30715), (SIRI_BUTTON, 30771), (CLOSE_SIRI_BUTTON, 30775),
                                   (PHONE_BUTTON, 30622), (CLOSE_PHONE_BUTTON, 30775)):
            self.getControl(control).setLabel(text(string_id))
        self.group_list.addItems([xbmcgui.ListItem(text(label)) for _, label in SECTIONS])
        self.load_tools()
        self.follow_service()
        self.seen_ends()
        section, sign_in = self.opening
        self.show_section(section)
        if section == "assistants":
            if sign_in in agents.ORDER:
                self.agent_list.selectItem(agents.ORDER.index(sign_in))
                self.show_assistants()
            self.setFocusId(AGENTS)
        else:
            self.setFocusId(GROUPS)
        state.command("refresh")
        threading.Thread(target=self.loop, daemon=True).start()
        if sign_in in agents.AGENTS:
            self.start_sign_in(sign_in)

    def loop(self):
        while not self.closing and not self.monitor.waitForAbort(FOLLOW_SECONDS):
            if self.closing:
                break
            try:
                if time.time() - self.tools_time > TOOLS_SECONDS:
                    self.load_tools()
                if time.time() - self.updated >= UPDATE_SECONDS:
                    self.update()
                else:
                    self.follow_service()
                # Here, not where the answer is seen: the keyboard waits for the person, and the window goes on.
                self.reply_if_due()
            except Exception as error:
                xbmc.log("Easy AI: the window was not updated: %s" % mcp.scrubbed(error), xbmc.LOGWARNING)

    # State

    def update(self):
        with self.lock:
            self.updated = time.time()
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
            self.follow_service(force=True)
            self.show_title(now)

    def changed(self, name):
        """What the service wrote in a file of the profile, when it changed since it was last read, else None."""
        try:
            info = os.stat(state.file(name))
            mark = (info.st_mtime_ns, info.st_size)
        except OSError:
            mark = None
        if self.seen.get(name) == mark:
            return None
        self.seen[name] = mark
        return state.read_file(name)

    def follow_service(self, force=False):
        """Show what the service wrote of the assistants and the conversation, as it changes."""
        with self.lock:
            service, chat = self.changed("assistants.json"), self.changed("chat.json")
            if service is not None:
                self.service = service
            if chat is not None:
                self.chat = chat
                self.see_end()
            if service is None and chat is None and not force:
                return
            if self.section == "chat":
                self.show_chat()
                self.show_phone()
            elif self.section == "assistants":
                self.show_assistants()
            elif self.section == "siri":
                self.show_siri()
            if not force:
                self.show_title(settings())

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

    # The conversation

    def step_text(self, row):
        name = text(STEPS[row.get("tool")]) if row.get("tool") in STEPS else self.tool_title(row.get("tool") or "")
        found = name + ("  ·  " + row["given"] if row.get("given") else "")
        if row.get("state") == "failed" and row.get("error"):
            found += "  —  " + row["error"]
        return found

    def lines_of(self, rows):
        """The lines of the conversation: (kind, text, tag, icon, row), a blank line before each message asked."""
        lines = []
        for number, row in enumerate(rows):
            kind = row.get("kind")
            if kind == "user":
                if lines:
                    lines.append(("space", "", "", "", number))
                tag = text(VIA[row["via"]]) if row.get("via") in VIA else ""
                for index, line in enumerate(wrapped(row.get("text"), self.chat_columns)):
                    lines.append(("user", line, tag if index == 0 else "", "", number))
            elif kind == "step":
                icon = {"ok": "check.png", "failed": "failed.png"}.get(row.get("state"), "sparkles.png")
                line = self.step_text(row)
                line = line if len(line) <= self.step_columns else line[:self.step_columns - 1] + "…"
                lines.append(("step", line, "", os.path.join(MEDIA, icon), number))
            elif kind in ("answer", "error", "note"):
                for line in wrapped(row.get("text"), self.chat_columns):
                    lines.append((kind, line, "", "", number))
        return lines

    @staticmethod
    def fill(item, line):
        kind, words, tag, icon = line[:4]
        item.setLabel(words)
        item.setLabel2(tag)
        item.setProperty("kind", kind)
        item.setArt({"icon": icon})

    def show_chat(self):
        """The lines of the conversation, changed in place where they changed, the new ones added, and the last one
        selected while it is followed."""
        lines = self.lines_of(self.chat.get("rows") or [])
        shown = [line[:4] for line in self.chat_lines]
        wanted = [line[:4] for line in lines]
        if wanted != shown:
            if len(wanted) < len(shown) or self.chat_list.size() != len(shown):
                self.chat_list.reset()
                shown = []
            for index in range(len(shown)):
                if wanted[index] != shown[index]:
                    self.fill(self.chat_list.getListItem(index), lines[index])
            items = []
            for line in lines[len(shown):]:
                item = xbmcgui.ListItem()
                self.fill(item, line)
                items.append(item)
            self.chat_list.addItems(items)
            self.chat_lines = lines
            if lines and self.following:
                self.chat_list.selectItem(len(lines) - 1)
        key = self.chat.get("agent") or ready_key(self.service)
        ready = ready_key(self.service)
        empty = ""
        if not lines:
            if not ready:
                empty = text(30604)
            elif not settings()["enabled"]:
                empty = text(30605)
            else:
                empty = text(30606)
        self.setProperty("chat_empty", empty)
        chosen = ready or key
        self.getControl(CHOOSE_BUTTON).setLabel(agents.AGENTS[chosen].name if chosen in agents.AGENTS else text(30614))

    def chat_subtitle(self):
        ready = ready_key(self.service)
        if self.chat.get("running"):
            key = self.chat.get("agent") or ready
            return text(30601, agents.AGENTS[key].name if key in agents.AGENTS else "")
        if ready:
            return text(30602, agents.AGENTS[ready].name)
        return text(30603)

    def wait_for_server(self):
        """Turn the server on, when it is off, after asking, and wait a little for it. Whether it runs."""
        now = settings()
        if not now["enabled"]:
            if not xbmcgui.Dialog().yesno(TITLE, text(30616)):
                return False
            self.toggle_power()
        for _ in range(SERVER_WAIT * 2):
            if listening(settings()["port"]):
                return True
            xbmc.sleep(500)
        return listening(settings()["port"])

    def ask(self):
        if self.chat.get("running"):
            notify(text(30615))
            return
        if not ready_key(self.service):
            self.no_assistant()
            return
        if not settings()["enabled"] and not xbmcgui.Dialog().yesno(TITLE, text(30616)):
            return
        self.keyboard()

    def no_assistant(self):
        """No assistant is ready: say so, and show AI assistants."""
        xbmcgui.Dialog().ok(TITLE, text(30604))
        self.show_section("assistants")
        self.setFocusId(AGENTS)

    def keyboard(self, reply=None):
        """The keyboard of Kodi, and what is typed asked of the assistant. reply, as (assistant, answer), when it opens
        by itself after an answer: the answer shows in it, and the focus is on Ask when it closes, as after Back, to
        read the conversation."""
        with self.lock:
            if self.typing:
                return
            self.typing = True
        try:
            typed = (self.typed(reply) or "").strip()
        finally:
            with self.lock:
                self.typing = False
        if reply:
            self.setFocusId(ASK_BUTTON)
        if not typed:
            return
        self.follow_service()
        if self.chat.get("running"):
            # Another message is being answered, as one asked with Siri meanwhile: what was typed waits for the next
            # keyboard.
            self.draft = typed
            notify(text(30615))
            return
        if not settings()["enabled"]:
            self.toggle_power()
        self.following = True
        self.quiet = False
        state.command("ask", text=typed)

    def typed(self, reply):
        """What is typed in the keyboard. With a reply, the answer is its heading, on one line, and it stays whole in
        properties of the home screen while the keyboard is open, for the Monteiro skin, which shows it over the keys."""
        heading = text(30617)
        if reply:
            key, answer = reply
            heading = " ".join(answer.split())
            home = xbmcgui.Window(HOME_WINDOW)
            home.setProperty(REPLY_NAME, agents.AGENTS[key].name if key in agents.AGENTS else TITLE)
            home.setProperty(REPLY, answer)
        draft, self.draft = self.draft, ""
        try:
            return xbmcgui.Dialog().input(heading, draft, type=xbmcgui.INPUT_ALPHANUM)
        finally:
            if reply:
                clear_reply()

    def see_end(self):
        """Keep the answer to show in the keyboard, when the last message just ended with an answer to a message typed
        on the TV. Not after Siri or the phone, nor after Stop, New chat or an error, which leave no answer, nor for a
        message that ended before the window opened."""
        ended = self.chat.get("ended") or {}
        mark = ended.get("time")
        if not self.ends_seen or not mark or mark == self.ended:
            return
        self.ended = mark
        quiet, self.quiet = self.quiet, False
        if not quiet and not ended.get("via") and ended.get("answer"):
            self.reply = (ended.get("agent") or "", ended["answer"])

    def seen_ends(self):
        """From now on, a message that ends may open the keyboard: not the one that ended before the window opened."""
        self.ended = (self.chat.get("ended") or {}).get("time")
        self.ends_seen = True

    def in_view(self):
        """Whether the conversation is on the screen with nothing over it: no other window, dialog or screensaver, nor
        the QR code of the phone."""
        try:
            return not self.closing and self.section == "chat" and not self.typing and not self.phone_on and \
                xbmcgui.getCurrentWindowId() == self.window_id and \
                xbmcgui.getCurrentWindowDialogId() == NO_DIALOG and \
                not xbmc.getCondVisibility("System.ScreenSaverActive")
        except RuntimeError:
            return False

    def reply_if_due(self):
        """Open the keyboard again after an answer, when the conversation is still on the screen."""
        with self.lock:
            reply, self.reply = self.reply, None
        if reply and self.in_view():
            self.keyboard(reply)

    def choose_agent(self):
        found = self.service.get("agents") or {}
        keys = [key for key in agents.ORDER if (found.get(key) or {}).get("installed")]
        if not keys:
            self.no_assistant()
            return
        names = [agents.AGENTS[key].name + ("" if (found.get(key) or {}).get("signed_in") is not False else
                                            "  ·  " + text(30707)) for key in keys]
        chosen = ready_key(self.service)
        picked = xbmcgui.Dialog().select(text(30618), names, preselect=keys.index(chosen) if chosen in keys else -1)
        if picked >= 0:
            if (found.get(keys[picked]) or {}).get("signed_in") is False:
                self.start_sign_in(keys[picked])
            else:
                state.command("choose", agent=keys[picked])

    def open_line(self, position):
        if not 0 <= position < len(self.chat_lines):
            return
        rows = self.chat.get("rows") or []
        number = self.chat_lines[position][4]
        if not 0 <= number < len(rows):
            return
        row = rows[number]
        heading = {"user": text(30619), "step": text(30620)}.get(row.get("kind"), TITLE)
        body = self.step_text(row) if row.get("kind") == "step" else row.get("text") or ""
        if body:
            xbmcgui.Dialog().textviewer(heading, body)

    # The assistants

    def agent_value(self, key, found):
        busy = found.get("busy")
        if busy == "downloading":
            total = found.get("total") or 0
            return text(30701, int(found.get("done", 0) * 100 / total)) if total else text(30702)
        if busy:
            return text({"installing": 30702, "checking": 30703, "signing_out": 30704}.get(busy, 30703))
        if found.get("unsupported"):
            return text(30705)
        if not found.get("installed"):
            return text(30706)
        if found.get("signed_in") is False:
            return text(30707)
        if found.get("signed_in") is None:
            return text(30708)
        return text(30709 if ready_key(self.service) == key else 30710)

    def show_assistants(self):
        found = self.service.get("agents") or {}
        rows = []
        for key in agents.ORDER:
            agent, info = agents.AGENTS[key], found.get(key) or {}
            detail = "%s  ·  %s" % (agent.maker, text(PLANS[key]))
            icon = "failed.png" if info.get("error") or info.get("unsupported") else \
                "check.png" if info.get("installed") and info.get("signed_in") else "sparkles-off.png"
            rows.append((agent.name, detail, self.agent_value(key, info), os.path.join(MEDIA, icon)))
        if self.agent_list.size() != len(rows):
            self.agent_list.reset()
            self.agent_list.addItems([xbmcgui.ListItem() for _ in rows])
        for number, (name, detail, value, icon) in enumerate(rows):
            item = self.agent_list.getListItem(number)
            item.setLabel(name)
            item.setLabel2(detail)
            item.setProperty("value", value)
            item.setProperty("header", "false")
            item.setArt({"icon": icon})
        self.agent_rows = rows
        self.setProperty("assistants_note", self.assistants_note(found))
        self.show_sign_in()

    def selected_agent(self):
        position = self.agent_list.getSelectedPosition()
        return agents.ORDER[position] if 0 <= position < len(agents.ORDER) else agents.ORDER[0]

    def assistants_note(self, found):
        key = self.selected_agent()
        info = found.get(key) or {}
        detail = text(30741, agents.AGENTS[key].name, info["version"]) if info.get("installed") and info.get("version") \
            else ""
        if info.get("error"):
            detail += ("[CR]" if detail else "") + "[COLOR FFE5484D]%s[/COLOR]" % info["error"]
        return text(30740) + ("[CR][CR]" + detail if detail else "")

    def show_sign_in(self):
        current = self.service.get("signin")
        if not current or current.get("state") not in ("starting", "waiting", "sent", "failed"):
            self.setProperty("signin", "")
            if self.signing:
                self.signing = False
                if self.section == "assistants" and self.getFocusId() in (TYPE_CODE_BUTTON, CANCEL_SIGN_IN_BUTTON, 0):
                    self.setFocusId(AGENTS)
            return
        key = current.get("agent") if current.get("agent") in agents.AGENTS else "claude"
        agent = agents.AGENTS[key]
        self.setProperty("signin_qr", current.get("qr") or "")
        self.setProperty("signin_title", text(30760, agent.name))
        self.setProperty("signin_steps", text(30762 if key == "codex" else 30761, current.get("address", ""), agent.name,
                                              agent.account))
        self.setProperty("signin_code", current.get("code") or "")
        minutes = max(int(((current.get("expires") or 0) - time.time() + 59) // 60), 0)
        status = {"starting": text(30763, agent.name), "waiting": text(30764, minutes), "sent": text(30765)}.get(
            current.get("state"), (current.get("error") or text(30320, "")) + " " + text(30766))
        self.setProperty("signin_status", status)
        typing = current.get("state") == "waiting" and current.get("needs_code")
        self.setProperty("signin_typing", "true" if typing else "")
        self.setProperty("signin", "true")
        if not self.signing:
            self.signing = True
            if self.section == "assistants" and self.getFocusId() not in (GROUPS,):
                self.setFocusId(CANCEL_SIGN_IN_BUTTON)

    def open_agent(self, key):
        info = (self.service.get("agents") or {}).get(key) or {}
        name = agents.AGENTS[key].name
        if info.get("unsupported"):
            xbmcgui.Dialog().ok(TITLE, text(30750, name))
        elif info.get("busy") in ("downloading", "installing"):
            if xbmcgui.Dialog().yesno(TITLE, text(30751, name)):
                state.command("cancel", agent=key)
        elif info.get("busy"):
            return
        elif not info.get("installed"):
            if xbmcgui.Dialog().yesno(TITLE, text(30752, name, agents.AGENTS[key].maker, SIZES[key])):
                state.command("install", agent=key)
        elif info.get("signed_in") is not True:
            self.start_sign_in(key)
        else:
            state.command("choose", agent=key)
            self.show_section("chat")
            self.setFocusId(ASK_BUTTON)

    def start_sign_in(self, key):
        if not settings()["enabled"] and not xbmcgui.Dialog().yesno(TITLE, text(30753)):
            return
        if not self.wait_for_server():
            xbmcgui.Dialog().ok(TITLE, text(30307))
            return
        self.show_section("assistants")
        state.command("sign_in", agent=key)

    def type_code(self):
        typed = xbmcgui.Dialog().input(text(30767), type=xbmcgui.INPUT_ALPHANUM)
        if typed and typed.strip():
            state.command("code", code=typed.strip())

    def update_agent(self):
        key = self.selected_agent()
        info = (self.service.get("agents") or {}).get(key) or {}
        if not info.get("installed"):
            self.open_agent(key)
        elif not info.get("busy"):
            state.command("update", agent=key)
            notify(text(30716, agents.AGENTS[key].name))

    def sign_out(self):
        key = self.selected_agent()
        info = (self.service.get("agents") or {}).get(key) or {}
        if info.get("installed") and not info.get("busy") and \
                xbmcgui.Dialog().yesno(TITLE, text(30754, agents.AGENTS[key].name)):
            state.command("sign_out", agent=key)

    # Siri

    def show_siri(self):
        current = self.service.get("siri")
        if current and (current.get("expires") or 0) > time.time():
            minutes = max(int((current["expires"] - time.time() + 59) // 60), 0)
            self.setProperty("siri_qr", current.get("qr") or "")
            self.setProperty("siri_title", text(30772))
            self.setProperty("siri_steps", text(30773, current.get("address", "")))
            self.setProperty("siri_code", "")
            self.setProperty("siri_status", text(30774, minutes))
            self.setProperty("siri", "true")
            if not self.siri_on:
                self.siri_on = True
                if self.section == "siri" and self.getFocusId() != GROUPS:
                    self.setFocusId(CLOSE_SIRI_BUTTON)
        else:
            self.setProperty("siri", "")
            if self.siri_on:
                self.siri_on = False
                if self.section == "siri" and self.getFocusId() in (CLOSE_SIRI_BUTTON, 0):
                    self.setFocusId(SIRI_BUTTON)
        self.setProperty("siri_help", text(30770))

    # The conversation on a phone

    def show_phone(self):
        """The QR code of the page that opens the conversation on a phone, over the conversation, until a phone opens
        it, with Close."""
        current = self.service.get("phone")
        if current and (current.get("expires") or 0) > time.time():
            minutes = max(int((current["expires"] - time.time() + 59) // 60), 0)
            self.setProperty("phone_qr", current.get("qr") or "")
            self.setProperty("phone_title", text(30776))
            self.setProperty("phone_steps", text(30777, current.get("address", "")))
            self.setProperty("phone_code", "")
            self.setProperty("phone_status", text(30774, minutes))
            self.setProperty("phone", "true")
            if not self.phone_on:
                self.phone_on = True
                if self.getFocusId() != GROUPS:
                    self.setFocusId(CLOSE_PHONE_BUTTON)
        else:
            self.setProperty("phone", "")
            if self.phone_on:
                self.phone_on = False
                if self.getFocusId() in (CLOSE_PHONE_BUTTON, 0):
                    self.setFocusId(PHONE_BUTTON)

    def set_up_phone(self):
        if not ready_key(self.service):
            self.no_assistant()
            return
        if not self.wait_for_server():
            xbmcgui.Dialog().ok(TITLE, text(30307))
            return
        state.command("phone")

    def set_up_siri(self):
        if not ready_key(self.service):
            xbmcgui.Dialog().ok(TITLE, text(30604))
        if not self.wait_for_server():
            xbmcgui.Dialog().ok(TITLE, text(30307))
            return
        state.command("siri")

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
        if self.section == "chat":
            self.setProperty("subtitle", self.chat_subtitle())
        elif self.section == "assistants":
            self.setProperty("subtitle", text(30780))
        elif self.section == "siri":
            self.setProperty("subtitle", text(30781))
        elif self.section == "status":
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
        if self.section == "chat":
            self.setFocusId(CLOSE_PHONE_BUTTON if self.phone_on else CHAT if self.chat_lines else ASK_BUTTON)
        elif self.section == "assistants":
            self.setFocusId(CANCEL_SIGN_IN_BUTTON if self.signing else AGENTS)
        elif self.section == "siri":
            self.setFocusId(CLOSE_SIRI_BUTTON if self.siri_on else SIRI_BUTTON)
        elif self.section == "status":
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
        elif focus == CHAT and action_id in (ACTION_UP, ACTION_DOWN):
            # The conversation follows what comes while the last line is selected.
            self.following = self.chat_list.getSelectedPosition() >= len(self.chat_lines) - 1
        elif focus == AGENTS and action_id in (ACTION_UP, ACTION_DOWN):
            self.setProperty("assistants_note", self.assistants_note(self.service.get("agents") or {}))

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
        elif control_id == ASK_BUTTON:
            self.ask()
        elif control_id == STOP_BUTTON:
            self.quiet = True
            state.command("stop")
        elif control_id == NEW_CHAT_BUTTON:
            self.following = True
            self.quiet = True
            state.command("new_chat")
        elif control_id == CHOOSE_BUTTON:
            self.choose_agent()
        elif control_id == CHAT:
            self.open_line(self.chat_list.getSelectedPosition())
        elif control_id == AGENTS:
            self.open_agent(self.selected_agent())
        elif control_id == UPDATE_BUTTON:
            self.update_agent()
        elif control_id == SIGN_OUT_BUTTON:
            self.sign_out()
        elif control_id == CHECK_BUTTON:
            state.command("refresh", force=True)
        elif control_id == TYPE_CODE_BUTTON:
            self.type_code()
        elif control_id == CANCEL_SIGN_IN_BUTTON:
            state.command("cancel_sign_in")
        elif control_id == SIRI_BUTTON:
            self.set_up_siri()
        elif control_id == CLOSE_SIRI_BUTTON:
            state.command("close_siri")
        elif control_id == PHONE_BUTTON:
            self.set_up_phone()
        elif control_id == CLOSE_PHONE_BUTTON:
            state.command("close_phone")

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
        if self.siri_on:
            # The page of Siri, with the key, ends with the window, and so does the QR code of the phone.
            state.command("close_siri")
        if self.phone_on:
            state.command("close_phone")
        self.close()


class ChatWindow(MainWindow):
    """The conversation alone, across the screen, with Ask, Stop, New chat, the assistant and Phone: it opens at its
    end, on Ask, and Back closes it. What needs the whole window, as installing or signing in an assistant, opens it
    on AI assistants (see run)."""
    # The list is 1776 wide, against 1240 in the window, with a little room to spare for wide letters.
    chat_columns, step_columns = 104, 132

    def onInit(self):
        if self.loaded:
            return
        self.loaded = True
        self.window_id = xbmcgui.getCurrentWindowId()
        clear_reply()
        self.chat_list = self.getControl(CHAT)
        for control, string_id in ((ASK_BUTTON, 30610), (STOP_BUTTON, 30611), (NEW_CHAT_BUTTON, 30612),
                                   (PHONE_BUTTON, 30622), (CLOSE_PHONE_BUTTON, 30775)):
            self.getControl(control).setLabel(text(string_id))
        self.setProperty("section", "chat")
        self.load_tools()
        self.update()
        self.seen_ends()
        self.setFocusId(CLOSE_PHONE_BUTTON if self.phone_on else ASK_BUTTON)
        state.command("refresh")
        threading.Thread(target=self.loop, daemon=True).start()

    def update(self):
        with self.lock:
            self.updated = time.time()
            self.follow_service(force=True)
            self.show_title(settings())

    def show_title(self, now):
        self.setProperty("title", text(30005))
        # Without the switch of the window, the subtitle says when Easy AI is off, unless the empty conversation does.
        off = not now["enabled"] and self.chat_lines and ready_key(self.service) and not self.chat.get("running")
        self.setProperty("subtitle", text(30605) if off else self.chat_subtitle())

    def no_assistant(self):
        if xbmcgui.Dialog().yesno(TITLE, text(30604), nolabel=text(30775), yeslabel=text(30621)):
            self.open_window("assistants")

    def start_sign_in(self, key):
        self.open_window("assistants", key)

    def open_window(self, section, sign_in=None):
        self.detour = (section, sign_in)
        self.close_window()

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close_window()
        else:
            super().onAction(action)


def show(window_class, name, opening=None):
    """Open a window until it closes. Where it asked to go then, or None."""
    window = window_class(name, PATH, "default", "1080i")
    if opening:
        window.opening = opening
    window.doModal()
    detour = window.detour
    del window
    return detour


def run(chat=False):
    """Open the window, or with chat the conversation alone. From the conversation, what needs the window opens it on
    AI assistants, and closing it comes back to the conversation."""
    if not chat:
        show(MainWindow, "script-easy-ai-main.xml")
        return
    while True:
        detour = show(ChatWindow, "script-easy-ai-chat.xml")
        if not detour:
            return
        show(MainWindow, "script-easy-ai-main.xml", detour)
