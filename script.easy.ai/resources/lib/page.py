"""The pages of a sign-in and of setting up Siri, served by Easy AI on the home network for the phone that scans the
QR code on the TV, and that QR code, as a PNG, drawn without Pillow, which Kodi on LibreELEC has not. Free of Kodi
imports."""

import html
import json
import os
import struct
import zlib

from resources.lib.qrcodegen import QrCode


# Pixels of a module of the QR code, and modules of white around it.
SCALE, BORDER = 12, 4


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
  border: 1px solid #2C2D33; background: #0E0F11; color: #F4F4F5; font: inherit; }
.code { font: 600 2rem/1.2 ui-monospace, Menlo, monospace; letter-spacing: .12em; text-align: center; margin: .6rem 0 0;
  user-select: all; }
.state { color: #9C9EA6; text-align: center; margin-top: 1.2rem; }
.done { color: #46C26B; }
.failed { color: #E5484D; }
small { color: #9C9EA6; }
small a { color: #3B8BFF; }
.copy { display: flex; gap: .5rem; margin-top: .6rem; }
.copy input { margin: 0; flex: 1; font: 15px ui-monospace, Menlo, monospace; }
.copy button { width: auto; margin: 0; padding: .7rem 1rem; }
ol { padding-left: 1.3rem; margin: .4rem 0 0; }
li { margin: .5rem 0; }
.private { color: #9C9EA6; font-size: .9rem; }
"""


def signin(strings, language, name, account, url, code, needs_code, state, nonce):
    """The page of a sign-in. strings are its words in the language of Kodi, by name: title, open, code_here,
    paste, send, type_code, waiting, sent, done, failed, expired and close. url is the page of the maker, code the
    code to type there (Codex), and needs_code whether the code of the maker's page is pasted back (Claude Code)."""
    words = {key: html.escape(value.format(name=name, account=account)) for key, value in strings.items()}
    parts = ['<p class="mark">Easy AI</p>', "<h1>%s</h1>" % words["title"]]
    if state in ("waiting", "starting"):
        link = '<a class="button" href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (html.escape(url), words["open"]) \
            if url else "<p><small>%s</small></p>" % words["waiting"]
        parts.append('<div class="step"><b class="n">1</b>%s%s</div>' % (words["sign_in"], link))
        if code:
            parts.append('<div class="step"><b class="n">2</b>%s<p class="code">%s</p></div>' % (words["code_there"],
                                                                                              html.escape(code)))
        elif needs_code:
            parts.append('<form class="step" method="post"><b class="n">2</b>%s'
                         '<input name="code" autocomplete="one-time-code" autocapitalize="off" autocorrect="off" '
                         'spellcheck="false" required placeholder="%s"><button type="submit">%s</button></form>'
                         % (words["paste"], words["code_here"], words["send"]))
    message = {"waiting": "waiting", "starting": "waiting", "sent": "sent", "done": "done", "failed": "failed",
               "expired": "expired"}.get(state, "expired")
    css = {"done": "state done", "failed": "state failed"}.get(message, "state")
    parts.append('<p id="state" class="%s">%s</p>' % (css, words[message]))
    script = ""
    if state in ("waiting", "starting", "sent"):
        script = ("<script nonce=\"%s\">setInterval(function(){fetch(location.pathname.replace(/\\/$/,'')+'/state',"
                  "{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){if(s.state!==%s)"
                  "location.reload()}).catch(function(){})},3000)</script>") % (nonce, json.dumps(state))
    return ("<!DOCTYPE html><html lang=\"%s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<meta name=\"referrer\" content=\"same-origin\"><title>%s</title><style>%s</style></head>"
            "<body><main>%s</main>%s</body></html>") % (html.escape(language), words["title"], STYLE, "".join(parts),
                                                       script)


def siri(strings, language, address, shortcuts, nonce):
    """The page that sets up Siri: the address of /ask with the key, with a Copy button, and the button that adds the
    shortcut TV, which asks for that address as it is added. shortcuts are (name, link) of the shortcut in each
    language, the one of the phone first, for the button; all of them are offered too, for Siri in another language.
    The page is plain HTTP, where Safari has no navigator.clipboard, so the button selects the field and copies with
    execCommand, and the field can be selected by hand too."""
    words = {key: html.escape(value) for key, value in strings.items()}
    field = ('<div class="copy"><input id="address" readonly value="%s" autocapitalize="off" autocorrect="off" '
             'spellcheck="false"><button type="button" data-copy="address">%s</button></div>') % (
        html.escape(address), words["copy"])
    others = " · ".join('<a href="%s">%s</a>' % (html.escape(link), html.escape(name)) for name, link in shortcuts)
    body = ('<p class="mark">Easy AI</p><h1>%s</h1><p>%s</p>'
            '<div class="step"><b class="n">1</b>%s%s</div>'
            '<div class="step"><b class="n">2</b>%s<a class="button" href="%s">%s</a>'
            '<p><small>%s %s</small></p></div>'
            '<div class="step"><b class="n">3</b>%s</div><p class="private">%s</p>') % (
        words["title"], words["intro"], words["address"], field, words["add"], html.escape(shortcuts[0][1]),
        words["button"], words["other"], others, words["say"], words["private"])
    script = ("<script nonce=\"%s\">document.querySelectorAll('[data-copy]').forEach(function(b){b.addEventListener("
              "'click',function(){var f=document.getElementById(b.dataset.copy);f.focus();f.select();"
              "f.setSelectionRange(0,f.value.length);var ok=false;try{ok=document.execCommand('copy')}catch(e){}"
              "var t=b.textContent;b.textContent=ok?%s:t;setTimeout(function(){b.textContent=t},2000)})})</script>"
              ) % (nonce, json.dumps(strings["copied"]))
    return ("<!DOCTYPE html><html lang=\"%s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<meta name=\"referrer\" content=\"same-origin\"><title>%s</title><style>%s</style></head>"
            "<body><main>%s</main>%s</body></html>") % (html.escape(language), words["title"], STYLE, body, script)


def gone(strings, language):
    """The page of an address that no longer works."""
    words = {key: html.escape(value) for key, value in strings.items()}
    return ("<!DOCTYPE html><html lang=\"%s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>Easy AI</title>"
            "<style>%s</style></head><body><main><p class=\"mark\">Easy AI</p><h1>%s</h1><p class=\"state\">%s</p>"
            "</main></body></html>") % (html.escape(language), STYLE, words["gone"], words["gone_detail"])
