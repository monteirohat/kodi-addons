"""Tools of other add-ons, as Easy Movie and Easy Channel, offered to the assistant with the tools of Kodi.

The modules of an add-on cannot be imported here: they read the identity of their add-on, which would be this one. So
an add-on offers its tools through a small contract, and answers them in its own script:

1. It declares its tools in resources/mcp.json: {"version": 1, "tools": [tool, ...]}, where each tool has a name made
   of letters, digits, _ and -, unique among all tools, a title, a description for the assistant, an inputSchema, the
   JSON Schema of its arguments, and may have annotations, as {"readOnlyHint": true}, and a timeout in seconds, 30 when
   not given, at most 300.
2. For a call, this service writes a request file, {"version": 1, "tool": name, "arguments": {...}, "response": path},
   and runs RunScript(<add-on id>,mcp,<request file>). The arguments are already checked against the inputSchema.
3. The script of the add-on writes the response file at once, by writing another file and renaming it:
   {"result": value} with text or any JSON value, or {"error": "message"} when the tool could not do what was asked.
   It may go on after that, as to open its window.

Only enabled add-ons are asked. A declaration that cannot be read, or a tool whose name is taken, is left out, and the
log says why once.
"""

import json
import os
import re
import threading
import time
import uuid

import xbmc
import xbmcvfs

from resources.lib.mcp import Tool, ToolError


DECLARATION = os.path.join("resources", "mcp.json")
DEFAULT_TIMEOUT, MAX_TIMEOUT = 30, 300
# Seconds for Kodi to start the script of an add-on, on top of the timeout of the tool.
START_SECONDS = 20
# Seconds the list of enabled add-ons is kept.
ADDONS_SECONDS = 10
# Request and response files older than this are left by a call that ended badly, and are removed.
STALE_SECONDS = 3600
TOOL_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def folder():
    return xbmcvfs.translatePath("special://temp/mcp")


def write(path, value):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False)
    os.replace(temporary, path)


def clean(now=None):
    """Remove the request and response files of calls that ended long ago."""
    now = now or time.time()
    try:
        names = os.listdir(folder())
    except OSError:
        return
    for name in names:
        path = os.path.join(folder(), name)
        try:
            if now - os.path.getmtime(path) > STALE_SECONDS:
                os.remove(path)
        except OSError:
            pass


def valid_tool(tool):
    """Why a tool of a declaration cannot be offered, or None."""
    if not isinstance(tool, dict):
        return "a tool is not an object"
    if not isinstance(tool.get("name"), str) or not TOOL_NAME.match(tool["name"]):
        return "invalid name %r" % tool.get("name")
    if not isinstance(tool.get("description"), str) or not tool["description"].strip():
        return "%s has no description" % tool["name"]
    schema = tool.get("inputSchema")
    if not isinstance(schema, dict) or schema.get("type") != "object":
        return "%s has no inputSchema of type object" % tool["name"]
    if "timeout" in tool and (not isinstance(tool["timeout"], int) or not 1 <= tool["timeout"] <= MAX_TIMEOUT):
        return "%s has an invalid timeout" % tool["name"]
    return None


class AddonTools:
    """Finds the tools that enabled add-ons declare, and calls them. rpc calls the JSON-RPC API of Kodi; taken is the
    set of names already used by the tools of Kodi."""

    def __init__(self, rpc, taken=(), log=lambda message: None, should_stop=lambda: False):
        self.rpc, self.taken, self.log, self.should_stop = rpc, set(taken), log, should_stop
        self.lock = threading.Lock()
        # Declarations read, by path, with the time of their file.
        self.declarations = {}
        self.addons, self.addons_time = [], 0
        self.warned = set()

    def enabled_addons(self):
        """Enabled add-ons with their name and folder, kept for a few seconds."""
        with self.lock:
            if time.time() - self.addons_time < ADDONS_SECONDS:
                return self.addons
        found = (self.rpc("Addons.GetAddons", enabled=True, properties=["name", "path"]) or {}).get("addons") or []
        with self.lock:
            self.addons, self.addons_time = found, time.time()
        return found

    def declaration(self, path):
        """The tools a declaration file holds, read again when it changes. [] when there is none."""
        try:
            stamp = os.stat(path).st_mtime_ns
        except OSError:
            return []
        cached = self.declarations.get(path)
        if cached and cached[0] == stamp:
            return cached[1]
        try:
            with open(path, encoding="utf-8") as source:
                value = json.load(source)
            if not isinstance(value, dict) or value.get("version") != 1 or not isinstance(value.get("tools"), list):
                raise ValueError("expected {\"version\": 1, \"tools\": [...]}")
        except (OSError, ValueError) as error:
            self.warn(path, "%s cannot be used: %s" % (path, error))
            value = {"tools": []}
        tools = []
        for tool in value["tools"]:
            problem = valid_tool(tool)
            if problem:
                self.warn(path + repr(problem), "%s: %s" % (path, problem))
            else:
                tools.append(tool)
        self.declarations[path] = (stamp, tools)
        return tools

    def warn(self, key, message):
        if key not in self.warned:
            self.warned.add(key)
            self.log(message)

    def tools(self):
        """The tools of the enabled add-ons, as tools of the server. A name already used is left out."""
        found, names = [], set(self.taken)
        for addon in sorted(self.enabled_addons(), key=lambda addon: addon["addonid"]):
            if not addon.get("path"):
                continue
            for tool in self.declaration(os.path.join(addon["path"], DECLARATION)):
                if tool["name"] in names:
                    self.warn(addon["addonid"] + tool["name"], "%s: the tool name %s is taken" % (addon["addonid"], tool["name"]))
                    continue
                names.add(tool["name"])
                found.append(self.tool(addon, tool))
        return found

    def names(self):
        """Names of the enabled add-ons that offer tools."""
        return sorted({addon.get("name") or addon["addonid"] for addon in self.enabled_addons()
                       if addon.get("path") and self.declaration(os.path.join(addon["path"], DECLARATION))})

    def tool(self, addon, declared):
        annotations = declared.get("annotations") or {}
        timeout = declared.get("timeout", DEFAULT_TIMEOUT)
        name = addon.get("name") or addon["addonid"]
        tool = Tool(declared["name"], "%s (add-on %s)" % (declared["description"].strip(), name), declared["inputSchema"],
                    lambda arguments: self.call(addon["addonid"], declared["name"], arguments, timeout),
                    title="%s: %s" % (name, declared.get("title") or declared["name"]),
                    read_only=bool(annotations.get("readOnlyHint")), destructive=bool(annotations.get("destructiveHint")),
                    idempotent=bool(annotations.get("idempotentHint")), open_world=bool(annotations.get("openWorldHint")))
        # The window of Easy AI lists the tools by the add-on that offers them.
        tool.addon_name, tool.short_title = name, declared.get("title") or declared["name"]
        return tool

    def call(self, addon_id, name, arguments, timeout=DEFAULT_TIMEOUT):
        """Run a tool in the script of its add-on and wait for its answer."""
        os.makedirs(folder(), exist_ok=True)
        call_id = uuid.uuid4().hex
        request = os.path.join(folder(), call_id + ".request.json")
        response = os.path.join(folder(), call_id + ".response.json")
        write(request, {"version": 1, "tool": name, "arguments": arguments, "response": response})
        try:
            xbmc.executebuiltin("RunScript(%s,mcp,%s)" % (addon_id, request))
            deadline = time.time() + timeout + START_SECONDS
            while not os.path.exists(response):
                if time.time() > deadline:
                    raise ToolError("The add-on %s did not answer in time." % addon_id)
                if self.should_stop():
                    raise ToolError("The server is stopping.")
                time.sleep(0.1)
            try:
                with open(response, encoding="utf-8") as source:
                    answer = json.load(source)
            except (OSError, ValueError):
                raise ToolError("The add-on %s gave an answer that cannot be read." % addon_id)
        finally:
            for path in (request, response):
                try:
                    os.remove(path)
                except OSError:
                    pass
        if isinstance(answer, dict) and "error" in answer:
            raise ToolError(str(answer["error"]))
        if not isinstance(answer, dict) or "result" not in answer:
            raise ToolError("The add-on %s gave an answer without a result." % addon_id)
        return answer["result"]
