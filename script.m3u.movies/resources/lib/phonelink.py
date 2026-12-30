"""A page on the home network where a phone sends Easy Movie the install link of an addon configured on its site, and
the QR code that opens it, drawn as a PNG without Pillow, which Kodi on LibreELEC has not. Free of Kodi imports.

The page is served only while its QR code is on the TV, on a free port, at an address with a random part that only
the QR code gives. A link sent there is read as Add addon reads one, and the phone says whether it was added, or why
not. The link is never logged: a configured addon keeps its options, and sometimes an account, in its address.
"""

import html
import http.server
import os
import secrets
import socket
import struct
import threading
import urllib.parse
import zlib

from resources.lib import stremio
from resources.lib.qrcodegen import QrCode


# Pixels of a module of the QR code, and modules of white around it.
SCALE, BORDER = 12, 4
# Longest form accepted from the phone, in bytes. A configured link is a few hundred characters, rarely a few thousand.
MAX_BODY = 32 * 1024
# Characters of the random part of the address.
TOKEN_BYTES = 9


def qr_png(text, path):
    """Write the QR code of text to path, black on white."""
    code = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    size = (code.get_size() + 2 * BORDER) * SCALE
    rows = []
    for y in range(code.get_size() + 2 * BORDER):
        line = bytearray()
        for x in range(code.get_size() + 2 * BORDER):
            dark = BORDER <= x < code.get_size() + BORDER and BORDER <= y < code.get_size() + BORDER and \
                code.get_module(x - BORDER, y - BORDER)
            line += (b"\x00" if dark else b"\xff") * SCALE
        rows += [b"\x00" + bytes(line)] * SCALE

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b"")
    temporary = path + ".tmp"
    with open(temporary, "wb") as output:
        output.write(png)
    os.replace(temporary, path)


def usable_ip(ip):
    parts = ip.split(".") if ip else []
    return len(parts) == 4 and all(part.isdigit() and int(part) < 256 for part in parts) and parts[0] not in ("0", "127")


def network_ip(kodi_ip=""):
    """The address of the device on the network, as Kodi says it, else as the system routes to the internet."""
    if usable_ip(kodi_ip):
        return kodi_ip
    try:
        # Connecting a UDP socket sends nothing: it only chooses the address it would leave from.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            ip = probe.getsockname()[0]
    except OSError:
        return ""
    return ip if usable_ip(ip) else ""


STYLE = """
:root { color-scheme: dark; }
body { margin: 0; background: #0E0F11; color: #F4F4F5; font: 17px/1.45 -apple-system, system-ui, "Segoe UI", Roboto, sans-serif; }
main { max-width: 32rem; margin: 0 auto; padding: 1.5rem 1.25rem 3rem; }
h1 { font-size: 1.45rem; margin: .2rem 0 1.2rem; }
.mark { color: #3B8BFF; font-weight: 600; letter-spacing: .02em; }
.step { background: #17181B; border-radius: 14px; padding: 1rem 1.1rem; margin: 0 0 1rem; }
.step b.n { display: inline-block; width: 1.6rem; height: 1.6rem; border-radius: 50%; background: #222328; color: #9C9EA6;
  text-align: center; line-height: 1.6rem; font-size: .9rem; margin-right: .5rem; }
.button, button { display: block; width: 100%; box-sizing: border-box; margin-top: .8rem; padding: .85rem 1rem; border: 0;
  border-radius: 12px; background: #3B8BFF; color: #fff; font: inherit; font-weight: 600; text-align: center;
  text-decoration: none; }
input { display: block; width: 100%; box-sizing: border-box; margin-top: .8rem; padding: .8rem; border-radius: 12px;
  border: 1px solid #2C2D33; background: #0E0F11; color: #F4F4F5; font: 15px ui-monospace, Menlo, monospace; }
.state { color: #9C9EA6; text-align: center; margin-top: 1.2rem; }
.done { color: #3DD68C; }
.failed { color: #E5484D; text-align: left; }
.private { color: #9C9EA6; font-size: .9rem; }
"""


def page(words, language, configure, state, message=""):
    """The page of the phone. words are its texts in the language of Kodi, by name: title, open_step, open,
    paste_step, placeholder, send, private, and gone for a closed page. state is "form", "failed", which shows message
    above the form, "added", which shows message alone, or "gone". Without configure, the step that opens the
    configuration page is left out."""
    escaped = {key: html.escape(value) for key, value in words.items()}
    parts = ['<p class="mark">Easy Movie</p>', "<h1>%s</h1>" % escaped["title"]]
    if state == "added":
        parts.append('<p class="state done">%s</p>' % html.escape(message))
    elif state == "gone":
        parts.append('<p class="state">%s</p>' % escaped["gone"])
    else:
        if state == "failed":
            parts.append('<div class="step failed">%s</div>' % html.escape(message))
        number = 1
        if configure:
            parts.append('<div class="step"><b class="n">1</b>%s<a class="button" href="%s" target="_blank" '
                         'rel="noopener noreferrer">%s</a></div>' % (escaped["open_step"], html.escape(configure),
                                                                     escaped["open"]))
            number = 2
        parts.append('<form class="step" method="post"><b class="n">%d</b>%s'
                     '<input name="link" inputmode="url" autocomplete="off" autocapitalize="off" autocorrect="off" '
                     'spellcheck="false" required placeholder="%s"><button type="submit">%s</button></form>'
                     % (number, escaped["paste_step"], escaped["placeholder"], escaped["send"]))
        parts.append('<p class="private">%s</p>' % escaped["private"])
    return ("<!DOCTYPE html><html lang=\"%s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>%s</title>"
            "<style>%s</style></head><body><main>%s</main></body></html>") % (
        html.escape(language), escaped["title"], STYLE, "".join(parts))


def read_link(link):
    """The manifest address of a link sent from the phone, or None when it is not one."""
    link = (link or "").strip()
    if not link or len(link) > 4096 or any(character.isspace() for character in link):
        return None
    return stremio.manifest_url(link)


class LinkPage:
    """The page of one addon, while its QR code is on the TV.

    words are the texts of the page (see page), with not_addon, busy, and failed, which has {0} for the reason.
    added is the text of an addon added, with {0} for its name. check(url) reads the manifest of a link and returns
    (manifest, None), or (None, reason) when it cannot be added, and accept(url, manifest) adds the addon.

    state is "waiting", "opened" once the phone opened the page, "checking" while a link is read, "failed" with
    reason after a link that could not be added, and "added", with manifest, once an addon was added. changed is set
    at each change of state."""

    def __init__(self, words, language, configure, check, accept, added):
        self.words, self.language, self.configure = words, language, configure
        self.check, self.accept, self.added = check, accept, added
        self.token = secrets.token_urlsafe(TOKEN_BYTES)
        self.lock = threading.Lock()
        self.changed = threading.Event()
        self.state, self.reason, self.manifest = "waiting", "", None
        # Set once the QR code left the screen: a link still being read is then not added.
        self.closed = False
        self.server = None

    def set(self, state, reason=""):
        with self.lock:
            self.state, self.reason = state, reason
        self.changed.set()

    def start(self, host="0.0.0.0", port=0):
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            server_version = "EasyMovie"
            sys_version = ""

            def log_message(self, format, *arguments):
                # Addresses hold the random part of the page, and forms hold links: neither is logged.
                pass

            def send_page(self, status, body):
                content = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; "
                                 "frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(content)

            def mine(self):
                return urllib.parse.urlsplit(self.path).path.rstrip("/") == "/" + owner.token

            def do_GET(self):
                if not self.mine():
                    self.send_page(404, page(owner.words, owner.language, "", "gone"))
                    return
                self.send_page(200, owner.render())
                with owner.lock:
                    opened = owner.state == "waiting"
                if opened:
                    owner.set("opened")

            def do_POST(self):
                if not self.mine():
                    self.send_page(404, page(owner.words, owner.language, "", "gone"))
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if not 0 < length <= MAX_BODY:
                    self.send_page(413, owner.render("failed", owner.words["not_addon"]))
                    return
                form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
                self.send_page(200, owner.receive((form.get("link") or [""])[0]))

        self.server = http.server.ThreadingHTTPServer((host, port), Handler)
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()

    @property
    def port(self):
        return self.server.server_address[1] if self.server else 0

    def address(self, ip):
        return "http://%s:%d/%s" % (ip, self.port, self.token)

    def render(self, state=None, message=""):
        if state is None:
            with self.lock:
                manifest = self.manifest
            state = "added" if manifest else "form"
            message = self.added.format(manifest["name"]) if manifest else ""
        return page(self.words, self.language, self.configure, state, message)

    def receive(self, link):
        """Read a link sent from the phone, add its addon when it can be, and return the page that says so."""
        url = read_link(link)
        with self.lock:
            before = self.state
            if before not in ("added", "checking") and url:
                self.state, self.reason = "checking", ""
        if before == "added":
            return self.render()
        if before == "checking":
            return self.render("failed", self.words["busy"])
        if not url:
            self.set("failed", self.words["not_addon"])
            return self.render("failed", self.words["not_addon"])
        self.changed.set()
        manifest, reason = self.check(url)
        if manifest is None:
            self.set("failed", reason)
            return self.render("failed", reason)
        with self.lock:
            closed = self.closed
        if closed:
            return page(self.words, self.language, "", "gone")
        try:
            self.accept(url, manifest)
        except Exception as error:
            reason = self.words["failed"].format(str(error) or error.__class__.__name__)
            self.set("failed", reason)
            return self.render("failed", reason)
        with self.lock:
            self.manifest = manifest
        self.set("added")
        return self.render()

    def stop(self):
        with self.lock:
            self.closed = True
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


def check_link(url, words, load=None):
    """Read the manifest of a link as Add addon does: (manifest, None), or (None, the reason it cannot be added). load
    reads a manifest, stremio.load_manifest when it is not given."""
    try:
        manifest = (load or stremio.load_manifest)(url)
    except stremio.AddonError:
        return None, words["not_addon"]
    except Exception as error:
        return None, words["failed"].format(str(error) or error.__class__.__name__)
    if stremio.needs_configuration(manifest):
        return None, words["not_configured"]
    return manifest, None
