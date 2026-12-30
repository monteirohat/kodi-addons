"""A small MCP server, so an AI assistant such as Claude or ChatGPT can use the tools of this device.

The Model Context Protocol is JSON-RPC 2.0 over HTTP, the Streamable HTTP transport. It is written here with the
standard library only, since add-ons cannot install packages. Both eras of the protocol are served:

- revision 2026-07-28 and later, without a handshake: each request carries its protocol version and the capabilities
  of the client in params._meta, the transport mirrors them in the MCP-Protocol-Version, Mcp-Method and Mcp-Name
  headers, and server/discover describes the server;
- revisions 2025-03-26 to 2025-11-25, which start with initialize. Sessions are optional there and none is kept, so
  every request stands alone in both eras.

Each POST gets one JSON answer. The server sends no event streams, so GET and DELETE get 405.

Access needs the secret key: as a Bearer token in the Authorization header, or in the path, /mcp/<key>, for the clients
that cannot send headers. A wrong key in the path gets 404, as any other path; a missing or wrong token gets 401. Many
wrong keys from one address in a minute block that address for the rest of the minute. Requests from web pages, which
carry an Origin header, are refused with 403, so a page cannot reach the server through DNS rebinding.

Other pages may be served beside /mcp, by routes: a private one needs the key as /mcp does, and refuses web pages; a
page of the device needs the key in its path, /<page>/<key>/..., and refuses web pages but its own, which calls itself
from the address of the device; a public one checks its own access, and counts what it refuses as wrong keys.

Some of those pages may also be served with TLS, on a port of their own, with a certificate of the device (see
tls.py): only them there. The handlers know which by headers[":scheme"], http or https, which the server sets, so no
client can send it.

Free of Kodi imports, so it can be tested with a regular Python 3 interpreter.
"""

import base64
import collections
import errno
import hmac
import json
import re
import socket
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit


# Revisions of the protocol, newest first.
MODERN_VERSIONS = ("2026-07-28",)
LEGACY_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
SUPPORTED_VERSIONS = MODERN_VERSIONS + LEGACY_VERSIONS
# A legacy request without the MCP-Protocol-Version header is of the first revision with this transport.
UNNAMED_VERSION = "2025-03-26"
# Revisions in which a POST may carry several messages in an array.
BATCH_VERSIONS = ("2025-03-26",)
META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
META_SERVER = "io.modelcontextprotocol/serverInfo"
ENDPOINT = "/mcp"
MAX_BODY = 1 << 20
# Seconds a connection may stay idle between requests.
IDLE_SECONDS = 60
# Seconds a client has for the TLS handshake.
HANDSHAKE_SECONDS = 10
# Wrong keys from one address in a minute before it is blocked for the rest of the minute.
MAX_FAILURES = 10
# Tool calls in a minute, from everyone.
MAX_CALLS = 60
# The assistant web apps, whose connectors may send their own Origin. Any other origin is a web page.
ALLOWED_ORIGINS = ("https://claude.ai", "https://chatgpt.com", "https://chat.openai.com")
# JSON-RPC error codes.
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603
HEADER_MISMATCH, UNSUPPORTED_VERSION = -32020, -32022
TOOL_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ADDRESS = re.compile(r"\b(?:https?|magnet|smb|nfs|ftp|rtmp|rtsp):\S+", re.IGNORECASE)
# The Host of a request to the address of the device, as a page of the device is opened at.
IP_HOST = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d{1,5})?$")
# The kind of a route that is a page of the device, beside private (True) and public (False).
DEVICE_PAGE = "page"


class ToolError(Exception):
    """A tool could not do what was asked. The message is shown to the assistant, which may try again otherwise."""


class Tool:
    """A tool for the assistant. handler takes the arguments, already checked against schema, and returns text or a
    JSON value, or raises ToolError."""

    def __init__(self, name, description, schema, handler, title=None, read_only=False, destructive=False,
                 idempotent=False, open_world=False):
        self.name, self.description, self.schema, self.handler = name, description, schema, handler
        self.title = title
        self.annotations = {"readOnlyHint": read_only, "destructiveHint": destructive, "idempotentHint": idempotent,
                            "openWorldHint": open_world}

    def definition(self):
        found = {"name": self.name, "description": self.description, "inputSchema": self.schema,
                 "annotations": dict(self.annotations)}
        if self.title:
            found["title"] = self.title
            found["annotations"]["title"] = self.title
        return found


def schema_error(value, schema, where="arguments"):
    """Why value does not match a JSON Schema, or None. Checks the parts the tools use: type, properties, required,
    additionalProperties, enum, minimum, maximum, minLength, maxLength, pattern, items, minItems and maxItems."""
    kind = schema.get("type")
    kinds = kind if isinstance(kind, list) else [kind] if kind else []
    checks = {"object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list),
              "string": lambda v: isinstance(v, str), "boolean": lambda v: isinstance(v, bool),
              "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
              "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool), "null": lambda v: v is None}
    if kinds and not any(checks.get(name, lambda v: True)(value) for name in kinds):
        return "%s must be of type %s" % (where, " or ".join(kinds))
    if "enum" in schema and value not in schema["enum"]:
        return "%s must be one of: %s" % (where, ", ".join(json.dumps(option) for option in schema["enum"]))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            return "%s must be at least %s" % (where, schema["minimum"])
        if "maximum" in schema and value > schema["maximum"]:
            return "%s must be at most %s" % (where, schema["maximum"])
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            return "%s must have at least %d characters" % (where, schema["minLength"])
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            return "%s must have at most %d characters" % (where, schema["maxLength"])
        if "pattern" in schema and not re.search(schema["pattern"], value):
            return "%s must match %s" % (where, schema["pattern"])
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            return "%s must have at least %d items" % (where, schema["minItems"])
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            return "%s must have at most %d items" % (where, schema["maxItems"])
        for index, item in enumerate(value):
            error = schema_error(item, schema.get("items") or {}, "%s[%d]" % (where, index))
            if error:
                return error
    if isinstance(value, dict):
        properties = schema.get("properties") or {}
        for name in schema.get("required") or []:
            if name not in value:
                return "%s.%s is required" % (where, name) if where != "arguments" else "%s is required" % name
        for name, item in value.items():
            label = name if where == "arguments" else "%s.%s" % (where, name)
            if name in properties:
                error = schema_error(item, properties[name], label)
                if error:
                    return error
            elif schema.get("additionalProperties") is False:
                return "unknown argument: %s" % label
    return None


def scrubbed(text):
    """Text without web, magnet and network addresses, which may carry passwords, for messages and the log."""
    return ADDRESS.sub("<address>", str(text))


def decoded_header(value):
    """A header value as the client meant it: the Base64 form =?base64?...?= is decoded."""
    if value and value.startswith("=?base64?") and value.endswith("?="):
        try:
            return base64.b64decode(value[len("=?base64?"):-2]).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return None
    return value


class Failure(Exception):
    """Stops handling a request with a JSON-RPC error, sent with the HTTP status 200."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


class Reply(Exception):
    """Stops handling a message with an HTTP status and a JSON-RPC error."""

    def __init__(self, status, code, message, data=None, message_id=None):
        super().__init__(message)
        self.status, self.code, self.message, self.data, self.message_id = status, code, message, data, message_id

    def body(self):
        error = {"code": self.code, "message": self.message}
        if self.data is not None:
            error["data"] = self.data
        found = {"jsonrpc": "2.0", "error": error}
        if self.message_id is not None:
            found["id"] = self.message_id
        return found


class Server:
    """Answers MCP requests with the tools that tools() gives, which is called for each request, so tools may come and
    go. respond() handles one HTTP request without sockets; start() and stop() run it on a port."""

    def __init__(self, secret, tools, name, version, title=None, instructions="", log=None, on_call=None, routes=None):
        self.secret = secret
        # Other pages, by the start of their path: (handler, private), private True, False or DEVICE_PAGE.
        # handler(method, rest of the path, headers, body, client, failed) returns the status, the headers and the
        # body; failed() counts a wrong key.
        self.routes = routes or {}
        # Told of each tool call: its name, how it went (ok, failed, invalid or refused) and the seconds it took.
        self.on_call = on_call or (lambda name, outcome, seconds: None)
        self.tools = tools
        self.info = {"name": name, "version": version}
        if title:
            self.info["title"] = title
        self.instructions = instructions
        self.log = log or (lambda message: None)
        self.lock = threading.Lock()
        self.failures = collections.defaultdict(collections.deque)
        self.calls = collections.deque()
        self.httpd = None
        self.thread = None
        self.secure_httpd = None
        self.secure_thread = None
        # The routes served with TLS too.
        self.secure_routes = ()
        self.connections = set()
        self.stopped = False

    # HTTP

    def respond(self, method, path, headers, body=b"", client="", secure=False):
        """Answer one HTTP request. headers is a mapping of its headers; secure tells it came with TLS. Returns the
        status, the headers and the body of the answer."""
        headers = {key.lower(): value for key, value in headers.items()}
        headers[":scheme"] = "https" if secure else "http"
        if self.stopped:
            return self.plain(503, "stopped")
        route = urlsplit(path).path.rstrip("/") or "/"
        if secure and not any(route == prefix or route.startswith(prefix + "/") for prefix in self.secure_routes):
            return self.plain(404, "not found")
        for prefix, (handler, private) in self.routes.items():
            if route == prefix or route.startswith(prefix + "/"):
                return self.routed(handler, private, method, route[len(prefix):].lstrip("/"), headers, body, client)
        if route != ENDPOINT and not route.startswith(ENDPOINT + "/"):
            return self.plain(404, "not found")
        if self.blocked(client):
            return self.plain(429, "too many wrong keys, try again in a minute")
        origin = headers.get("origin")
        if origin and origin.rstrip("/") not in ALLOWED_ORIGINS:
            self.log("refused a request from a web page")
            return self.json(403, Reply(403, INVALID_REQUEST, "Origin not allowed").body())
        key = unquote(route[len(ENDPOINT) + 1:]) if route != ENDPOINT else None
        if key is not None and not self.matches(key):
            self.failed(client)
            return self.plain(404, "not found")
        if key is None:
            authorization = headers.get("authorization", "")
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not self.matches(token.strip()):
                if authorization:
                    self.failed(client)
                return 401, {"Content-Type": "application/json", "WWW-Authenticate": 'Bearer realm="mcp"'}, \
                    json.dumps({"error": "unauthorized"}).encode()
        if method != "POST":
            return 405, {"Allow": "POST", "Content-Type": "application/json"}, json.dumps({"error": "use POST"}).encode()
        if "application/json" not in headers.get("content-type", "").lower():
            return self.json(415, Reply(415, INVALID_REQUEST, "Content-Type must be application/json").body())
        try:
            message = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return self.json(400, Reply(400, PARSE_ERROR, "Parse error").body())
        if isinstance(message, list):
            return self.batch(message, headers)
        try:
            answer = self.handle(message, headers)
        except Reply as reply:
            return self.json(reply.status, reply.body())
        if answer is None:
            return 202, {"Content-Length": "0"}, b""
        status = 404 if answer.get("error", {}).get("code") == METHOD_NOT_FOUND and self.is_modern(message) else 200
        return self.json(status, answer)

    def routed(self, handler, private, method, rest, headers, body, client):
        """A request to another page. A private one needs the key, as /<page>/<key> or a Bearer token; a page of the
        device needs it as /<page>/<key>/<rest>, and the handler gets the rest."""
        if self.blocked(client):
            return self.plain(429, "too many wrong keys, try again in a minute")
        if private == DEVICE_PAGE:
            host, origin = headers.get("host", ""), headers.get("origin")
            # Only at the address of the device, and from no web page but its own, so no other site reaches it, even
            # through DNS rebinding.
            if not IP_HOST.match(host) or (origin and origin.rstrip("/") != headers[":scheme"] + "://" + host):
                self.log("refused a request from a web page" if origin else "refused a request to another name")
                return self.plain(403, "Origin not allowed")
            key, _, rest = rest.partition("/")
            if not key or not self.matches(unquote(key)):
                if key:
                    self.failed(client)
                return self.plain(404, "not found")
        elif private:
            if headers.get("origin"):
                self.log("refused a request from a web page")
                return self.plain(403, "Origin not allowed")
            key = unquote(rest) if rest else None
            if key is not None and not self.matches(key):
                self.failed(client)
                return self.plain(404, "not found")
            if key is None:
                scheme, _, token = headers.get("authorization", "").partition(" ")
                if scheme.lower() != "bearer" or not self.matches(token.strip()):
                    if headers.get("authorization"):
                        self.failed(client)
                    return 401, {"Content-Type": "application/json", "WWW-Authenticate": 'Bearer realm="mcp"'}, \
                        json.dumps({"error": "unauthorized"}).encode()
            rest = ""
        try:
            return handler(method, unquote(rest), headers, body, client, lambda: self.failed(client))
        except Exception as error:
            self.log("a page failed: %s: %s" % (type(error).__name__, scrubbed(error)))
            return self.plain(500, "internal error")

    def batch(self, messages, headers):
        """Several messages in one POST, which only revision 2025-03-26 allows."""
        version = headers.get("mcp-protocol-version") or UNNAMED_VERSION
        if version not in BATCH_VERSIONS or not messages:
            return self.json(400, Reply(400, INVALID_REQUEST, "Batches are not supported in this protocol version").body())
        answers = []
        for message in messages:
            try:
                answer = self.handle(message, headers)
            except Reply as reply:
                answer = reply.body()
            if answer is not None:
                answers.append(answer)
        if not answers:
            return 202, {"Content-Length": "0"}, b""
        return self.json(200, answers)

    @staticmethod
    def json(status, value):
        return status, {"Content-Type": "application/json"}, json.dumps(value, ensure_ascii=False).encode("utf-8")

    @staticmethod
    def plain(status, text):
        return status, {"Content-Type": "application/json"}, json.dumps({"error": text}).encode()

    def matches(self, key):
        """Whether key is the secret, compared in constant time."""
        return bool(self.secret) and hmac.compare_digest(key.encode("utf-8"), self.secret.encode("utf-8"))

    def failed(self, client):
        with self.lock:
            self.failures[client].append(time.time())
        self.log("refused a wrong key from %s" % client)

    def blocked(self, client):
        with self.lock:
            failures = self.failures.get(client)
            if not failures:
                return False
            while failures and failures[0] < time.time() - 60:
                failures.popleft()
            if not failures:
                del self.failures[client]
            return len(failures) >= MAX_FAILURES

    # JSON-RPC

    @staticmethod
    def is_modern(message):
        meta = (message.get("params") or {}).get("_meta") if isinstance(message.get("params"), dict) else None
        return isinstance(meta, dict) and META_VERSION in meta

    def handle(self, message, headers):
        """Answer one JSON-RPC message: the response, or None for a notification or a response from the client.
        Raises Reply for errors that change the HTTP status."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise Reply(400, INVALID_REQUEST, "Invalid Request", message_id=message.get("id") if isinstance(message, dict) else None)
        if "method" not in message:
            # A response of the client, as to a request of an older revision. Nothing waits for it.
            if "result" in message or "error" in message:
                return None
            raise Reply(400, INVALID_REQUEST, "Invalid Request", message_id=message.get("id"))
        method, message_id, params = message["method"], message.get("id"), message.get("params")
        if not isinstance(method, str) or (params is not None and not isinstance(params, dict)):
            raise Reply(400, INVALID_REQUEST, "Invalid Request", message_id=message_id)
        params = params or {}
        if "id" not in message:
            # A notification, as notifications/initialized. None needs an answer.
            return None
        if message_id is None or isinstance(message_id, bool) or not isinstance(message_id, (str, int)):
            raise Reply(400, INVALID_REQUEST, "The id must be a string or an integer", message_id=None)
        if method == "initialize":
            return self.result(message_id, self.initialize(params), modern=False)
        modern = self.is_modern(message)
        if modern:
            self.check_modern(method, params, headers, message_id)
        else:
            version = headers.get("mcp-protocol-version") or UNNAMED_VERSION
            if version in MODERN_VERSIONS:
                raise Reply(400, INVALID_PARAMS, "params._meta must carry %s and %s" % (META_VERSION, META_CAPABILITIES),
                            message_id=message_id)
            if version not in LEGACY_VERSIONS:
                raise Reply(400, UNSUPPORTED_VERSION, "Unsupported protocol version",
                            {"supported": list(SUPPORTED_VERSIONS), "requested": version}, message_id)
        try:
            if method == "ping":
                found = {}
            elif method == "server/discover":
                found = self.discover()
            elif method == "tools/list":
                found = {"tools": [tool.definition() for tool in self.tool_list()]}
            elif method == "tools/call":
                found = self.call(params)
            else:
                return self.error(message_id, METHOD_NOT_FOUND, "Method not found: %s" % method)
        except Failure as failure:
            return self.error(message_id, failure.code, failure.message)
        except Exception as error:
            self.log("%s failed: %s" % (method, scrubbed(error)))
            return self.error(message_id, INTERNAL_ERROR, "Internal error")
        return self.result(message_id, found, modern)

    def check_modern(self, method, params, headers, message_id):
        """The rules of revision 2026-07-28: the headers match the body, the version is known, and _meta has the
        capabilities of the client."""
        meta = params["_meta"]
        version = meta.get(META_VERSION)
        if headers.get("mcp-protocol-version") != version:
            raise Reply(400, HEADER_MISMATCH, "Header mismatch: MCP-Protocol-Version does not match the body", message_id=message_id)
        if version not in MODERN_VERSIONS:
            raise Reply(400, UNSUPPORTED_VERSION, "Unsupported protocol version",
                        {"supported": list(SUPPORTED_VERSIONS), "requested": version}, message_id)
        if headers.get("mcp-method") != method:
            raise Reply(400, HEADER_MISMATCH, "Header mismatch: Mcp-Method does not match the body", message_id=message_id)
        if method in ("tools/call", "resources/read", "prompts/get"):
            name = params.get("uri") if method == "resources/read" else params.get("name")
            if decoded_header(headers.get("mcp-name")) != name:
                raise Reply(400, HEADER_MISMATCH, "Header mismatch: Mcp-Name does not match the body", message_id=message_id)
        if not isinstance(meta.get(META_CAPABILITIES), dict):
            raise Reply(400, INVALID_PARAMS, "params._meta must carry %s" % META_CAPABILITIES, message_id=message_id)

    def result(self, message_id, found, modern):
        if modern:
            found = dict(found, resultType="complete")
            found["_meta"] = dict(found.get("_meta") or {}, **{META_SERVER: self.info})
        return {"jsonrpc": "2.0", "id": message_id, "result": found}

    @staticmethod
    def error(message_id, code, message, data=None):
        error = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": message_id, "error": error}

    def initialize(self, params):
        """The handshake of the revisions before 2026-07-28: the version of the client when it is one of them, else the
        newest of them, which the client may refuse."""
        requested = params.get("protocolVersion")
        version = requested if requested in LEGACY_VERSIONS else LEGACY_VERSIONS[0]
        found = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": self.info}
        if self.instructions:
            found["instructions"] = self.instructions
        return found

    def discover(self):
        found = {"supportedVersions": list(SUPPORTED_VERSIONS), "capabilities": {"tools": {"listChanged": False}}}
        if self.instructions:
            found["instructions"] = self.instructions
        return found

    def tool_list(self):
        """The tools, each name once: the first one with a name wins."""
        found, names = [], set()
        for tool in self.tools():
            if tool.name not in names and TOOL_NAME.match(tool.name):
                names.add(tool.name)
                found.append(tool)
        return found

    def call(self, params):
        name, arguments = params.get("name"), params.get("arguments")
        if not isinstance(name, str):
            raise Failure(INVALID_PARAMS, "params.name must be the name of a tool")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise Failure(INVALID_PARAMS, "params.arguments must be an object")
        tool = next((tool for tool in self.tool_list() if tool.name == name), None)
        if tool is None:
            raise Failure(INVALID_PARAMS, "Unknown tool: %s" % name)
        started = time.time()
        if not self.allow_call():
            self.log("tool %s: refused, too many calls" % name)
            self.told(name, "refused", started)
            return self.tool_result("Too many tool calls in the last minute. Wait a little and try again.", True)
        problem = schema_error(arguments, tool.schema)
        if problem:
            self.log("tool %s: invalid arguments" % name)
            self.told(name, "invalid", started)
            return self.tool_result("Invalid arguments: %s." % problem, True)
        try:
            value = tool.handler(arguments)
        except ToolError as error:
            self.log("tool %s: refused: %s (%.1f s)" % (name, scrubbed(error), time.time() - started))
            self.told(name, "failed", started)
            return self.tool_result(scrubbed(error), True)
        except Exception as error:
            self.log("tool %s: failed: %s: %s (%.1f s)" % (name, type(error).__name__, scrubbed(error), time.time() - started))
            self.told(name, "failed", started)
            return self.tool_result("The tool failed: %s" % scrubbed(error), True)
        self.log("tool %s: ok (%.1f s)" % (name, time.time() - started))
        self.told(name, "ok", started)
        return self.tool_result(value, False)

    def told(self, name, outcome, started):
        try:
            self.on_call(name, outcome, time.time() - started)
        except Exception as error:
            self.log("a call could not be recorded: %s" % scrubbed(error))

    @staticmethod
    def tool_result(value, is_error):
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1)
        found = {"content": [{"type": "text", "text": text}], "isError": is_error}
        if isinstance(value, dict) and not is_error:
            found["structuredContent"] = value
        return found

    def allow_call(self):
        with self.lock:
            now = time.time()
            while self.calls and self.calls[0] < now - 60:
                self.calls.popleft()
            if len(self.calls) >= MAX_CALLS:
                return False
            self.calls.append(now)
            return True

    # Sockets

    def start(self, host, port):
        """Listen on host and port, on a thread. Raises OSError when the port cannot be used."""
        self.stopped = False
        httpd = HTTPServer((host, port), Handler)
        httpd.mcp = self
        self.httpd = httpd
        self.thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True)
        self.thread.start()

    def start_secure(self, host, ports, context, routes):
        """Listen with TLS too, on the first of ports that is free, on a thread, for routes only, the starts of their
        paths. context() gives the TLS context of each connection, so a new certificate serves from the next one.
        Returns the port, else None when none is free."""
        for port in ports:
            try:
                httpd = SecureHTTPServer((host, port), Handler)
            except OSError as error:
                if error.errno == errno.EADDRINUSE:
                    continue
                raise
            httpd.mcp, httpd.context = self, context
            self.secure_routes = tuple(routes)
            self.secure_httpd = httpd
            self.secure_thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.5},
                                                  daemon=True)
            self.secure_thread.start()
            return port
        return None

    @property
    def port(self):
        return self.httpd.server_address[1] if self.httpd else None

    @property
    def secure_port(self):
        return self.secure_httpd.server_address[1] if self.secure_httpd else None

    def stop(self):
        """Stop listening, and close the connections that stay open between requests."""
        self.stopped = True
        servers = [(self.httpd, self.thread), (self.secure_httpd, self.secure_thread)]
        self.httpd = self.secure_httpd = None
        if not any(httpd for httpd, _ in servers):
            return
        for httpd, _ in servers:
            if httpd:
                httpd.shutdown()
                httpd.server_close()
        with self.lock:
            connections = list(self.connections)
        for connection in connections:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        for httpd, thread in servers:
            if httpd and thread:
                thread.join(5)


class HTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        """A client that drops its connection, or one closed by stop(), is no error. Others are logged in one line,
        without the request, whose path may hold the secret key."""
        error = sys.exc_info()[1]
        if not isinstance(error, (ConnectionError, socket.timeout, TimeoutError, ssl.SSLError)) and \
                not self.mcp.stopped:
            self.mcp.log("connection failed: %s: %s" % (type(error).__name__, scrubbed(error)))


class SecureHTTPServer(HTTPServer):
    """The server with TLS. The handshake runs on the thread of the connection, not on the one that accepts them, so a
    slow or silent client holds up no other."""
    secure = True

    def finish_request(self, request, client_address):
        request.settimeout(HANDSHAKE_SECONDS)
        try:
            connection = self.context().wrap_socket(request, server_side=True)
        except (OSError, ValueError, AttributeError):
            # As from a phone that does not trust the certificate yet, which says so and closes the connection.
            return
        try:
            self.RequestHandlerClass(connection, client_address, self)
        finally:
            try:
                connection.close()
            except OSError:
                pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "EasyAI"
    sys_version = ""
    timeout = IDLE_SECONDS

    def setup(self):
        super().setup()
        with self.server.mcp.lock:
            self.server.mcp.connections.add(self.connection)

    def finish(self):
        with self.server.mcp.lock:
            self.server.mcp.connections.discard(self.connection)
        try:
            super().finish()
        except OSError:
            pass

    def answer(self, method):
        body = b""
        length = self.headers.get("Content-Length")
        if method == "POST":
            if self.headers.get("Transfer-Encoding", "").lower() == "chunked" or length is None:
                self.send(411, {"Content-Type": "application/json"}, b'{"error": "Content-Length required"}')
                return
            try:
                length = int(length)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                self.send(413, {"Content-Type": "application/json"}, b'{"error": "body too large"}')
                self.close_connection = True
                return
            body = self.rfile.read(length)
        status, headers, content = self.server.mcp.respond(method, self.path, self.headers, body,
                                                           self.client_address[0], getattr(self.server, "secure", False))
        self.send(status, headers, content)

    def send(self, status, headers, content):
        self.send_response(status)
        for key, value in headers.items():
            if key.lower() != "content-length":
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if content and self.command != "HEAD":
            self.wfile.write(content)

    def do_POST(self):
        self.answer("POST")

    def do_GET(self):
        self.answer("GET")

    def do_DELETE(self):
        self.answer("DELETE")

    def do_PUT(self):
        self.answer("PUT")

    def do_PATCH(self):
        self.answer("PATCH")

    def do_OPTIONS(self):
        self.answer("OPTIONS")

    def do_HEAD(self):
        self.answer("HEAD")

    def log_message(self, format, *arguments):
        """Nothing is logged here: the path of a request may hold the secret key."""

    def log_error(self, format, *arguments):
        """See log_message."""
