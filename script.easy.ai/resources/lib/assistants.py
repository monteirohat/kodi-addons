"""The assistants of Easy AI, run by the service: Claude Code, Codex and Antigravity installed, updated, signed in and
out, and the conversation with the chosen one, asked from the window or by voice through /ask, as an iPhone asks for
Siri. Both go to the same conversation, one message at a time, which the window shows as it goes.

The window and the service run apart. The window asks by writing a command file in the commands folder of the
profile, which this reads a few times a second, and reads what this writes: assistants.json, the state of each
assistant, of its install and of a sign-in, and chat.json, the conversation and how its last message ended. Only this
writes them.

A sign-in runs the program's own, in a terminal of its own, and shows on the TV a QR code of a page on the home
network, /signin/<token>: the token is random, opens on the first device that uses it only, and lasts ten minutes.
That page has the link to the maker's sign-in and, for Claude Code and Antigravity, a field for the code their page
gives, which is typed into the program. Setting up Siri shows another such page, /siri/<token>, with the address of
/ask and the key to copy into the Shortcuts app of the iPhone, so the key never shows on the TV. Nothing of the
links, codes, keys and tokens is logged.

Free of Kodi imports: Kodi is reached through what the service gives it.
"""

import collections
import hmac
import json
import os
import re
import secrets
import signal
import subprocess
import threading
import time
import uuid
from urllib.parse import parse_qs

from resources.lib import agents, install, login, page
from resources.lib.mcp import scrubbed


# Seconds a message to an assistant may take, and a sign-in may wait.
TURN_SECONDS = 600
SIGNIN_SECONDS = 600
# Seconds between reads of the commands folder, a command is kept before it is too old to do, and a question by
# voice waits for the message before it.
COMMAND_SECONDS = 0.3
STALE_SECONDS = 120
ASK_WAIT_SECONDS = 300
# Seconds a program has to end once it said it is done, and the server to start when the chat turned it on.
END_SECONDS = 15
SERVER_WAIT_SECONDS = 20
# The state of the assistants is checked again when the window opens, at most this often, unless asked.
CHECK_SECONDS = 60
MAX_ROWS = 150
MAX_QUESTION = 2000
# Letters of a notification on the TV.
NOTICE = 160
TOKEN_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"
TOKEN_SIZE = 8
IP_HOST = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d{1,5})?$")
ACTIVE_SIGNIN = ("starting", "waiting", "sent", "failed")
# Words of the TV and of the page, by the number of their string.
TEXT = {"signed_out": 30300, "said": 30301, "stopped_as": 30302, "expired": 30303, "stopped": 30304, "nothing": 30305,
        "not_started": 30306, "server_off": 30307, "none_ready": 30308, "busy": 30309, "empty": 30310,
        "signed_in": 30311, "installed": 30312, "up_to_date": 30313, "not_installed": 30314, "space": 30315,
        "network": 30316, "checksum": 30317, "platform": 30318, "setup": 30319, "signin_failed": 30320,
        "signed_off": 30321, "assistant": 30005}
PAGE = {"title": 30400, "sign_in": 30401, "open": 30402, "paste": 30403, "code_here": 30404, "send": 30405,
        "code_there": 30406, "waiting": 30407, "sent": 30408, "done": 30409, "failed": 30410, "expired": 30411,
        "gone": 30412, "gone_detail": 30413}
SIRI_PAGE = {"title": 30420, "intro": 30421, "address": 30422, "add": 30423, "copy": 30424, "copied": 30425,
             "button": 30426, "other": 30427, "say": 30428, "private": 30429, "gone": 30412, "gone_detail": 30413}
# The shortcut TV, signed by tools/generate_easy_ai_shortcut.py, in each language, by the name of the language in it.
SHORTCUTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shortcuts")
SHORTCUT_LANGUAGES = (("pt", "Português"), ("en", "English"))
SHORTCUT_FILE = "TV.shortcut"

BRIEF = ("You are the assistant of a TV that runs Kodi, a media center, inside Easy AI. The person talks to you from "
         "the sofa, with the remote, and your answers show on the TV, or by voice, through Siri on a phone, which "
         "reads your answers aloud.\n"
         "- Work only through the kodi tools: you have nothing else of the device, no commands, no files and no web.\n"
         "- get_status says what plays and what the screen shows: call it first when that matters. To find or play a "
         "movie, a show or a channel, use the tools of the add-ons, as Easy Movie and Easy Channel, when there are.\n"
         "- Before anything that cannot be undone or that stops what the person is watching (stopping or replacing what "
         "plays, removing a download, restarting Kodi or the device), ask them to confirm, unless they asked for "
         "exactly that.\n"
         "- Answer in {language}, in plain text without Markdown, in one to three short sentences.")
VOICE = "(Asked by voice: answer in one or two short sentences, without lists, symbols or web addresses.)"


def brief(language):
    return BRIEF.format(language=language or "English")


def prompt_of(text, voice):
    """What the program is asked: the message, with a note when it came by voice, as the answer is read aloud."""
    return "%s\n\n%s" % (VOICE, text) if voice else text


def speakable(text):
    """An answer as it is read aloud: without the marks of Markdown, on one line."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text or "")
    text = re.sub(r"^\s*[-•*]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`#>|]+", "", text)
    return " ".join(text.split())


def question_of(headers, body):
    """The question in a request to /ask: the text field of JSON or of a form, or the body itself."""
    kind = headers.get("content-type", "").lower()
    text = body.decode("utf-8", "replace")
    if "json" in kind:
        try:
            value = json.loads(text)
        except ValueError:
            return ""
        if isinstance(value, dict):
            value = next((value[key] for key in ("text", "question", "prompt", "q") if isinstance(value.get(key), str)), "")
        return value.strip()[:MAX_QUESTION] if isinstance(value, str) else ""
    if "x-www-form-urlencoded" in kind:
        fields = parse_qs(text, keep_blank_values=True)
        found = next((fields[key][0] for key in ("text", "question", "q") if fields.get(key)), None)
        if found is not None:
            return found.strip()[:MAX_QUESTION]
        # curl --data sends plain text as a form.
    return text.strip()[:MAX_QUESTION]


def response(status, kind, body, extra=None):
    headers = {"Content-Type": kind}
    headers.update(extra or {})
    return status, headers, body.encode("utf-8") if isinstance(body, str) else body


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as source:
            value = json.load(source)
    except (OSError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = "%s.%s.tmp" % (path, uuid.uuid4().hex[:8])
    with open(temporary, "w", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False)
    os.replace(temporary, path)


def stop_process(process):
    """Stop a program and what it started: it runs in a process group of its own."""
    if process is None or process.poll() is not None:
        return
    for sign in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sign)
        except OSError:
            return
        try:
            process.wait(3)
            return
        except subprocess.TimeoutExpired:
            pass


def short(text, size=NOTICE):
    text = " ".join((text or "").split())
    return text if len(text) <= size else text[:size - 1] + "…"


class Turn:
    """One message to the program of an assistant, run in folder with the MCP server alone. told is given each thing
    the Reader makes of what it prints. go() runs it and says how it ended, as (how, detail): done; failed, with the
    failure; stopped; expired; or ended, without saying it was done, with the last line it wrote of itself."""

    def __init__(self, key, run, folder, told, seconds=TURN_SECONDS, log=lambda message: None):
        self.key, self.run, self.folder, self.told, self.seconds, self.log = key, run, folder, told, seconds, log
        self.process = None
        self.result = None
        self.stopped = self.expired = False
        self.errors = collections.deque(maxlen=20)

    def go(self):
        try:
            os.makedirs(self.folder, exist_ok=True)
            for name, text in self.run.files:
                path = os.path.join(self.folder, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as output:
                    output.write(text)
            if self.stopped:
                return ("stopped", None)
            self.process = subprocess.Popen([agents.program(self.key)] + self.run.args, cwd=self.folder,
                                            env=agents.environment(self.key), stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        except OSError as error:
            return ("ended", str(error))
        threading.Thread(target=self.write, daemon=True).start()
        aside = threading.Thread(target=self.aside, daemon=True)
        aside.start()
        timer = threading.Timer(self.seconds, self.expire)
        timer.daemon = True
        timer.start()
        reader = agents.Reader(self.key)
        try:
            for raw in iter(self.process.stdout.readline, b""):
                for item in reader.line(raw.decode("utf-8", "replace")):
                    self.note(item)
            for item in reader.close():
                self.note(item)
            self.process.wait()
        finally:
            timer.cancel()
            stop_process(self.process)
        aside.join(2)
        if self.result and self.result[0] == "done":
            return ("done", None)
        if self.result:
            return ("failed", self.result)
        if self.stopped:
            return ("stopped", None)
        if self.expired:
            return ("expired", None)
        printed = agents.printed_failure("\n".join(self.errors))
        if printed:
            return ("failed", printed)
        return ("ended", self.errors[-1] if self.errors else "exit %s" % self.process.returncode)

    def write(self):
        try:
            self.process.stdin.write(self.run.input.encode("utf-8"))
        except OSError:
            pass
        try:
            self.process.stdin.close()
        except OSError:
            pass

    def aside(self):
        for raw in iter(self.process.stderr.readline, b""):
            line = scrubbed(raw.decode("utf-8", "replace").strip())
            if line:
                self.errors.append(line[:300])

    def note(self, item):
        if item[0] in ("done", "failed") and self.result is None:
            self.result = item
            # It said it is done: it ends now, or it is ended.
            ender = threading.Timer(END_SECONDS, stop_process, (self.process,))
            ender.daemon = True
            ender.start()
        try:
            self.told(item)
        except Exception as error:
            self.log("a step could not be shown: %s" % scrubbed(error))

    def stop(self):
        self.stopped = True
        stop_process(self.process)

    def expire(self):
        self.expired = True
        stop_process(self.process)


def new_token():
    return "".join(secrets.choice(TOKEN_LETTERS) for _ in range(TOKEN_SIZE))


class Visit:
    """A page for one device, at /<route>/<token>: its address, the QR code of that address, when it ends, and the
    device that opened it first, the only one it opens for then."""

    def __init__(self, token, address, qr, seconds=SIGNIN_SECONDS):
        self.token, self.address, self.qr = token, address, qr
        self.started = time.time()
        self.expires = self.started + seconds
        self.client = None
        self.closed = False

    def opens(self, token, client):
        """Whether token opens this page for client."""
        return not self.closed and len(token) == TOKEN_SIZE and time.time() <= self.expires and \
            hmac.compare_digest(token.encode("utf-8", "replace"), self.token.encode("utf-8")) and \
            self.client in (None, client)


class SignIn(Visit):
    """A sign-in going on: its program, its page, and how it goes: starting, waiting (for the person), sent (the
    code), done, failed, expired or cancelled."""

    def __init__(self, key, token, address, qr):
        super().__init__(token, address, qr, SIGNIN_SECONDS)
        self.key = key
        self.state = "starting"
        self.error = ""
        self.process = None


class Manager:
    """The assistants of the service. folder is the profile of the add-on; text(number, *values) the words of the TV
    in the language of Kodi; language() that language, as (English name, code); notify(message, heading, seconds)
    shows a notification on the TV; endpoint() the port and key of the MCP server while it runs, else None; ip() the
    address of the device on the network; tool_names() the tools of the server."""

    def __init__(self, folder, text, language, log, notify, endpoint, ip, tool_names):
        self.folder = folder
        self.text, self.language, self.log, self.notify = text, language, log, notify
        self.endpoint, self.ip, self.tool_names = endpoint, ip, tool_names
        self.lock = threading.RLock()
        # One message at a time goes to the conversation, from the window or by voice.
        self.turn_lock = threading.Lock()
        self.stopping = threading.Event()
        saved = read_json(self.path("assistants.json"), {})
        self.chosen = saved.get("chosen") if saved.get("chosen") in agents.AGENTS else ""
        self.agents = {key: dict({"installed": False, "version": "", "signed_in": None, "busy": "", "done": 0,
                                  "total": 0, "error": "", "checked": 0, "unsupported": ""},
                                 **{name: value for name, value in (saved.get("agents") or {}).get(key, {}).items()
                                    if name in ("installed", "version", "signed_in", "checked")})
                       for key in agents.ORDER}
        chat = read_json(self.path("chat.json"), {})
        self.chat = {"agent": chat.get("agent", ""), "session": chat.get("session", ""), "running": False,
                     "rows": [row for row in chat.get("rows", []) if isinstance(row, dict)][-MAX_ROWS:]}
        for row in self.chat["rows"]:
            if row.get("state") == "running":
                row["state"] = "failed"
        self.turn = None
        self.signin = None
        self.siri = None
        self.cancels = {}
        self.saved_at = 0
        self.thread = None

    # Files

    def path(self, *names):
        return os.path.join(self.folder, *names)

    def save(self):
        """Write assistants.json, what the window shows of the assistants."""
        with self.lock:
            signin = None
            if self.signin and self.signin.state in ACTIVE_SIGNIN:
                current = self.signin
                process = current.process
                signin = {"agent": current.key, "state": current.state, "address": current.address,
                          "qr": current.qr, "code": process.code if process else "",
                          "needs_code": bool(process and process.needs_code), "expires": current.expires,
                          "error": current.error}
            siri = self.siri
            if siri and (siri.closed or time.time() > siri.expires):
                siri = None
            siri = {"address": siri.address, "qr": siri.qr, "expires": siri.expires} if siri else None
            value = {"chosen": self.chosen, "agents": self.agents, "signin": signin, "siri": siri}
            try:
                write_json(self.path("assistants.json"), value)
            except OSError as error:
                self.log("the state of the assistants could not be saved: %s" % error)
            self.saved_at = time.time()

    def save_chat(self):
        with self.lock:
            self.chat["rows"] = self.chat["rows"][-MAX_ROWS:]
            try:
                write_json(self.path("chat.json"), self.chat)
            except OSError as error:
                self.log("the chat could not be saved: %s" % error)

    # Commands of the window

    def start(self):
        for key in agents.ORDER:
            self.agents[key]["unsupported"] = install.unsupported(key)
            self.agents[key]["installed"] = agents.installed(key)
        self.save()
        self.save_chat()
        self.thread = threading.Thread(target=self.commands, daemon=True)
        self.thread.start()

    def stop(self):
        self.stopping.set()
        for cancel in list(self.cancels.values()):
            cancel.set()
        if self.turn:
            self.turn.stop()
        if self.signin and self.signin.process:
            self.signin.process.stop()
        if self.thread:
            self.thread.join(2)

    def commands(self):
        folder = self.path("commands")
        while not self.stopping.wait(COMMAND_SECONDS):
            try:
                names = sorted(name for name in os.listdir(folder) if name.endswith(".json"))
            except OSError:
                continue
            for name in names:
                path = os.path.join(folder, name)
                command = read_json(path, {})
                try:
                    os.remove(path)
                except OSError:
                    pass
                if time.time() - (command.get("time") or 0) > STALE_SECONDS:
                    continue
                try:
                    self.do(command)
                except Exception as error:
                    self.log("the command %s failed: %s" % (command.get("action"), scrubbed(error)))

    def do(self, command):
        action, key = command.get("action"), command.get("agent")
        if key is not None and key not in agents.AGENTS:
            return
        if action == "refresh":
            self.later(self.check_all, bool(command.get("force")))
        elif action in ("install", "update"):
            self.later(self.install, key, action == "update")
        elif action == "cancel":
            cancel = self.cancels.get(key)
            if cancel:
                cancel.set()
        elif action == "sign_out":
            self.later(self.sign_out, key)
        elif action == "sign_in":
            self.sign_in(key)
        elif action == "code":
            self.send_code(str(command.get("code") or ""))
        elif action == "cancel_sign_in":
            self.cancel_sign_in()
        elif action == "choose":
            self.choose(key)
        elif action == "ask":
            self.ask(str(command.get("text") or "").strip()[:MAX_QUESTION])
        elif action == "stop":
            turn = self.turn
            if turn:
                turn.stop()
        elif action == "new_chat":
            self.new_chat()
        elif action == "siri":
            self.show_siri()
        elif action == "close_siri":
            self.close_siri()

    def later(self, target, *arguments):
        threading.Thread(target=target, args=arguments, daemon=True).start()

    # State of the assistants

    def check_all(self, force=False):
        for key in agents.ORDER:
            state = self.agents[key]
            if force or time.time() - state["checked"] > CHECK_SECONDS or state["installed"] != agents.installed(key):
                self.check(key)

    def check(self, key):
        """Whether the program of an assistant is installed, which version, and whether it is signed in."""
        state = self.agents[key]
        if state["busy"] in ("downloading", "installing"):
            return
        with self.lock:
            state["busy"] = "checking"
        self.save()
        present, version, signed = agents.installed(key), "", None
        try:
            if present:
                version = install.installed_version(key)
                signed = self.signed_in(key)
        finally:
            with self.lock:
                state.update(installed=present, version=version, busy="", checked=time.time(), signed_in=signed)
                if self.chosen == key and not present:
                    self.chosen = ""
            self.save()

    def signed_in(self, key):
        try:
            done = subprocess.run([agents.program(key)] + agents.sign_in_check(key), env=agents.environment(key),
                                  cwd=agents.home(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return agents.signed_in(key, done.returncode == 0, done.stdout.decode("utf-8", "replace"))

    def install(self, key, update=False):
        """Install the program of an assistant, or update it when there is a newer version."""
        state = self.agents[key]
        with self.lock:
            if key in self.cancels:
                return
            cancel = self.cancels[key] = threading.Event()
            state.update(busy="checking", done=0, total=0, error="")
        self.save()
        name = agents.AGENTS[key].name

        def progress(phase, done, total):
            with self.lock:
                state.update(busy=phase, done=done, total=total)
            if phase != "downloading" or time.time() - self.saved_at > 0.5 or done == total:
                self.save()

        try:
            release = install.latest(key)
            current = install.installed_version(key) if agents.installed(key) else ""
            if update and current and not agents.newer(release.version, current):
                self.notify(self.text(TEXT["up_to_date"], name, current))
            else:
                version = install.install(key, progress, cancel.is_set, self.log, release)
                self.log("%s %s installed" % (key, version))
                self.notify(self.text(TEXT["installed"], name, version))
        except install.Cancelled:
            self.log("the install of %s was cancelled" % key)
        except install.InstallError as error:
            self.log("%s could not be installed: %s" % (key, scrubbed(error)))
            reason = self.text(TEXT.get(error.reason, TEXT["setup"]))
            with self.lock:
                state["error"] = reason
            self.notify(self.text(TEXT["not_installed"], name, reason))
        except Exception as error:
            self.log("%s could not be installed: %s: %s" % (key, type(error).__name__, scrubbed(error)))
            self.notify(self.text(TEXT["not_installed"], name, self.text(TEXT["setup"])))
        finally:
            with self.lock:
                self.cancels.pop(key, None)
                state.update(busy="", done=0, total=0)
            self.check(key)

    def sign_out(self, key):
        if not agents.installed(key):
            return
        with self.lock:
            self.agents[key]["busy"] = "signing_out"
        self.save()
        try:
            subprocess.run([agents.program(key)] + agents.logout(key), env=agents.environment(key), cwd=agents.home(),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.log("%s could not sign out: %s" % (key, error))
        with self.lock:
            self.agents[key]["busy"] = ""
        self.log("signed out of %s" % key)
        self.notify(self.text(TEXT["signed_off"], agents.AGENTS[key].name))
        self.check(key)

    def ready(self):
        """The assistant to ask: the one chosen in the window, while it is installed, else the first that is signed
        in. None when none is."""
        chosen = self.agents.get(self.chosen)
        if chosen and chosen["installed"] and chosen["signed_in"] is not False:
            return self.chosen
        return next((key for key in agents.ORDER if self.agents[key]["installed"] and self.agents[key]["signed_in"]), None)

    def choose(self, key):
        with self.lock:
            self.chosen = key
            changed = self.chat["agent"] not in ("", key)
        self.save()
        if changed and not self.chat["running"]:
            self.new_chat(key)

    # Signing in

    def sign_in(self, key):
        """Start the sign-in of an assistant: its program, and the page of its QR code on the TV."""
        if not agents.installed(key):
            return
        self.cancel_sign_in(save=False)
        token = new_token()
        address = self.page_address("signin", token)
        current = SignIn(key, token, address, self.qr_path("signin"))
        with self.lock:
            self.signin = current
        if not address:
            current.state, current.error = "failed", self.text(TEXT["server_off"])
            self.save()
            return
        try:
            page.qr_png(address, current.qr)
            current.process = login.Login(key, lambda process: self.sign_in_changed(current), SIGNIN_SECONDS)
            current.process.start()
        except Exception as error:
            self.log("the sign-in of %s could not start: %s" % (key, scrubbed(error)))
            current.state, current.error = "failed", self.text(TEXT["signin_failed"], type(error).__name__)
            self.save()
            return
        self.log("sign-in of %s started" % key)
        self.save()

    def sign_in_changed(self, current):
        if current is not self.signin or current.state in ("done", "cancelled", "expired"):
            return
        process = current.process
        if process.finished:
            self.later(self.sign_in_ended, current)
            return
        with self.lock:
            if process.code_sent:
                current.state = "sent"
            elif process.url or process.code:
                current.state = "waiting"
        self.save()

    def sign_in_ended(self, current):
        signed = self.signed_in(current.key) if current.state != "cancelled" else None
        with self.lock:
            if current.state == "cancelled":
                pass
            elif signed:
                current.state = "done"
            elif time.time() > current.expires or current.process.stopped:
                current.state = "expired"
            else:
                current.state = "failed"
                current.error = self.text(TEXT["signin_failed"], current.process.failure() or
                                          "exit %s" % current.process.exit_code)
            if signed is not None:
                self.agents[current.key]["signed_in"] = signed
        if current.state == "done":
            self.log("signed in to %s" % current.key)
            self.notify(self.text(TEXT["signed_in"], agents.AGENTS[current.key].name))
            with self.lock:
                if not self.chosen or not self.agents[self.chosen]["signed_in"]:
                    self.chosen = current.key
        elif current.state == "failed":
            self.log("the sign-in of %s did not finish: %s" % (current.key, current.process.failure()))
        self.save()

    def send_code(self, code):
        current = self.signin
        if current and current.process and current.state == "waiting" and current.process.needs_code:
            current.process.send(code)

    def cancel_sign_in(self, save=True):
        current = self.signin
        if current and current.state in ACTIVE_SIGNIN:
            current.state = "cancelled"
            if current.process:
                current.process.stop()
        if save:
            self.save()

    def signin_route(self, method, rest, headers, body, client, failed):
        """/signin/<token>: the page of the sign-in, for the first device that opens it, for ten minutes."""
        token, _, extra = rest.strip("/").partition("/")
        current = self.signin
        language = self.language()[1]
        words = {name: self.text(number) for name, number in PAGE.items()}
        refused = self.refused(current, token, client, headers, failed, words, language)
        if refused:
            return refused
        process = current.process
        if extra == "state":
            return response(200, "application/json", json.dumps({"state": current.state}))
        if extra:
            return response(404, "text/plain; charset=utf-8", "not found")
        if method == "POST":
            code = parse_qs(body.decode("utf-8", "replace")).get("code", [""])[0].strip()
            if code:
                self.send_code(code[:4096])
            return response(303, "text/plain; charset=utf-8", "", {"Location": "/signin/%s" % current.token})
        if method not in ("GET", "HEAD"):
            return response(405, "text/plain; charset=utf-8", "use GET or POST", {"Allow": "GET, POST"})
        nonce = secrets.token_urlsafe(12)
        agent = agents.AGENTS[current.key]
        state = current.state if current.state != "cancelled" else "expired"
        html = page.signin(words, language, agent.name, agent.account, process.url if process else "",
                           process.code if process else "", bool(process and process.needs_code), state, nonce)
        return response(200, "text/html; charset=utf-8", html, self.page_headers(nonce))

    def page_address(self, route, token):
        """The address of a page for one device, on the network, or empty while the server is off."""
        endpoint, ip = self.endpoint(), self.ip()
        if not endpoint or not ip:
            self.log("no page: %s" % ("the server is off" if not endpoint else "the address of the device is not known"))
            return ""
        return "http://%s:%d/%s/%s" % (ip, endpoint[0], route, token)

    def qr_path(self, name):
        """Where a QR code is drawn, the others removed. A new name each time: Kodi keeps the pictures it showed by
        their path."""
        folder = self.path("qr")
        os.makedirs(folder, exist_ok=True)
        for old in os.listdir(folder):
            if old.startswith(name + "-"):
                try:
                    os.remove(os.path.join(folder, old))
                except OSError:
                    pass
        return os.path.join(folder, "%s-%s.png" % (name, uuid.uuid4().hex[:12]))

    def refused(self, current, token, client, headers, failed, words, language):
        """The answer to a request for a page for one device that it does not open, else None, and the device is
        the one it opens for from then on. A wrong token counts as a wrong key."""
        if current is None or not current.opens(token, client):
            if current is None or not hmac.compare_digest(token.encode("utf-8", "replace"), current.token.encode("utf-8")):
                failed()
            return response(404, "text/html; charset=utf-8", page.gone(words, language), self.page_headers(""))
        host = headers.get("host", "")
        origin = headers.get("origin")
        # Only at the address of the device, so no other name can reach it through DNS rebinding.
        if not IP_HOST.match(host) or (origin and origin.rstrip("/") != "http://" + host):
            return response(403, "text/plain; charset=utf-8", "forbidden")
        current.client = client
        return None

    @staticmethod
    def page_headers(nonce):
        script = "'nonce-%s'" % nonce if nonce else "'none'"
        # same-origin, and not no-referrer: with no-referrer the browser sends Origin: null with the form of the code,
        # which refused() takes for another site. Other sites still get no address of the page.
        return {"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src %s; "
                                           "connect-src 'self'; form-action 'self'; base-uri 'none'; "
                                           "frame-ancestors 'none'" % script,
                "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY"}

    # The conversation

    def new_chat(self, key=None):
        turn = self.turn
        if turn:
            turn.stop()
        with self.lock:
            self.chat = {"agent": key or self.chosen, "session": "", "running": self.chat["running"], "rows": []}
        self.save_chat()

    def row(self, kind, text="", **more):
        with self.lock:
            self.chat["rows"].append(dict({"kind": kind, "text": text, "time": time.time()}, **more))
        self.save_chat()

    def ask(self, text):
        """A message typed in the window, asked of the chosen assistant, unless one is being answered."""
        if text and self.turn_lock.acquire(blocking=False):
            self.later(self.converse_then_free, text)

    def converse_then_free(self, text):
        try:
            self.converse(text)
        finally:
            self.turn_lock.release()

    def wait_server(self):
        """The port and key of the server, waiting a little when it is starting."""
        end = time.time() + SERVER_WAIT_SECONDS
        while not self.stopping.is_set():
            endpoint = self.endpoint()
            if endpoint or time.time() > end:
                return endpoint
            time.sleep(0.5)
        return None

    def converse(self, text, voice=False):
        """Ask the chosen assistant, in the conversation, whose steps and answers are shown as they come. Returns the
        answer and, when there is none or it went wrong, what is said of it. The turn lock is held."""
        key = self.ready()
        self.row("user", text, via="voice" if voice else "")
        if not key:
            message = self.text(TEXT["none_ready"])
            self.row("error", message)
            return None, message
        name = agents.AGENTS[key].name
        said = []

        def told(item):
            if item[0] == "said":
                said.append(item[1])
            self.shown(item)

        with self.lock:
            if self.chat["agent"] != key:
                self.chat.update(agent=key, session="")
            self.chat["running"] = True
        self.save_chat()
        message = reply = None
        try:
            if not self.wait_server():
                message = self.text(TEXT["server_off"])
                self.row("error", message)
                return None, message
            session = self.chat["session"] or None
            outcome = self.go(key, prompt_of(text, voice), session, told)
            if outcome[0] == "failed" and outcome[1][1] == "forgotten" and session:
                # The conversation is no longer there: it starts again, without what was said before.
                with self.lock:
                    self.chat["session"] = ""
                outcome = self.go(key, prompt_of(text, voice), None, told)
            message = self.outcome(key, outcome)
            if message:
                self.row("error" if outcome[0] in ("failed", "ended", "expired") else "note", message)
            reply = said[-1] if outcome[0] == "done" and said else None
            return reply, message
        except Exception as error:
            self.log("the assistant failed: %s: %s" % (type(error).__name__, scrubbed(error)))
            message = self.text(TEXT["not_started"], name, type(error).__name__)
            self.row("error", message)
            return None, message
        finally:
            with self.lock:
                self.chat["running"] = False
                for row in self.chat["rows"]:
                    if row.get("state") == "running":
                        row["state"] = "failed"
                # How it ended, for the window: after an answer to a message typed on the TV, it opens the keyboard
                # again, with the answer. The answer is empty when it was stopped or went wrong.
                self.chat["ended"] = {"time": time.time(), "via": "voice" if voice else "", "agent": key,
                                      "answer": reply or ""}
                self.turn = None
            self.save_chat()

    def go(self, key, text, session, told):
        """Ask a program once, with the server, in its own folder of the profile."""
        endpoint = self.endpoint()
        if not endpoint:
            return ("ended", "the server is off")
        address = "http://127.0.0.1:%d/mcp/%s" % endpoint
        try:
            names = list(self.tool_names())
        except Exception:
            names = []
        run = agents.run(key, text, address, session, brief(self.language()[0]), names, agents.home())
        turn = Turn(key, run, self.path("assistant", key), told, TURN_SECONDS, self.log)
        self.turn = turn
        started = time.time()
        outcome = turn.go()
        self.log("%s answered: %s (%.0f s)" % (key, outcome[0] if outcome[0] != "failed" else "failed, %s" % outcome[1][1],
                                               time.time() - started))
        if outcome[0] == "failed" and outcome[1][1] == "signed_out":
            with self.lock:
                self.agents[key]["signed_in"] = False
            self.save()
        if outcome[0] == "ended":
            self.log("%s ended without an answer: %s" % (key, scrubbed(outcome[1] or "")[:300]))
        return outcome

    def shown(self, item):
        """What a program told, in the conversation."""
        kind = item[0]
        with self.lock:
            rows = self.chat["rows"]
            if kind == "session":
                self.chat["session"] = item[1]
            elif kind == "said":
                rows.append({"kind": "answer", "text": item[1], "time": time.time()})
            elif kind == "began":
                rows.append({"kind": "step", "id": item[1], "tool": item[2], "given": item[3], "state": "running",
                             "time": time.time()})
            elif kind == "ended":
                for row in reversed(rows):
                    if row.get("kind") == "step" and row.get("id") == item[1]:
                        row["state"] = "ok" if item[2] is None else "failed"
                        if item[2]:
                            row["error"] = scrubbed(item[2])[:200]
                        break
            else:
                return
        self.save_chat()

    def outcome(self, key, outcome):
        """What is said of how a message ended, or None when it was answered."""
        name = agents.AGENTS[key].name
        kind, detail = outcome
        if kind == "done":
            return None
        if kind == "stopped":
            return self.text(TEXT["stopped"])
        if kind == "expired":
            return self.text(TEXT["expired"])
        if kind == "ended":
            return self.text(TEXT["nothing"], name)
        failure, why = detail[1], detail[2]
        if failure == "signed_out":
            return self.text(TEXT["signed_out"], name)
        if failure == "said":
            return self.text(TEXT["said"], name, scrubbed(why)[:300])
        return self.text(TEXT["stopped_as"], name, why or failure)

    # Questions by voice

    def ask_route(self, method, rest, headers, body, client, failed):
        """/ask: a question, as text, answered as text, for an iPhone that reads it aloud."""
        if method != "POST":
            return response(405, "text/plain; charset=utf-8", "use POST", {"Allow": "POST"})
        text = question_of({key.lower(): value for key, value in headers.items()}, body)
        if not text:
            return response(400, "text/plain; charset=utf-8", self.text(TEXT["empty"]))
        return response(200, "text/plain; charset=utf-8", self.answer(text))

    def answer(self, text):
        """The answer of the assistant to a question by voice, or why there is none, in words to be read aloud. It
        goes to the conversation of the window, after the message being answered, and the TV shows it asked and its
        answer."""
        if not self.turn_lock.acquire(timeout=ASK_WAIT_SECONDS):
            return self.text(TEXT["busy"])
        heading = self.text(TEXT["assistant"])
        try:
            self.notify(short(text), heading, 6000)
            reply, message = self.converse(text, voice=True)
            spoken = speakable(reply) if reply else speakable(message)
            self.notify(short(spoken), heading, 10000)
            return spoken
        finally:
            self.turn_lock.release()

    # Setting up Siri

    def show_siri(self):
        """Show on the TV the QR code of the page that sets up Siri, for one device and ten minutes."""
        token = new_token()
        address = self.page_address("siri", token)
        if not address:
            self.notify(self.text(TEXT["server_off"]))
            return
        current = Visit(token, address, self.qr_path("siri"), SIGNIN_SECONDS)
        try:
            page.qr_png(address, current.qr)
        except Exception as error:
            self.log("the QR code could not be drawn: %s" % type(error).__name__)
            return
        with self.lock:
            if self.siri:
                self.siri.closed = True
            self.siri = current
        self.save()

    def close_siri(self):
        with self.lock:
            if self.siri:
                self.siri.closed = True
            self.siri = None
        self.save()

    def siri_route(self, method, rest, headers, body, client, failed):
        """/siri/<token>: the page that sets up Siri, with the address of /ask with the key, for the first device that
        opens it, for ten minutes, and /siri/<token>/<language>/TV.shortcut, the shortcut it adds."""
        token, _, wanted = rest.strip("/").partition("/")
        language = self.language()[1]
        words = {name: self.text(number) for name, number in SIRI_PAGE.items()}
        refused = self.refused(self.siri, token, client, headers, failed, words, language)
        if refused:
            return refused
        if method not in ("GET", "HEAD"):
            return response(405, "text/plain; charset=utf-8", "use GET", {"Allow": "GET"})
        if wanted:
            return self.shortcut(wanted)
        endpoint = self.endpoint()
        if not endpoint:
            return response(503, "text/plain; charset=utf-8", self.text(TEXT["server_off"]))
        # The shortcut in the language of the phone first, as Siri speaks it.
        spoken = headers.get("accept-language", "").strip().lower()[:2]
        shortcuts = sorted(SHORTCUT_LANGUAGES, key=lambda item: item[0] != spoken)
        links = [(name, "/siri/%s/%s/%s" % (token, code, SHORTCUT_FILE)) for code, name in shortcuts]
        nonce = secrets.token_urlsafe(12)
        html = page.siri(words, language, "http://%s/ask/%s" % (headers.get("host", ""), endpoint[1]), links, nonce)
        return response(200, "text/html; charset=utf-8", html, self.page_headers(nonce))

    @staticmethod
    def shortcut(wanted):
        """The file of the shortcut TV in a language, as <language>/TV.shortcut, which the Shortcuts app adds."""
        code, _, name = wanted.partition("/")
        if code not in dict(SHORTCUT_LANGUAGES) or name != SHORTCUT_FILE:
            return response(404, "text/plain; charset=utf-8", "not found")
        try:
            with open(os.path.join(SHORTCUTS, code, SHORTCUT_FILE), "rb") as source:
                data = source.read()
        except OSError:
            return response(404, "text/plain; charset=utf-8", "not found")
        return response(200, "application/octet-stream", data,
                        {"Content-Disposition": 'attachment; filename="%s"' % SHORTCUT_FILE,
                         "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin"})

    def routes(self):
        """The pages of the assistants on the server of Easy AI: /ask, which needs the key, /signin and /siri."""
        return {"/ask": (self.ask_route, True), "/signin": (self.signin_route, False),
                "/siri": (self.siri_route, False)}
