"""Easy Weather artwork: add-on icon, header mark, fanart, the icons of the weather and the icons of the details.

Uses the colors and shapes of the other Easy add-ons. The icons of the weather, weather-<name>.png, are also copied to
the media of the Monteiro skin by tools/generate_monteiro_skin.py, for the home screen. Requires Pillow and the Inter
font (SIL Open Font License, https://rsms.me/inter/). Run with the folder that holds Inter-Bold.ttf and Inter-Medium.ttf:

    python3 tools/generate_easy_weather_art.py path/to/inter/extras/ttf
"""

import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ADDON = os.path.join(ROOT, "script.easy.weather")
RESOURCES = os.path.join(ADDON, "resources")
MEDIA = os.path.join(RESOURCES, "skins", "default", "media")
BG = (14, 15, 17)
BLUE = (59, 139, 255)
BLUE_DARK = (43, 108, 214)
WHITE = (255, 255, 255)
GREY = (156, 158, 166)
SCALE = 4  # draw large, then reduce for smooth edges
GLYPH_SCALE = 8
# The icons of the weather show large in the window, so they are drawn at 256 pixels; the others at 128.
WEATHER_SIZE = 256


# Shapes on a grid of 128 units: p turns units into pixels. White (255) draws, black (0) cuts a gap.

def sun(d, p, cx, cy, radius, ray_from, ray_to, width, fill=255):
    d.ellipse((p(cx - radius), p(cy - radius), p(cx + radius), p(cy + radius)), fill=fill)
    for step in range(8):
        angle = math.radians(step * 45)
        x1, y1 = cx + ray_from * math.cos(angle), cy + ray_from * math.sin(angle)
        x2, y2 = cx + ray_to * math.cos(angle), cy + ray_to * math.sin(angle)
        d.line([(p(x1), p(y1)), (p(x2), p(y2))], fill=fill, width=round(p(width)))
        for x, y in ((x1, y1), (x2, y2)):
            d.ellipse((p(x - width / 2), p(y - width / 2), p(x + width / 2), p(y + width / 2)), fill=fill)


def moon(d, p, cx, cy, radius, fill=255, cut=0):
    """A crescent: a disc with a disc cut from its upper right."""
    d.ellipse((p(cx - radius), p(cy - radius), p(cx + radius), p(cy + radius)), fill=fill)
    shift, inner = radius * 0.55, radius * 0.85
    d.ellipse((p(cx + shift - inner), p(cy - shift - inner), p(cx + shift + inner), p(cy - shift + inner)), fill=cut)


def cloud(d, p, ox, oy, size, fill=255, grow=0):
    """A cloud in the box of 128 units scaled by size and moved by (ox, oy). grow makes it larger on every side, to cut
    a gap around it."""
    at = lambda x, y: (ox + x * size, oy + y * size)
    for cx, cy, radius in ((66, 52, 32), (38, 66, 22), (92, 68, 22)):
        x, y = at(cx, cy)
        r = radius * size + grow
        d.ellipse((p(x - r), p(y - r), p(x + r), p(y + r)), fill=fill)
    x1, y1 = at(12, 62)
    x2, y2 = at(116, 102)
    d.rounded_rectangle((p(x1 - grow), p(y1 - grow), p(x2 + grow), p(y2 + grow)), radius=p(20 * size + grow), fill=fill)


def drop(d, p, cx, cy, size, fill=255):
    """A rain drop whose round bottom is centered on (cx, cy)."""
    r = size
    d.ellipse((p(cx - r), p(cy - r), p(cx + r), p(cy + r)), fill=fill)
    d.polygon([(p(cx), p(cy - r * 2.2)), (p(cx - r * 0.94), p(cy - r * 0.34)), (p(cx + r * 0.94), p(cy - r * 0.34))], fill=fill)


def streak(d, p, x, y, length, width=9, fill=255):
    """A slanted line of rain from (x, y), down and to the left."""
    x2, y2 = x - length * 0.35, y + length
    d.line([(p(x), p(y)), (p(x2), p(y2))], fill=fill, width=round(p(width)))
    for cx, cy in ((x, y), (x2, y2)):
        d.ellipse((p(cx - width / 2), p(cy - width / 2), p(cx + width / 2), p(cy + width / 2)), fill=fill)


def dot(d, p, cx, cy, radius, fill=255):
    d.ellipse((p(cx - radius), p(cy - radius), p(cx + radius), p(cy + radius)), fill=fill)


def high_cloud(d, p):
    """The cloud of the icons with rain or snow, higher, to leave room under it."""
    cloud(d, p, 6, -8, 0.9)


def clear_day(d, p):
    sun(d, p, 64, 64, 26, 40, 56, 10)


def clear_night(d, p):
    moon(d, p, 60, 68, 46)


def partly_day(d, p):
    sun(d, p, 44, 44, 20, 31, 41, 8)
    cloud(d, p, 26, 22, 0.8, fill=0, grow=7)
    cloud(d, p, 26, 22, 0.8)


def partly_night(d, p):
    moon(d, p, 42, 42, 28)
    cloud(d, p, 26, 22, 0.8, fill=0, grow=7)
    cloud(d, p, 26, 22, 0.8)


def cloudy(d, p):
    # A small cloud behind a large one.
    cloud(d, p, 46, 2, 0.6)
    cloud(d, p, 0, 22, 0.9, fill=0, grow=7)
    cloud(d, p, 0, 22, 0.9)


def fog(d, p):
    cloud(d, p, 14, -6, 0.78)
    for top, left, right in ((86, 12, 116), (106, 28, 100)):
        d.rounded_rectangle((p(left), p(top), p(right), p(top + 11)), radius=p(5.5), fill=255)


def drizzle(d, p):
    # Small drops, so it reads as water: round dots under a cloud were taken for snow or hail.
    high_cloud(d, p)
    for cx, cy in ((42, 106), (66, 118), (90, 106)):
        drop(d, p, cx, cy, 7)


def rain(d, p):
    high_cloud(d, p)
    for x in (44, 68, 92):
        streak(d, p, x, 90, 30)


def sleet(d, p):
    high_cloud(d, p)
    streak(d, p, 46, 90, 30)
    dot(d, p, 70, 104, 7)
    streak(d, p, 98, 90, 30)


def snow(d, p):
    high_cloud(d, p)
    for cx, cy in ((40, 98), (64, 110), (88, 98), (52, 122), (76, 122)):
        flake(d, p, cx, cy, 7)


def flake(d, p, cx, cy, radius, width=4):
    for step in range(3):
        angle = math.radians(90 + step * 60)
        dx, dy = radius * math.cos(angle), radius * math.sin(angle)
        d.line([(p(cx - dx), p(cy - dy)), (p(cx + dx), p(cy + dy))], fill=255, width=round(p(width)))
    dot(d, p, cx, cy, width * 0.75)


def storm(d, p):
    high_cloud(d, p)
    bolt = [(70, 70), (46, 104), (62, 104), (52, 128), (84, 92), (67, 92), (78, 70)]
    d.polygon([(p(x), p(y)) for x, y in bolt], fill=0)
    d.polygon([(p(x), p(y)) for x, y in ((71, 78), (52, 102), (66, 102), (58, 122), (80, 96), (65, 96), (75, 78))], fill=255)


WEATHER = {"clear-day": clear_day, "clear-night": clear_night, "partly-day": partly_day, "partly-night": partly_night,
           "cloudy": cloudy, "fog": fog, "drizzle": drizzle, "rain": rain, "sleet": sleet, "snow": snow, "storm": storm}


# Icons of the details --------------------------------------------------------------------------------------------------

def humidity(d, p):
    """A drop."""
    drop(d, p, 64, 82, 34)


def wind(d, p):
    """Three lines of wind, the top one curled up at its end and the bottom one curled down."""
    width = 9
    for y, length, curl in ((40, 70, 17), (66, 104, 0), (92, 58, 15)):
        d.rounded_rectangle((p(8), p(y - width / 2), p(8 + length), p(y + width / 2)), radius=p(width / 2), fill=255)
        if curl:
            cx = 8 + length
            # The arc starts where the line ends, at the bottom of its circle for the top line and at the top for the
            # bottom line, and turns back over the line for three quarters of the circle.
            middle = y - curl + width / 2 if y < 64 else y + curl - width / 2
            box = (p(cx - curl), p(middle - curl), p(cx + curl), p(middle + curl))
            d.arc(box, start=180, end=90, fill=255, width=round(p(width))) if y < 64 else \
                d.arc(box, start=270, end=180, fill=255, width=round(p(width)))
            end = (cx - curl + width / 2, middle)
            dot(d, p, end[0], end[1], width / 2)


def umbrella(d, p):
    """An umbrella: the chance of rain."""
    d.pieslice((p(10), p(14), p(118), p(122)), start=180, end=360, fill=255)
    for cx in (28, 64, 100):
        dot(d, p, cx, 68, 18, fill=0)
    d.rounded_rectangle((p(59), p(50), p(69), p(106)), radius=p(5), fill=255)
    d.arc((p(36), p(88), p(69), p(122)), start=0, end=180, fill=255, width=round(p(10)))


def uv(d, p):
    """The sun: the ultraviolet index."""
    sun(d, p, 64, 64, 24, 38, 54, 10)


def horizon(d, p, rising):
    """Half a sun on the horizon, with an arrow under it that points up at sunrise and down at sunset."""
    d.pieslice((p(36), p(46), p(92), p(102)), start=180, end=360, fill=255)
    for angle in (200, 235, 270, 305, 340):
        a = math.radians(angle)
        x1, y1 = 64 + 38 * math.cos(a), 74 + 38 * math.sin(a)
        x2, y2 = 64 + 52 * math.cos(a), 74 + 52 * math.sin(a)
        d.line([(p(x1), p(y1)), (p(x2), p(y2))], fill=255, width=round(p(9)))
    d.rounded_rectangle((p(6), p(78), p(122), p(88)), radius=p(5), fill=255)
    if rising:
        d.polygon([(p(64), p(96)), (p(46), p(120)), (p(82), p(120))], fill=255)
    else:
        d.polygon([(p(64), p(122)), (p(46), p(98)), (p(82), p(98))], fill=255)


def sunrise(d, p):
    horizon(d, p, True)


def sunset(d, p):
    horizon(d, p, False)


def thermometer(d, p):
    """A thermometer: the temperature it feels like."""
    d.rounded_rectangle((p(48), p(6), p(80), p(90)), radius=p(16), fill=255)
    dot(d, p, 64, 98, 26)
    d.rounded_rectangle((p(56), p(14), p(72), p(86)), radius=p(8), fill=0)
    dot(d, p, 64, 98, 18, fill=0)
    d.rounded_rectangle((p(59), p(46), p(69), p(100)), radius=p(5), fill=255)
    dot(d, p, 64, 98, 13)


def place(d, p):
    """A map pin."""
    dot(d, p, 64, 50, 40)
    d.polygon([(p(28), p(68)), (p(100), p(68)), (p(64), p(124))], fill=255)
    dot(d, p, 64, 50, 16, fill=0)


# Icon, mark and fanart --------------------------------------------------------------------------------------------------

def glyph_mask(paint, size):
    image = Image.new("L", (size * GLYPH_SCALE, size * GLYPH_SCALE), 0)
    unit = size * GLYPH_SCALE / 128
    paint(ImageDraw.Draw(image), lambda value: value * unit)
    return image


def mark(image, x, y, size):
    """A blue card with a white sun behind a cloud, over a second card. (x, y) is the top left of a size x size box."""
    u = size / 512
    p = lambda value: value * u
    box = lambda a, b, c, d: (round(x + p(a)), round(y + p(b)), round(x + p(c)), round(y + p(d)))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(box(112, 72, 448, 328), radius=p(40), fill=BLUE_DARK)
    draw.rounded_rectangle(box(64, 136, 400, 424), radius=p(44), fill=BLUE)
    left, top, right, _ = box(96, 152, 368, 424)
    side = right - left
    mask = glyph_mask(partly_day, 128).resize((side, side), Image.LANCZOS)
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
    draw.text((452 * s, 268 * s), "Easy Weather", font=title, fill=WHITE)
    draw.text((456 * s, 392 * s), "Your weather, today and all week", font=tagline, fill=GREY)
    draw.rounded_rectangle((456 * s, 456 * s, 536 * s, 464 * s), radius=4 * s, fill=BLUE)
    return image.resize((1280, 720), Image.LANCZOS)


def save_glyph(name, paint, size=128):
    out = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    out.putalpha(glyph_mask(paint, size).resize((size, size), Image.LANCZOS))
    out.save(os.path.join(MEDIA, name), optimize=True)


def main():
    os.makedirs(MEDIA, exist_ok=True)
    render_mark(512, BG).save(os.path.join(RESOURCES, "icon.png"), optimize=True)
    render_mark(256, (0, 0, 0, 0), "RGBA").save(os.path.join(MEDIA, "logo.png"), optimize=True)
    fanart().save(os.path.join(RESOURCES, "fanart.jpg"), quality=90, optimize=True)
    for name, paint in WEATHER.items():
        save_glyph("weather-%s.png" % name, paint, WEATHER_SIZE)
    # The icon of the weather without a forecast, as on the home screen of the Monteiro skin.
    save_glyph("weather.png", partly_day, WEATHER_SIZE)
    for name, paint in (("humidity.png", humidity), ("wind.png", wind), ("umbrella.png", umbrella), ("uv.png", uv),
                        ("sunrise.png", sunrise), ("sunset.png", sunset), ("thermometer.png", thermometer),
                        ("place.png", place)):
        save_glyph(name, paint)
    # Shared textures and icons of the Monteiro add-ons.
    channels = os.path.join(ROOT, "script.m3u.channels", "resources", "skins", "default", "media")
    connect = os.path.join(ROOT, "script.easy.connect", "resources", "skins", "default", "media")
    for folder, names in ((channels, ["white.png", "panel.png", "search.png"]), (connect, ["refresh.png"])):
        for name in names:
            shutil.copy2(os.path.join(folder, name), os.path.join(MEDIA, name))


if __name__ == "__main__":
    main()
