"""Generate the Reload ribbon icons: a circular refresh arrow.
Monochrome magenta line art (docs/ui-standards.md).

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_reload_icon.py

Writes icon.png (light ribbon) and icon.dark.png (dark ribbon), 96 x 96 px,
transparent, in the colours from flylow_ui.palette.ICON_COLORS, plus
update.png and update.dark.png: the same arrow with a solid dot in the
top-right gap, shown while GitHub has updates waiting
(flylow_session.watcher).
"""
from __future__ import print_function

import math
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
from flylow_ui import palette  # noqa: E402

SIZE = 96
SCALE = 4
STROKE = 6        # px at final size; even weight across the set
RADIUS = 33       # centre line of the arc
GAP_START = -70   # degrees (PIL: 0 = 3 o'clock, clockwise); the open gap
GAP_END = -20     # sits top right, the arrowhead at its leading end
HEAD = 15         # arrowhead leg length
DOT_CENTRE = (80, 16)   # top right, in the arrow's open gap
DOT_RADIUS = 11
DOT_CLEAR = 4           # transparent ring between the dot and the arrow
TARGET = os.path.join(HERE, "..", "FlyLowBeTools.tab", "FlyLow.panel",
                      "Reload.pushbutton")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _point(cx, cy, r, deg):
    a = math.radians(deg)
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def draw(color, dot=False):
    s = SCALE
    big = SIZE * s
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * s
    c = big / 2.0
    r = RADIUS * s
    # Arc running clockwise from the end of the gap round to its start.
    box = (c - r - w / 2.0, c - r - w / 2.0, c + r + w / 2.0, c + r + w / 2.0)
    d.arc(box, start=GAP_END, end=GAP_START + 360, fill=color, width=w)
    # Round the tail end so it matches the line joints elsewhere.
    tx, ty = _point(c, c, r, GAP_END)
    d.ellipse((tx - w / 2.0, ty - w / 2.0, tx + w / 2.0, ty + w / 2.0),
              fill=color)
    # Arrowhead at the leading end, pointing clockwise (along the tangent).
    tip_deg = GAP_START + 360
    px, py = _point(c, c, r, tip_deg)
    tangent = math.radians(tip_deg + 90)          # clockwise direction
    h = HEAD * s
    for spread in (150, -150):
        a = tangent + math.radians(spread)
        d.line([(px + h * math.cos(a), py + h * math.sin(a)), (px, py)],
               fill=color, width=w, joint="curve")
    d.ellipse((px - w / 2.0, py - w / 2.0, px + w / 2.0, py + w / 2.0),
              fill=color)
    if dot:
        dx, dy = DOT_CENTRE[0] * s, DOT_CENTRE[1] * s
        clear = (DOT_RADIUS + DOT_CLEAR) * s
        # Cut a clear ring first so the dot reads apart from the arrow.
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).ellipse(
            (dx - clear, dy - clear, dx + clear, dy + clear), fill=255)
        img.paste((0, 0, 0, 0), (0, 0), mask)
        r = DOT_RADIUS * s
        d.ellipse((dx - r, dy - r, dx + r, dy + r), fill=color)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for name, hex_color in palette.ICON_COLORS.items():
        for dot, stem in ((False, "icon"), (True, "update")):
            path = os.path.join(TARGET, name.replace("icon", stem, 1))
            draw(_rgba(hex_color), dot=dot).save(path)
            print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
