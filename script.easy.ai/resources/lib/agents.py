"""The assistants Easy AI runs on this device: Claude Code, Codex and Antigravity, the command-line programs of
Anthropic, OpenAI and Google, each signed in with the account of the user. For each: where its program is, how it is
started for one message, with the MCP server of Easy AI as its only tool, how it signs in and out, and how what it
prints is read.

How each program is started and read follows Broidy, whose assistants are the same three programs. Free of Kodi
imports, so it can be tested with a regular Python 3 interpreter.
"""

import json
import os
import re


# What the programs call the MCP server of Easy AI.
NAME = "kodi"
ORDER = ("claude", "codex", "antigravity")
# The most that is told of what a tool was given.
GIVEN = 80
# Features of Codex that reach beyond its MCP servers: plugins, apps, a browser, the computer, a shell, pictures and
# files of pictures, and the daemon that stays running and updates it.
CODEX_OFF = ("plugins", "apps", "browser_use", "browser_use_external", "in_app_browser", "computer_use", "shell_tool",
             "image_generation", "view_image", "daemon_auto_start", "daemon_updates")
VERSION = re.compile(r"(?<![\d.])(\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?)")


class Agent:
    """One assistant: its key, its name, its maker, the account it signs in with, its program in ~/.local/bin and the
    page of its maker that says which plans include it."""

    def __init__(self, key, name, maker, account, program, plans):
        self.key, self.name, self.maker, self.account, self.program, self.plans = key, name, maker, account, program, plans


AGENTS = {
    "claude": Agent("claude", "Claude Code", "Anthropic", "Claude", "claude", "claude.com/pricing"),
    "codex": Agent("codex", "Codex", "OpenAI", "ChatGPT", "codex", "chatgpt.com/pricing"),
    "antigravity": Agent("antigravity", "Antigravity", "Google", "Google", "agy", "antigravity.google"),
}


def home():
    return os.environ.get("HOME") or os.path.expanduser("~")


def bin_folder():
    return os.path.join(home(), ".local", "bin")


def program(key):
    """Where the program of an assistant is, as its maker's installer puts it."""
    return os.path.join(bin_folder(), AGENTS[key].program)


def installed(key):
    path = program(key)
    return os.path.isfile(path) and os.access(path, os.X_OK)


# Programs an assistant starts beside its own, from the same release, in ~/.local/bin: Codex calls its tools, the MCP
# server of Easy AI too, through its code mode host, and fails to call them without it.
HELPERS = {"codex": ("codex-code-mode-host",)}


def complete(key):
    """Whether the helpers of an installed program are there too."""
    return all(os.access(os.path.join(bin_folder(), name), os.X_OK) for name in HELPERS.get(key, ()))


def environment(key, base=None):
    """What a program is started with: the variables of Kodi, with ~/.local/bin in the PATH. Claude Code and
    Antigravity do not update themselves, so a download of hundreds of MB never starts while the TV is in use: Update
    in Easy AI does it."""
    found = dict(os.environ if base is None else base)
    found["HOME"] = home()
    path = found.get("PATH") or "/usr/bin:/bin:/usr/sbin:/sbin"
    if bin_folder() not in path.split(os.pathsep):
        path = bin_folder() + os.pathsep + path
    found["PATH"] = path
    found.setdefault("LANG", "C.UTF-8")
    found["NO_COLOR"] = "1"
    if key == "claude":
        found["DISABLE_AUTOUPDATER"] = "1"
    elif key == "antigravity":
        found["AGY_CLI_DISABLE_AUTO_UPDATE"] = "1"
    return found


# --- signing in -------------------------------------------------------------------------------------------------

def sign_in_check(key):
    """What a program is started with to say whether it is signed in, without asking anything."""
    return {"claude": ["auth", "status", "--json"], "codex": ["login", "status"], "antigravity": ["login", "--status"]}[key]


def signed_in(key, worked, printed):
    """Whether it is signed in, from how the check ended (worked: without an error) and all it printed. None where it
    cannot be told."""
    lower = printed.lower()
    if key == "claude":
        start = printed.find("{")
        if start < 0:
            return None
        try:
            said = json.loads(printed[start:])
        except ValueError:
            return None
        value = said.get("loggedIn") if isinstance(said, dict) else None
        return value if isinstance(value, bool) else None
    if key == "codex":
        if "not logged in" in lower:
            return False
        return True if worked and "logged in" in lower else None
    if "please sign in" in lower or "not logged in" in lower or "not signed in" in lower:
        return False
    return True if worked else None


def login(key):
    """The sign-in of a program, which runs in a terminal of its own: Claude Code and Antigravity show a link and wait
    for the code their page gives, Codex shows a link and a code to type there and waits."""
    return {"claude": ["auth", "login", "--claudeai"], "codex": ["login", "--device-auth"],
            "antigravity": ["login", "--no-browser"]}[key]


def logout(key):
    return {"claude": ["auth", "logout"], "codex": ["logout"], "antigravity": ["logout"]}[key]


def version_of(printed):
    """The version a program says it is, as 2.1.358 from "2.1.358 (Claude Code)" or "codex-cli 0.180.0"."""
    found = VERSION.search(printed or "")
    return found.group(1) if found else ""


def newer(version, than):
    """Whether version is newer than another, by the numbers of each."""
    def numbers(value):
        return [int(part) for part in re.findall(r"\d+", value.split("-")[0].split("+")[0])[:4]]
    return bool(version) and (not than or numbers(version) > numbers(than))


# --- one message --------------------------------------------------------------------------------------------------

class Run:
    """How a program is started for a message: what follows its name, what it reads once started, and the files it is
    to find in the folder it is started in, as (place there, text)."""

    def __init__(self, args, input="", files=()):
        self.args, self.input, self.files = list(args), input, list(files)


def run(key, prompt, address, session=None, brief="", tools=(), home_folder=None):
    """How the program of an assistant is started for a message: with the MCP server at address alone, and none of
    its own tools that run commands, write files or read the web. session goes on with a conversation."""
    if key == "claude":
        servers = json.dumps({"mcpServers": {NAME: {"type": "http", "url": address}}})
        # Low effort: what is asked of a TV takes a tool or two, and a person waits for each answer.
        args = ["-p", "--output-format", "stream-json", "--verbose", "--effort", "low", "--mcp-config", servers,
                "--strict-mcp-config", "--tools", "", "--allowedTools", "mcp__" + NAME, "--append-system-prompt", brief]
        if session:
            args += ["--resume", session]
        return Run(args, prompt)
    if key == "codex":
        args = ["exec"]
        if session:
            args += ["resume", session]
        args += ["--json", "--skip-git-repo-check", "--ignore-user-config", "--web-search", "disabled"]
        for feature in CODEX_OFF:
            args += ["-c", "features.%s=false" % feature]
        args += ["-c", 'sandbox_mode="read-only"',
                 "-c", "mcp_servers.%s.url=%s" % (NAME, json.dumps(address)),
                 "-c", 'mcp_servers.%s.default_tools_approval_mode="approve"' % NAME, "-"]
        # What it is told first goes before the first message; going on, the conversation has it.
        return Run(args, prompt if session else "%s\n\n%s" % (brief, prompt))
    folder = (home_folder or home()).rstrip("/")
    settings = {"agentMode": "", "permissions": {
        "allow": ["mcp(%s/*)" % NAME, "read_file(%s/.gemini/antigravity-cli/mcp/%s)" % (folder, NAME)],
        "deny": ["command(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "download_url(*)"]}}
    args = ["--output-format", "stream-json", "--sandbox", "--settings", json.dumps(settings)]
    if session:
        args += ["--conversation", session]
    # A message that begins as a flag does is none.
    args += ["-p", " " + prompt if prompt.startswith("-") else prompt]
    servers = {"mcpServers": {NAME: {"serverUrl": address, "tools": {tool: {"eager": True} for tool in tools}}}}
    return Run(args, "", [(".agents/mcp_config.json", json.dumps(servers, indent=2)), ("AGENTS.md", brief)])


# --- what a program prints ----------------------------------------------------------------------------------------

def said(text):
    """Something said, where it is more than nothing."""
    text = (text or "").strip() if isinstance(text, str) else ""
    return [("said", text)] if text else []


def tool_name(name):
    """A tool by its own name, without the name of the server before it, as the programs write one."""
    for before in ("mcp__%s__" % NAME, "mcp_%s_" % NAME, "%s__" % NAME):
        if name.startswith(before):
            return name[len(before):]
    return name


def short(text):
    """A text on one line, cut to what is told of what a tool was given."""
    line = " ".join(str(text).split())
    return line[:GIVEN] + "…" if len(line) > GIVEN else line


def given(arguments):
    """What a tool was given, in short: each thing by its name, without what is too long to say."""
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except ValueError:
            return ""
    if not isinstance(arguments, dict):
        return ""
    each = []
    for name, value in sorted(arguments.items()):
        if value is None:
            continue
        if isinstance(value, str):
            each.append("%s: %s" % (name, value))
        elif isinstance(value, list) and len(value) > 4:
            each.append("%s: %d items" % (name, len(value)))
        elif isinstance(value, dict):
            each.append("%s: …" % name)
        else:
            each.append("%s: %s" % (name, json.dumps(value, ensure_ascii=False)))
    return short(", ".join(each))


def first_text(content):
    """The first line of text in what a tool answered: a text itself, or the parts it is in."""
    text = content if isinstance(content, str) else ""
    if isinstance(content, list):
        text = next((part.get("text") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)), "")
    return (text.splitlines() or [""])[0].strip()


def signed_out_said(why):
    why = why.lower()
    return any(sign in why for sign in ("not logged in", "please run /login", "invalid api key", "authentication_error",
                                        "oauth token has expired", "401 unauthorized"))


def codex_failure(why):
    lower = why.lower()
    if "not logged in" in lower or "401 unauthorized" in lower:
        return ("failed", "signed_out", "")
    if "no rollout found" in lower or "session not found" in lower:
        return ("failed", "forgotten", "")
    if not why.strip():
        return ("failed", "stopped", "failed")
    return ("failed", "said", why.strip())


def printed_failure(printed):
    """A failure that a program told only on its error output, as Codex does when it is signed out, as
    ("failed", kind, text), or None."""
    lower = printed.lower()
    if signed_out_said(lower) or "not signed in" in lower or "please sign in" in lower:
        return ("failed", "signed_out", "")
    if "no rollout found" in lower or "session not found" in lower or "no conversation found" in lower:
        return ("failed", "forgotten", "")
    return None


def get(value, *keys):
    """value[key][key]..., or None where any is missing."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value


class Reader:
    """Reads what the program of an assistant prints, a line at a time, into what there is to tell:
    ("session", id) to go on with the conversation later, ("said", text) said to the person,
    ("began", id, tool, given) and ("ended", id, why it failed or None) for each step, ("done",) and
    ("failed", kind, text), kind being said, stopped, signed_out or forgotten."""

    def __init__(self, key):
        self.key = key
        self.saying = {}
        self.begun = []
        self.said = False

    def line(self, line):
        try:
            message = json.loads(line.strip())
        except ValueError:
            return []
        if not isinstance(message, dict):
            return []
        told = {"claude": self.claude, "codex": self.codex, "antigravity": self.antigravity}[self.key](message)
        self.said = self.said or any(item[0] == "said" for item in told)
        return told

    def claude(self, message):
        told = []
        parts = get(message, "message", "content")
        parts = parts if isinstance(parts, list) else []
        kind = message.get("type")
        if kind == "system" and message.get("subtype") == "init":
            if isinstance(message.get("session_id"), str):
                told.append(("session", message["session_id"]))
        elif kind == "assistant":
            for part in parts:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "text":
                    told += said(part.get("text"))
                elif part.get("type") == "tool_use":
                    told.append(("began", str(part.get("id") or ""), tool_name(str(part.get("name") or "")),
                                 given(part.get("input"))))
        elif kind == "user":
            for part in parts:
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    failed = first_text(part.get("content")) if part.get("is_error") is True else None
                    told.append(("ended", str(part.get("tool_use_id") or ""), failed))
        elif kind == "result":
            why = (message.get("result") or "").strip() if isinstance(message.get("result"), str) else ""
            if message.get("is_error") is True or message.get("subtype") != "success":
                if "No conversation found" in why:
                    told.append(("failed", "forgotten", ""))
                elif signed_out_said(why):
                    told.append(("failed", "signed_out", ""))
                elif why:
                    told.append(("failed", "said", why))
                else:
                    told.append(("failed", "stopped", str(message.get("subtype") or "error")))
            else:
                # What it ended on was said already; here it is said only where nothing was.
                if not self.said:
                    told += said(why)
                told.append(("done",))
        return told

    def codex(self, message):
        told = []
        item = message.get("item") if isinstance(message.get("item"), dict) else {}
        kind, item_kind = message.get("type"), item.get("type")
        item_id = str(item.get("id") or "")
        if kind == "thread.started":
            if isinstance(message.get("thread_id"), str):
                told.append(("session", message["thread_id"]))
        elif kind == "item.started" and item_kind == "mcp_tool_call":
            told.append(("began", item_id, tool_name(str(item.get("tool") or "")), given(item.get("arguments"))))
        elif kind == "item.started" and item_kind == "command_execution":
            told.append(("began", item_id, "shell", short(item.get("command") or "")))
        elif kind == "item.completed" and item_kind == "agent_message":
            told += said(item.get("text"))
        elif kind == "item.completed" and item_kind == "mcp_tool_call":
            failed = None
            if item.get("status") == "failed" or item.get("error") is not None:
                failed = get(item, "error", "message")
                if not isinstance(failed, str):
                    failed = first_text(get(item, "result", "content"))
            told.append(("ended", item_id, failed))
        elif kind == "item.completed" and item_kind == "command_execution":
            told.append(("ended", item_id, None if item.get("status") == "completed" else ""))
        elif kind == "turn.completed":
            told.append(("done",))
        elif kind == "turn.failed":
            why = get(message, "error", "message")
            told.append(codex_failure(why if isinstance(why, str) else ""))
        elif kind == "error":
            why = message.get("message") if isinstance(message.get("message"), str) else ""
            # It says so each time it tries the network again.
            if not why.startswith("Reconnecting"):
                told.append(codex_failure(why))
        return told

    def antigravity(self, message):
        told = []
        event = message.get("event")
        if not isinstance(event, str):
            return told
        about = message.get(event) if isinstance(message.get(event), dict) else {}
        if event == "init":
            conversation = message.get("conversation_id") or about.get("conversation_id")
            if isinstance(conversation, str):
                told.append(("session", conversation))
        elif event == "step_update":
            index = about.get("step_index") if isinstance(about.get("step_index"), int) else -1
            done = about.get("state") == "DONE"
            if about.get("step_type") == "agent_response":
                if isinstance(about.get("text_delta"), str):
                    self.saying[index] = self.saying.get(index, "") + about["text_delta"]
                if done:
                    told += self.spoken(index)
            elif about.get("step_type") == "tool":
                step = str(index)
                info = about.get("tool_info") if isinstance(about.get("tool_info"), dict) else {}
                name = info.get("name") or about.get("tool_name") or ""
                parameters = info.get("parameters")
                # Its way to a tool of a server is a tool of its own: what is told is the tool of the server.
                if name == "call_mcp_tool" and isinstance(parameters, dict):
                    name = next((parameters[key] for key in ("tool_name", "toolName", "tool")
                                 if isinstance(parameters.get(key), str)), name)
                    parameters = next((parameters[key] for key in ("arguments", "args", "input")
                                       if parameters.get(key) is not None), parameters)
                if step not in self.begun:
                    # What it was saying comes before what it does.
                    told += self.spoken(None)
                    self.begun.append(step)
                    told.append(("began", step, tool_name(str(name)), given(parameters)))
                if done:
                    error = info.get("error")
                    failed = None
                    if error not in (None, ""):
                        failed = error.get("message") if isinstance(error, dict) and isinstance(error.get("message"), str) else ""
                    told.append(("ended", step, failed))
        elif event == "result":
            told += self.spoken(None)
            if not self.said and not any(item[0] == "said" for item in told):
                told += said(about.get("response"))
            if about.get("status") == "SUCCESS":
                told.append(("done",))
            else:
                error = about.get("error")
                why = error if isinstance(error, str) else get(about, "error", "message")
                why = why.strip() if isinstance(why, str) else ""
                if "authentication" in why.lower():
                    told.append(("failed", "signed_out", ""))
                elif why:
                    told.append(("failed", "said", why))
                else:
                    told.append(("failed", "stopped", str(about.get("status") or "error").lower()))
        return told

    def spoken(self, step):
        """What it was saying a piece at a time, whole: in one step, or (None) in every step there is."""
        steps = [step] if step is not None else sorted(self.saying)
        told = []
        for index in steps:
            told += said(self.saying.pop(index, ""))
        return told

    def close(self):
        """Its program is over: what was still being said."""
        return self.spoken(None)
