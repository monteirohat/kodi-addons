"""Easy AI artwork: add-on icon, header mark, fanart and the icons of the window.

The mark is the sparkles of AI, one large four-pointed star with two small ones, on the cards of the other Easy add-ons.
The same sparkles, drawn by tools/generate_monteiro_skin.py, are the AI button of the settings of the Monteiro skin.
Requires Pillow and the Inter font (SIL Open Font License, https://rsms.me/inter/). Run with the folder that holds
Inter-Bold.ttf and Inter-Medium.ttf:

    python3 tools/generate_easy_ai_art.py path/to/inter/extras/ttf
"""

import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ADDON = os.path.join(ROOT, "script.easy.ai")
RESOURCES = os.path.join(ADDON, "resources")
MEDIA = os.path.join(RESOURCES, "skins", "default", "media")
BG = (14, 15, 17)
BLUE = (59, 139, 255)
BLUE_DARK = (43, 108, 214)
WHITE = (255, 255, 255)
GREY = (156, 158, 166)
SCALE = 4  # draw large, then reduce for smooth edges
# The stars of the sparkles in a box of 128: center and radius. The same as in tools/generate_monteiro_skin.py.
STARS = [(52, 72, 50), (102, 24, 20), (104, 100, 12)]
FULLNESS = 1.6


def star(draw, cx, cy, radius, fill=255, fullness=FULLNESS, steps=24):
    """A four-pointed star with curved sides. Each side is an arc of a circle centered beyond the corner of the
    square of the star, so the tips are sharp; the larger fullness, the farther the circle and the fuller the star."""
    points = []
    tips = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    for index, (ax, ay) in enumerate(tips):
        bx, by = tips[(index + 1) % 4]
        ox, oy = cx + (ax + bx) * fullness * radius, cy + (ay + by) * fullness * radius
        arc = math.hypot(radius - fullness * radius, fullness * radius)
        start = math.atan2(cy + ay * radius - oy, cx + ax * radius - ox)
        end = math.atan2(cy + by * radius - oy, cx + bx * radius - ox)
        if end - start > math.pi:
            end -= 2 * math.pi
        elif start - end > math.pi:
            end += 2 * math.pi
        for step in range(steps + 1):
            angle = start + (end - start) * step / steps
            points.append((ox + arc * math.cos(angle), oy + arc * math.sin(angle)))
    draw.polygon(points, fill=fill)


def sparkles(draw, x, y, size, fill=255):
    """The sparkles in the size x size box whose top left is (x, y)."""
    unit = size / 128
    for cx, cy, radius in STARS:
        star(draw, x + cx * unit, y + cy * unit, radius * unit, fill)


def mark(draw, x, y, size):
    """A blue card with white sparkles, over a second card. (x, y) is the top left of a size x size box."""
    u = size / 512
    p = lambda value: value * u
    box = lambda a, b, c, d: (x + p(a), y + p(b), x + p(c), y + p(d))
    draw.rounded_rectangle(box(112, 72, 448, 328), radius=p(40), fill=BLUE_DARK)
    draw.rounded_rectangle(box(64, 136, 400, 424), radius=p(44), fill=BLUE)
    sparkles(draw, x + p(128), y + p(176), p(208), WHITE)


def render(width, height, paint, background, mode="RGB"):
    image = Image.new(mode, (width * SCALE, height * SCALE), background)
    paint(ImageDraw.Draw(image), SCALE)
    return image.resize((width, height), Image.LANCZOS)


def fanart(draw, s):
    mark(draw, 120 * s, 210 * s, 300 * s)
    title = ImageFont.truetype(FONTS + "/Inter-Bold.ttf", 92 * s)
    tagline = ImageFont.truetype(FONTS + "/Inter-Medium.ttf", 34 * s)
    draw.text((452 * s, 268 * s), "Easy AI", font=title, fill=WHITE)
    draw.text((456 * s, 392 * s), "Your TV, from an AI assistant", font=tagline, fill=GREY)
    draw.rounded_rectangle((456 * s, 456 * s, 536 * s, 464 * s), radius=4 * s, fill=BLUE)


# Icons: white shapes on transparent, colored by the window.

def glyph(name, paint):
    image = Image.new("L", (128 * 8, 128 * 8), 0)
    paint(ImageDraw.Draw(image), lambda value: value * 8)
    out = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
    out.putalpha(image.resize((128, 128), Image.LANCZOS))
    out.save(os.path.join(MEDIA, name), optimize=True)


def sparkles_on(d, p):
    """The assistant is on."""
    sparkles(d, 0, 0, p(128))


def sparkles_off(d, p):
    """The sparkles, faint, crossed by a line: the assistant is off."""
    sparkles(d, 0, 0, p(128), fill=110)
    d.line([(p(14), p(14)), (p(114), p(114))], fill=0, width=p(26))
    d.line([(p(14), p(14)), (p(114), p(114))], fill=255, width=p(12))


def main():
    os.makedirs(MEDIA, exist_ok=True)
    render(512, 512, lambda d, s: mark(d, 0, 8 * s, 512 * s), BG).save(os.path.join(RESOURCES, "icon.png"), optimize=True)
    render(256, 256, lambda d, s: mark(d, 0, 4 * s, 256 * s), (0, 0, 0, 0), "RGBA").save(os.path.join(MEDIA, "logo.png"), optimize=True)
    render(1280, 720, fanart, BG).save(os.path.join(RESOURCES, "fanart.jpg"), quality=90, optimize=True)
    for name, paint in (("sparkles.png", sparkles_on), ("sparkles-off.png", sparkles_off)):
        glyph(name, paint)
    # Shared textures and icons of the Monteiro add-ons.
    channels = os.path.join(ROOT, "script.m3u.channels", "resources", "skins", "default", "media")
    speed = os.path.join(ROOT, "script.easy.speed", "resources", "skins", "default", "media")
    for folder, names in ((channels, ["white.png", "panel.png"]), (speed, ["check.png", "failed.png"])):
        for name in names:
            shutil.copy2(os.path.join(folder, name), os.path.join(MEDIA, name))


if __name__ == "__main__":
    main()
