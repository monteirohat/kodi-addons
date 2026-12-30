"""The sign-in of the program of an assistant, run as its maker made it, in a terminal of its own (a pty), since it
expects one: Claude Code and Antigravity show a link to sign in and wait for the code that page gives, Codex shows a
link and a code to type there, and waits until it is typed.

What it prints is kept here only: its links carry the parameters of the sign-in, and nothing of them, nor the codes,
is logged. Free of Kodi imports.
"""

import os
import re
import signal
import struct
import subprocess
import threading
import time

from resources.lib import agents


# What is kept of what it prints, from the end.
MAX_PRINTED = 1 << 16
# Columns of its terminal, wide enough that no link is cut in two lines.
COLUMNS = 1000
HYPERLINK = re.compile(r"\x1b\]8;[^;\x07\x1b]*;(https://[^\x07\x1b]+)(?:\x07|\x1b\\)")
CONTROL = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-9;?<=>]*[ -/]*[@-~]|\x1b[@-Z\\-_]|[\x00-\x08\x0b-\x1f\x7f]")
LINK = re.compile(r"https://[^\s\"'<>\x1b]+")
DEVICE_CODE = re.compile(r"\b([A-Z0-9]{4,5}-[A-Z0-9]{4,6})\b")


def plain(text):
    """What a terminal shows of text: without colors, the moves of its cursor and links' targets."""
    return CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


def read(key, printed):
    """What the sign-in printed so far tells: the link to sign in, the code to type there (Codex), and whether it
    waits for a code pasted back (Claude Code)."""
    shown = plain(printed)
    links = HYPERLINK.findall(printed) or LINK.findall(shown)
    if key == "claude":
        url = next((link for link in links if "/oauth/authorize" in link), links[0] if links else "")
    else:
        url = links[0] if links else ""
    found = {"url": url.rstrip(".,)"), "code": "", "needs_code": False}
    if key == "codex":
        code = DEVICE_CODE.search(shown.split(url, 1)[-1] if url else shown)
        found["code"] = code.group(1) if code else ""
    found["needs_code"] = key != "codex" and bool(re.search(r"paste (?:the |your )?(?:authorization )?code|enter (?:the |your )?(?:authorization )?code",
                                                            shown, re.IGNORECASE))
    return found


def last_line(printed):
    """The last line it printed, without links and codes, for the log and the TV."""
    lines = [line.strip() for line in plain(printed).split("\n") if line.strip()]
    line = lines[-1] if lines else ""
    line = DEVICE_CODE.sub("<code>", LINK.sub("<address>", line))
    return line[:200]


class Login:
    """One sign-in, running. on_change is called, from its own thread, when it shows its link or code, and when it
    ends. It stops by itself after seconds."""

    def __init__(self, key, on_change=lambda login: None, seconds=600):
        self.key = key
        self.on_change = on_change
        self.seconds = seconds
        self.printed = ""
        self.url = self.code = ""
        self.needs_code = False
        self.code_sent = False
        self.process = None
        self.master = None
        self.exit_code = None
        self.stopped = False
        self.started = time.time()
        self.lock = threading.Lock()

    def start(self):
        import pty
        import termios
        import fcntl
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, COLUMNS, 0, 0))
        except OSError:
            pass
        env = agents.environment(self.key)
        env.update(BROWSER="true", COLUMNS=str(COLUMNS), LINES="50", TERM="xterm-256color")
        env.pop("NO_COLOR", None)
        try:
            self.process = subprocess.Popen([agents.program(self.key)] + agents.login(self.key), stdin=slave,
                                            stdout=slave, stderr=slave, env=env, cwd=agents.home(),
                                            start_new_session=True, close_fds=True)
        finally:
            os.close(slave)
        self.master = master
        threading.Thread(target=self.reading, daemon=True).start()
        threading.Thread(target=self.timing, daemon=True).start()

    def reading(self):
        while True:
            try:
                data = os.read(self.master, 4096)
            except OSError:
                # EIO once the program is over and the terminal has no one at its other end.
                data = b""
            if not data:
                break
            self.feed(data.decode("utf-8", "replace"))
        try:
            self.exit_code = self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.kill()
            self.exit_code = -1
        try:
            os.close(self.master)
        except OSError:
            pass
        self.changed()

    def timing(self):
        while self.exit_code is None and not self.stopped:
            if time.time() - self.started > self.seconds:
                self.stop()
                break
            time.sleep(1)

    def feed(self, text):
        """What it printed, a piece at a time."""
        with self.lock:
            self.printed = (self.printed + text)[-MAX_PRINTED:]
            found = read(self.key, self.printed)
            news = (found["url"] and found["url"] != self.url) or found["code"] != self.code or \
                found["needs_code"] != self.needs_code
            self.url, self.code, self.needs_code = found["url"] or self.url, found["code"] or self.code, \
                found["needs_code"] or self.needs_code
        if news:
            self.changed()

    def changed(self):
        try:
            self.on_change(self)
        except Exception:
            pass

    @property
    def finished(self):
        return self.exit_code is not None

    def send(self, code):
        """Type the code its page gave, and Enter. Only once."""
        code = "".join(code.split())
        if self.finished or not code or self.code_sent:
            return False
        try:
            os.write(self.master, code.encode("utf-8") + b"\r")
        except OSError:
            return False
        self.code_sent = True
        self.changed()
        return True

    def stop(self):
        self.stopped = True
        self.kill()

    def kill(self):
        if self.process is None or self.process.poll() is not None:
            return
        for sign in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(self.process.pid, sign)
            except OSError:
                return
            try:
                self.process.wait(3)
                return
            except subprocess.TimeoutExpired:
                pass

    def failure(self):
        """The last line it printed, for the log, without links and codes."""
        return last_line(self.printed)
