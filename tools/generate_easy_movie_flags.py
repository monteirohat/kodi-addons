"""Easy Movie flags: the small flags of the languages of the sources, and the badges of the marks and of the other
languages.

The fonts of Kodi draw the flag emoji of the addons as empty boxes, so the sources screen shows these images instead.
Each flag is drawn here in a simple form, with its main colors and shapes and without the fine details of a coat of
arms. The badges are drawn in the colors of the Easy add-ons: a globe for many audio tracks, two speech bubbles for two,
a subtitle for subtitles, and a plain one, over which the window writes the code of a language without a flag of its
own. gui.py maps each language to its file. Requires Pillow:

    python3 tools/generate_easy_movie_flags.py
"""

import math
import os

from PIL import Image, ImageDraw

MEDIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "script.m3u.movies", "resources", "skins", "default",
                     "media")
# The flags show at 60 x 40 on the 1080 lines of the interface, and are saved at twice that, for 4K screens.
WIDTH, HEIGHT = 120, 80
SCALE = 4  # draw large, then reduce for smooth edges
RADIUS = 10
# A faint light edge keeps dark flags and badges apart from the dark rows.
EDGE = (255, 255, 255, 64)
EDGE_WIDTH = 2
BADGE = (52, 54, 61)
GLYPH = (244, 244, 245)
GLYPH2 = (156, 158, 166)


def p(value):
    """Units of the 120 x 80 flag in pixels of the drawing."""
    return round(value * SCALE)


def box(left, top, right, bottom):
    return (p(left), p(top), p(right), p(bottom))


def stripes(d, colors, vertical=False, weights=None):
    """Bands of colors across the flag, from the top or from the left, as wide as their weights."""
    weights = weights or [1] * len(colors)
    total, start = sum(weights), 0
    for color, weight in zip(colors, weights):
        end = start + weight
        if vertical:
            d.rectangle(box(WIDTH * start / total, 0, WIDTH * end / total, HEIGHT), fill=color)
        else:
            d.rectangle(box(0, HEIGHT * start / total, WIDTH, HEIGHT * end / total), fill=color)
        start = end


def disc(d, cx, cy, radius, fill):
    d.ellipse(box(cx - radius, cy - radius, cx + radius, cy + radius), fill=fill)


def star(d, cx, cy, radius, fill, turn=0.0):
    """A five-pointed star, its first point up, turned by turn radians."""
    points = []
    for step in range(10):
        r = radius if step % 2 == 0 else radius * 0.382
        angle = -math.pi / 2 + turn + step * math.pi / 5
        points.append((p(cx + r * math.cos(angle)), p(cy + r * math.sin(angle))))
    d.polygon(points, fill=fill)


def bar(d, cx, cy, length, thickness, angle, fill):
    """A bar centered on (cx, cy), turned by angle radians."""
    dx, dy = math.cos(angle), math.sin(angle)
    nx, ny = -dy, dx
    corners = [(cx + sx * dx * length / 2 + sy * nx * thickness / 2, cy + sx * dy * length / 2 + sy * ny * thickness / 2)
               for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    d.polygon([(p(x), p(y)) for x, y in corners], fill=fill)


# Flags -----------------------------------------------------------------------------------------------------------------

def brazil(d):
    """Green, with a yellow rhombus and a blue globe crossed by a white band."""
    d.rectangle(box(0, 0, WIDTH, HEIGHT), fill=(0, 156, 59))
    d.polygon([(p(10), p(40)), (p(60), p(8)), (p(110), p(40)), (p(60), p(72))], fill=(255, 223, 0))
    disc(d, 60, 40, 17, (0, 39, 118))
    # The band is part of a larger circle below the globe, kept inside the globe.
    band = []
    for step in range(121):
        angle = math.radians(200 + step * 140 / 120)
        x, y = 62 + 32 * math.cos(angle), 66 + 32 * math.sin(angle)
        if math.hypot(x - 60, y - 40) < 15.5:
            band.append((p(x), p(y)))
    d.line(band, fill=(255, 255, 255), width=p(3.5))


def portugal(d):
    """Green and red, with a yellow sphere and a red and white shield on their border."""
    d.rectangle(box(0, 0, 48, HEIGHT), fill=(0, 102, 0))
    d.rectangle(box(48, 0, WIDTH, HEIGHT), fill=(255, 0, 0))
    disc(d, 48, 40, 16, (255, 221, 0))
    disc(d, 48, 40, 11, (255, 0, 0))
    d.rounded_rectangle(box(42, 31, 54, 48), radius=p(5), fill=(255, 0, 0))
    d.rounded_rectangle(box(44.5, 33.5, 51.5, 45.5), radius=p(3), fill=(255, 255, 255))


def kingdom(d):
    """The Union Jack, for English: white and red crosses over blue, with white and red diagonals."""
    d.rectangle(box(0, 0, WIDTH, HEIGHT), fill=(1, 33, 105))
    for (x1, y1), (x2, y2) in (((0, 0), (WIDTH, HEIGHT)), ((0, HEIGHT), (WIDTH, 0))):
        d.line([(p(x1), p(y1)), (p(x2), p(y2))], fill=(255, 255, 255), width=p(16))
    for (x1, y1), (x2, y2) in (((0, 0), (WIDTH, HEIGHT)), ((0, HEIGHT), (WIDTH, 0))):
        d.line([(p(x1), p(y1)), (p(x2), p(y2))], fill=(200, 16, 46), width=p(5))
    d.rectangle(box(0, 28, WIDTH, 52), fill=(255, 255, 255))
    d.rectangle(box(48, 0, 72, HEIGHT), fill=(255, 255, 255))
    d.rectangle(box(0, 33, WIDTH, 47), fill=(200, 16, 46))
    d.rectangle(box(53, 0, 67, HEIGHT), fill=(200, 16, 46))


def spain(d):
    stripes(d, [(170, 21, 27), (241, 191, 0), (170, 21, 27)], weights=[1, 2, 1])


def france(d):
    stripes(d, [(0, 35, 149), (255, 255, 255), (237, 41, 57)], vertical=True)


def italy(d):
    stripes(d, [(0, 146, 70), (244, 245, 240), (206, 43, 55)], vertical=True)


def germany(d):
    stripes(d, [(0, 0, 0), (221, 0, 0), (255, 206, 0)])


def japan(d):
    d.rectangle(box(0, 0, WIDTH, HEIGHT), fill=(255, 255, 255))
    disc(d, 60, 40, 24, (188, 0, 45))


def korea(d):
    """White, with the red and blue circle in the middle and a black trigram at each corner."""
    d.rectangle(box(0, 0, WIDTH, HEIGHT), fill=(255, 255, 255))
    red, blue, black = (205, 46, 58), (0, 71, 160), (0, 0, 0)
    d.pieslice(box(40, 20, 80, 60), start=180, end=360, fill=red)
    d.pieslice(box(40, 20, 80, 60), start=0, end=180, fill=blue)
    disc(d, 50, 40, 10, red)
    disc(d, 70, 40, 10, blue)
    slope = math.atan2(HEIGHT, WIDTH)
    # Each trigram: its center, its angle, and which of its three bars are broken.
    for cx, cy, angle, broken in ((19, 15, -slope + math.pi / 2, (False, False, False)),
                                  (101, 65, -slope + math.pi / 2, (True, True, True)),
                                  (101, 15, slope + math.pi / 2, (True, False, True)),
                                  (19, 65, slope + math.pi / 2, (False, True, False))):
        across = (math.cos(angle + math.pi / 2), math.sin(angle + math.pi / 2))
        for index, split in enumerate(broken):
            offset = (index - 1) * 6
            x, y = cx + across[0] * offset, cy + across[1] * offset
            if split:
                for side in (-1, 1):
                    bar(d, x + side * 5.5 * math.cos(angle), y + side * 5.5 * math.sin(angle), 9, 4, angle, black)
            else:
                bar(d, x, y, 20, 4, angle, black)


def china(d):
    d.rectangle(box(0, 0, WIDTH, HEIGHT), fill=(238, 28, 37))
    yellow = (255, 255, 0)
    star(d, 20, 20, 12, yellow)
    for cx, cy in ((40, 8), (48, 16), (48, 28), (40, 36)):
        star(d, cx, cy, 4, yellow, math.atan2(20 - cy, 20 - cx) + math.pi / 2)


def russia(d):
    stripes(d, [(255, 255, 255), (0, 57, 166), (213, 43, 30)])


# Badges ----------------------------------------------------------------------------------------------------------------

def plain(d):
    d.rectangle(box(0, 0, WIDTH, HEIGHT), fill=BADGE)


def globe(d):
    """Many audio tracks: a globe."""
    plain(d)
    line = p(3.5)
    d.ellipse(box(36, 16, 84, 64), outline=GLYPH, width=line)
    d.ellipse(box(50, 16, 70, 64), outline=GLYPH, width=line)
    d.line([(p(36), p(40)), (p(84), p(40))], fill=GLYPH, width=line)
    for y in (28, 52):
        half = math.sqrt(24 ** 2 - (y - 40) ** 2)
        d.line([(p(60 - half), p(y)), (p(60 + half), p(y))], fill=GLYPH, width=p(2.5))


def bubble(d, left, top, right, bottom, fill=None, outline=None):
    """A speech bubble with its tail at the bottom left."""
    d.rounded_rectangle(box(left, top, right, bottom), radius=p(7), fill=fill, outline=outline, width=p(3) if outline else 0)
    tail = [(p(left + 8), p(bottom - 1)), (p(left + 18), p(bottom - 1)), (p(left + 6), p(bottom + 8))]
    d.polygon(tail, fill=fill or outline)


def dual(d):
    """Two audio tracks: two speech bubbles, the one in front apart from the one behind by a gap."""
    plain(d)
    bubble(d, 46, 12, 90, 40, outline=GLYPH2)
    bubble(d, 27, 25, 77, 61, fill=BADGE)
    bubble(d, 30, 28, 74, 58, fill=GLYPH)


def subtitles(d):
    """Subtitles: a screen with two lines of text at its bottom."""
    plain(d)
    d.rounded_rectangle(box(28, 16, 92, 64), radius=p(7), outline=GLYPH, width=p(3.5))
    for left, right, y in ((38, 66, 43), (70, 82, 43), (38, 50, 52), (54, 82, 52)):
        d.rounded_rectangle(box(left, y, right, y + 4.5), radius=p(2.25), fill=GLYPH)


FLAGS = {"br": brazil, "pt": portugal, "gb": kingdom, "es": spain, "fr": france, "it": italy, "de": germany, "jp": japan,
         "kr": korea, "cn": china, "ru": russia, "multi": globe, "dual": dual, "subs": subtitles, "other": plain}


def render(paint):
    """A flag with rounded corners and a faint light edge, drawn large and reduced."""
    image = Image.new("RGBA", (p(WIDTH), p(HEIGHT)), (0, 0, 0, 0))
    paint(ImageDraw.Draw(image))
    ImageDraw.Draw(image, "RGBA").rounded_rectangle(box(0, 0, WIDTH, HEIGHT), radius=p(RADIUS), outline=EDGE,
                                                    width=p(EDGE_WIDTH))
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(box(0, 0, WIDTH, HEIGHT), radius=p(RADIUS), fill=255)
    image.putalpha(mask)
    return image.resize((WIDTH, HEIGHT), Image.LANCZOS)


def main():
    os.makedirs(MEDIA, exist_ok=True)
    for name, paint in FLAGS.items():
        render(paint).save(os.path.join(MEDIA, "flag-%s.png" % name), optimize=True)


if __name__ == "__main__":
    main()
