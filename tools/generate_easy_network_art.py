"""Easy Network artwork: add-on icon, header mark, fanart, the icons of the kinds of devices, the dot of a device online,
the icon of the network for the home screen of the Monteiro skin, and two screenshots with sample devices.

Uses the colors and shapes of the other Easy add-ons. The screenshots draw the windows of
tools/generate_easy_network_skin.py at their places, with the Noto Sans of the Monteiro skin; the devices in them are
made up. network.png is copied into the media of the Monteiro skin by tools/generate_monteiro_skin.py. Requires Pillow
and the Inter font (SIL Open Font License, https://rsms.me/inter/). Run with the folder that holds Inter-Bold.ttf and
Inter-Medium.ttf:

    python3 tools/generate_easy_network_art.py path/to/inter/extras/ttf
"""

import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ADDON = os.path.join(ROOT, "script.easy.network")
RESOURCES = os.path.join(ADDON, "resources")
MEDIA = os.path.join(RESOURCES, "skins", "default", "media")
SHOTS = os.path.join(RESOURCES, "screenshots")
NOTO = os.path.join(ROOT, "skin.monteiro", "fonts")
BG = (14, 15, 17)
BLUE = (59, 139, 255)
BLUE_DARK = (43, 108, 214)
WHITE = (255, 255, 255)
GREY = (156, 158, 166)
SCALE = 4  # draw large, then reduce for smooth edges
GLYPH_SCALE = 8


# Icons: white shapes on transparent, colored by the window. Drawn on a grid of 128.

def network(d, p):
    """A device above three others, joined by lines: a network."""
    d.rounded_rectangle((p(44), p(8), p(84), p(40)), radius=p(8), fill=255)
    d.rectangle((p(60), p(40), p(68), p(64)), fill=255)
    d.rounded_rectangle((p(18), p(60), p(110), p(68)), radius=p(4), fill=255)
    for x in (22, 64, 106):
        d.rectangle((p(x - 4), p(64), p(x + 4), p(86)), fill=255)
        d.rounded_rectangle((p(x - 20), p(84), p(x + 20), p(116)), radius=p(8), fill=255)


def router(d, p):
    """A box with two antennas and its lights."""
    d.rounded_rectangle((p(8), p(64), p(120), p(108)), radius=p(12), fill=255)
    for x in (30, 98):
        d.rounded_rectangle((p(x - 5), p(14), p(x + 5), p(70)), radius=p(5), fill=255)
    for x in (30, 50, 70):
        d.ellipse((p(x - 6), p(80), p(x + 6), p(92)), fill=0)
    d.rounded_rectangle((p(84), p(82), p(106), p(90)), radius=p(4), fill=0)


def this_device(d, p):
    """A media box with a play mark: this Kodi."""
    d.rounded_rectangle((p(6), p(34), p(122), p(98)), radius=p(14), fill=255)
    d.polygon([(p(52), p(48)), (p(52), p(84)), (p(82), p(66))], fill=0)
    d.rounded_rectangle((p(44), p(104), p(84), p(112)), radius=p(4), fill=255)


def phone(d, p):
    d.rounded_rectangle((p(34), p(4), p(94), p(124)), radius=p(12), fill=255)
    d.rounded_rectangle((p(42), p(16), p(86), p(102)), radius=p(4), fill=0)
    d.ellipse((p(58), p(106), p(70), p(118)), fill=0)


def tablet(d, p):
    d.rounded_rectangle((p(16), p(6), p(112), p(122)), radius=p(12), fill=255)
    d.rounded_rectangle((p(26), p(18), p(102), p(102)), radius=p(4), fill=0)
    d.ellipse((p(58), p(106), p(70), p(118)), fill=0)


def computer(d, p):
    d.rounded_rectangle((p(18), p(18), p(110), p(84)), radius=p(8), fill=255)
    d.rectangle((p(28), p(28), p(100), p(74)), fill=0)
    d.rounded_rectangle((p(4), p(90), p(124), p(104)), radius=p(6), fill=255)


def tv(d, p):
    d.rounded_rectangle((p(6), p(22), p(122), p(94)), radius=p(10), fill=255)
    d.rectangle((p(16), p(32), p(112), p(84)), fill=0)
    d.rounded_rectangle((p(40), p(104), p(88), p(114)), radius=p(4), fill=255)
    d.rectangle((p(58), p(94), p(70), p(106)), fill=255)


def speaker(d, p):
    d.rounded_rectangle((p(26), p(6), p(102), p(122)), radius=p(14), fill=255)
    d.ellipse((p(40), p(54), p(88), p(102)), fill=0)
    d.ellipse((p(54), p(68), p(74), p(88)), fill=255)
    d.ellipse((p(56), p(20), p(72), p(36)), fill=0)


def printer(d, p):
    d.rectangle((p(32), p(10), p(96), p(40)), fill=255)
    d.rounded_rectangle((p(6), p(36), p(122), p(96)), radius=p(12), fill=255)
    d.rectangle((p(32), p(72), p(96), p(120)), fill=255)
    d.rectangle((p(40), p(80), p(88), p(112)), fill=0)
    d.ellipse((p(98), p(48), p(110), p(60)), fill=0)


def camera(d, p):
    """A security camera on its arm."""
    d.polygon([(p(8), p(30)), (p(98), p(18)), (p(106), p(58)), (p(16), p(70))], fill=255)
    d.ellipse((p(84), p(28), p(98), p(42)), fill=0)
    d.polygon([(p(104), p(34)), (p(122), p(26)), (p(126), p(48)), (p(108), p(52))], fill=255)
    d.rectangle((p(46), p(64), p(58), p(100)), fill=255)
    d.rounded_rectangle((p(22), p(96), p(82), p(110)), radius=p(6), fill=255)


def console(d, p):
    d.rounded_rectangle((p(6), p(36), p(122), p(96)), radius=p(30), fill=255)
    d.rectangle((p(26), p(60), p(50), p(70)), fill=0)
    d.rectangle((p(33), p(53), p(43), p(77)), fill=0)
    d.ellipse((p(82), p(50), p(94), p(62)), fill=0)
    d.ellipse((p(94), p(64), p(106), p(76)), fill=0)


def nas(d, p):
    """Two drives in a box, each with its light."""
    d.rounded_rectangle((p(22), p(8), p(106), p(120)), radius=p(12), fill=255)
    for top in (22, 66):
        d.rounded_rectangle((p(34), p(top), p(94), p(top + 36)), radius=p(5), fill=0)
        d.ellipse((p(78), p(top + 12), p(88), p(top + 22)), fill=255)


def iot(d, p):
    """A light bulb."""
    d.ellipse((p(26), p(6), p(102), p(82)), fill=255)
    d.rectangle((p(44), p(70), p(84), p(96)), fill=255)
    for top in (100, 112):
        d.rounded_rectangle((p(44), p(top), p(84), p(top + 8)), radius=p(4), fill=255)
    d.line([(p(54), p(56)), (p(64), p(70)), (p(74), p(56))], fill=0, width=round(p(5)), joint="curve")


def unknown(d, p):
    """A question mark in a rounded square."""
    d.rounded_rectangle((p(14), p(14), p(114), p(114)), radius=p(22), fill=255)
    d.arc((p(44), p(30), p(84), p(70)), start=180, end=90, fill=0, width=round(p(11)))
    d.rectangle((p(58), p(66), p(69), p(80)), fill=0)
    d.ellipse((p(57), p(86), p(71), p(100)), fill=0)


def dot(d, p):
    d.ellipse((p(8), p(8), p(120), p(120)), fill=255)


KINDS = {"router": router, "this": this_device, "phone": phone, "tablet": tablet, "computer": computer, "tv": tv,
         "speaker": speaker, "printer": printer, "camera": camera, "console": console, "nas": nas, "iot": iot,
         "unknown": unknown}


def glyph_mask(paint, size):
    image = Image.new("L", (size * GLYPH_SCALE, size * GLYPH_SCALE), 0)
    unit = size * GLYPH_SCALE / 128
    paint(ImageDraw.Draw(image), lambda value: value * unit)
    return image


def save_glyph(name, paint, size=128):
    out = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    out.putalpha(glyph_mask(paint, size).resize((size, size), Image.LANCZOS))
    out.save(os.path.join(MEDIA, name), optimize=True)


def mark(image, x, y, size):
    """A blue card with a white network, over a second card. (x, y) is the top left of a size x size box."""
    u = size / 512
    p = lambda value: value * u
    box = lambda a, b, c, d: (round(x + p(a)), round(y + p(b)), round(x + p(c)), round(y + p(d)))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(box(112, 72, 448, 328), radius=p(40), fill=BLUE_DARK)
    draw.rounded_rectangle(box(64, 136, 400, 424), radius=p(44), fill=BLUE)
    left, top, right, _ = box(120, 192, 344, 416)
    side = right - left
    mask = glyph_mask(network, 128).resize((side, side), Image.LANCZOS)
    image.paste(WHITE, (left, top), mask)


def render_mark(size, background, mode="RGB"):
    image = Image.new(mode, (size * SCALE, size * SCALE), background)
    mark(image, 0, round(size * SCALE / 64), size * SCALE)
    return image.resize((size, size), Image.LANCZOS)


def fanart():
    s = SCALE
    image = Image.new("RGB", (1280 * s, 720 * s), BG)
    mark(image, 120 * s, 210 * s, 300 * s)
    draw = ImageDraw.Draw(image)
    title = ImageFont.truetype(FONTS + "/Inter-Bold.ttf", 92 * s)
    tagline = ImageFont.truetype(FONTS + "/Inter-Medium.ttf", 34 * s)
    draw.text((452 * s, 268 * s), "Easy Network", font=title, fill=WHITE)
    draw.text((456 * s, 392 * s), "Everything on your home network", font=tagline, fill=GREY)
    draw.rounded_rectangle((456 * s, 456 * s, 536 * s, 464 * s), radius=4 * s, fill=BLUE)
    return image.resize((1280, 720), Image.LANCZOS)


# Screenshots: the windows at 1920 x 1080, in the palette of tools/generate_m3u_channels_skin.py, reduced to 1280 x 720.

def argb(value):
    number = int(value, 16)
    return ((number >> 16) & 255, (number >> 8) & 255, number & 255, (number >> 24) & 255)


SURFACE, RAISED, FOCUS = argb("FF17181B"), argb("FF222328"), argb("FF4682B4")
TEXT, TEXT2, ON_FOCUS, ON_FOCUS2 = argb("FFF4F4F5"), argb("FF9C9EA6"), argb("FFFFFFFF"), argb("FFD6E6FF")
ACCENT, DANGER, GREEN = argb("FF3B8BFF"), argb("FFE5484D"), argb("FF3DD68C")
SIZES = {"font12": ("NotoSans-Regular.ttf", 25), "font13": ("NotoSans-Regular.ttf", 30),
         "font32_title": ("NotoSans-Bold.ttf", 32)}
# The sample network, made up: names, addresses and hardware addresses of no real network.
SAMPLE = [
    ("Kodi da sala", "this", "Este aparelho  ·  Raspberry Pi", "192.168.0.12", None, False),
    ("Archer C6", "router", "Roteador  ·  TP-Link", "192.168.0.1", None, False),
    ("iPhone de Ana", "phone", "Celular  ·  Endereço privado", "192.168.0.23", None, True),
    ("TV da sala", "tv", "TV ou TV box  ·  Samsung", "192.168.0.31", None, False),
    ("Impressora do escritório", "printer", "Impressora  ·  Epson", "192.168.0.40", None, False),
    ("Câmera da garagem", "camera", "Câmera  ·  Intelbras", "192.168.0.52", None, True),
    ("Notebook do Pedro", "computer", "Computador  ·  Intel", "192.168.0.60", None, False),
    ("Echo da cozinha", "speaker", "Caixa de som  ·  Amazon", "192.168.0.71", "Visto há 3 h", False),
]


class Screen:
    def __init__(self):
        self.image = Image.new("RGBA", (1920, 1080), argb("FF0E0F11"))
        self.draw = ImageDraw.Draw(self.image)
        self.fonts = {}

    def font(self, name):
        if name not in self.fonts:
            filename, size = SIZES[name]
            self.fonts[name] = ImageFont.truetype(os.path.join(NOTO, filename), size)
        return self.fonts[name]

    def panel(self, left, top, width, height, color):
        self.draw.rounded_rectangle((left, top, left + width - 1, top + height - 1), radius=14, fill=color)

    def rect(self, left, top, width, height, color):
        self.draw.rectangle((left, top, left + width - 1, top + height - 1), fill=color)

    def label(self, left, top, width, height, text, font, color, align="left"):
        face = self.font(font)
        while face.getlength(text) > width and len(text) > 1:
            text = text[:-2] + "…"
        x = {"left": left, "right": left + width, "center": left + width / 2}[align]
        anchor = {"left": "lm", "right": "rm", "center": "mm"}[align]
        self.draw.text((x, top + height / 2), text, font=face, fill=color, anchor=anchor)

    def icon(self, left, top, size, paint, color):
        mask = glyph_mask(paint, 128).resize((size, size), Image.LANCZOS)
        self.image.paste(Image.new("RGBA", (size, size), color), (left, top), mask)

    def logo(self, left, top, size):
        mark_image = render_mark(size, (0, 0, 0, 0), "RGBA")
        self.image.alpha_composite(mark_image, (left, top))

    def button(self, left, top, width, height, text, focused=False, color=TEXT, align="center", offset=0):
        self.panel(left, top, width, height, FOCUS if focused else RAISED)
        self.label(left + offset, top, width - 2 * offset if align == "center" else width - offset, height, text, "font13",
                   ON_FOCUS if focused else color, align)

    def badge(self, left, top, focused=False):
        self.panel(left, top, 112, 40, ON_FOCUS if focused else ACCENT)
        self.label(left, top, 112, 40, "NOVO", "font12", FOCUS if focused else ON_FOCUS, "center")

    def dim(self):
        self.image.alpha_composite(Image.new("RGBA", (1920, 1080), (0, 0, 0, 217)))

    def save(self, name):
        self.image.convert("RGB").resize((1280, 720), Image.LANCZOS).save(os.path.join(SHOTS, name), quality=90,
                                                                         optimize=True)


def main_window(selected=2, focus_list=True):
    screen = Screen()
    screen.logo(56, 30, 56)
    screen.label(128, 28, 900, 60, "Easy Network", "font32_title", TEXT)
    screen.label(1360, 28, 500, 60, "20:42", "font32_title", TEXT2, "right")
    # Filters, the network and the buttons.
    screen.panel(40, 110, 520, 930, SURFACE)
    for index, (name, count) in enumerate((("Todos", "8"), ("Online", "7"), ("Novos", "2"), ("Offline", "1"))):
        top = 130 + index * 68
        if index == 0:
            screen.panel(50, top + 2, 500, 64, RAISED)
            screen.rect(60, top + 20, 5, 28, ACCENT)
        screen.label(78, top, 352, 68, name, "font13", TEXT if index == 0 else TEXT2)
        screen.label(430, top, 96, 68, count, "font12", TEXT2 if index == 0 else argb("FF62656D"), "right")
    screen.rect(60, 422, 480, 2, RAISED)
    screen.label(64, 440, 470, 36, "Sua rede", "font12", ACCENT)
    for top, title, value in ((486, "Este aparelho", "192.168.0.12/24"), (536, "Roteador", "192.168.0.1"),
                              (586, "Última busca", "20:41")):
        screen.label(64, top, 230, 44, title, "font13", TEXT2)
        screen.label(264, top, 272, 44, value, "font13", TEXT, "right")
    screen.button(60, 876, 480, 64, "Marcar todos como conhecidos")
    screen.button(60, 956, 480, 64, "Procurar de novo")
    # The devices.
    screen.panel(580, 110, 1300, 930, SURFACE)
    screen.label(612, 114, 1240, 56, "Todos os aparelhos", "font32_title", TEXT)
    screen.label(612, 166, 1240, 32, "7 online  ·  2 novos  ·  8 no total", "font12", TEXT2)
    screen.rect(604, 206, 1252, 2, RAISED)
    for index, (name, kind, line, address, seen, new) in enumerate(SAMPLE):
        left, top = 612, 226 + index * 100
        focused = index == selected
        if focused:
            screen.panel(left, top + 2, 1240, 96, FOCUS if focus_list else RAISED)
        lit = focused and focus_list
        screen.icon(left + 26, top + 22, 52, KINDS[kind], ON_FOCUS if lit else TEXT2)
        screen.label(left + 100, top + 8, 640, 44, name, "font13", ON_FOCUS if lit else TEXT)
        screen.label(left + 100, top + 50, 640, 36, line, "font12", ON_FOCUS2 if lit else TEXT2)
        screen.label(left + 770, top + 8, 310, 44, address, "font12", ON_FOCUS2 if lit else TEXT2)
        if seen:
            screen.label(left + 770, top + 50, 318, 36, seen, "font12", ON_FOCUS2 if lit else TEXT2)
        else:
            screen.icon(left + 772, top + 60, 16, dot, GREEN)
            screen.label(left + 798, top + 50, 290, 36, "Online", "font12", ON_FOCUS2 if lit else TEXT2)
        if new:
            screen.badge(left + 1100, top + 30, lit)
    return screen


def device_window():
    screen = main_window(selected=5, focus_list=False)
    screen.dim()
    left, top, width = 260, 150, 1400
    screen.panel(left, top, width, 780, SURFACE)
    screen.icon(left + 40, top + 44, 64, camera, TEXT)
    screen.label(left + 128, top + 30, 1000, 60, "Câmera da garagem", "font32_title", TEXT)
    screen.label(left + 128, top + 86, 1000, 36, "Câmera  ·  Intelbras  ·  Online", "font12", TEXT2)
    screen.badge(left + width - 152, top + 40)
    screen.rect(left + 30, top + 150, width - 60, 2, RAISED)
    rows = (("Fabricante", "Intelbras"), ("Modelo", "—"), ("Endereço IP", "192.168.0.52"),
            ("Endereço MAC", "10:2c:6b:4e:91:a3"), ("Visto pela primeira vez", "28/12 19:15"),
            ("Visto por último", "Online agora"), ("Latência", "6 ms"))
    for index, (title, value) in enumerate(rows):
        y = top + 166 + index * 54
        screen.label(left + 40, y, 330, 54, title, "font13", TEXT2)
        screen.label(left + 380, y, 430, 54, value, "font13", TEXT)
    screen.label(left + 40, top + 556, 400, 44, "Serviços", "font13", TEXT2)
    screen.label(left + 40, top + 600, 760, 44, "Página de configuração (web)  ·  Câmera (RTSP)", "font13", TEXT)
    screen.rect(left + 830, top + 166, 2, 574, RAISED)
    for index, (text, color) in enumerate((("Renomear", TEXT), ("Marcar como conhecido", TEXT),
                                           ("Testar de novo", TEXT), ("Esquecer", DANGER))):
        screen.button(left + 860, top + 166 + index * 88, 500, 80, text, index == 1, color, "left", 32)
    return screen


def main():
    os.makedirs(MEDIA, exist_ok=True)
    os.makedirs(SHOTS, exist_ok=True)
    render_mark(512, BG).save(os.path.join(RESOURCES, "icon.png"), optimize=True)
    render_mark(256, (0, 0, 0, 0), "RGBA").save(os.path.join(MEDIA, "logo.png"), optimize=True)
    fanart().save(os.path.join(RESOURCES, "fanart.jpg"), quality=90, optimize=True)
    for kind, paint in KINDS.items():
        save_glyph("kind-%s.png" % kind, paint)
    save_glyph("network.png", network)
    save_glyph("dot.png", dot, 32)
    # Shared textures of the Monteiro add-ons.
    channels = os.path.join(ROOT, "script.m3u.channels", "resources", "skins", "default", "media")
    for name in ("white.png", "panel.png"):
        shutil.copy2(os.path.join(channels, name), os.path.join(MEDIA, name))
    main_window().save("screenshot-01.jpg")
    device_window().save("screenshot-02.jpg")


if __name__ == "__main__":
    main()
