"""Generate the Schedule Master ribbon icons: a schedule grid wearing a
crown (the master of schedules). Monochrome magenta line art
(docs/ui-standards.md).

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_schedule_master_icon.py

Writes icon.png (light ribbon) and icon.dark.png (dark ribbon), 96 x 96 px,
transparent, in the colours from flylow_ui.palette.ICON_COLORS.
"""
from __future__ import print_function

import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "FlyLowBeTools.extension", "lib"))
from flylow_ui import palette  # noqa: E402

SIZE = 96
SCALE = 4
STROKE = 6        # px at final size; matches the other icons
COLS, ROWS = 3, 3
GRID = (12, 40, 84, 88)   # x0, y0, x1, y1 in final px
RADIUS = 6
TARGET = os.path.join(HERE, "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Schedules.panel",
                      "Schedule Master.pushbutton")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _p(*points):
    return [(x * SCALE, y * SCALE) for x, y in points]


def draw(color):
    big = SIZE * SCALE
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * SCALE

    # The schedule: outline, a heavier header line, thinner cell lines.
    x0, y0, x1, y1 = GRID
    d.rounded_rectangle([v * SCALE for v in GRID], radius=RADIUS * SCALE,
                        outline=color, width=w)
    for i in range(1, COLS):
        x = x0 + (x1 - x0) * i / float(COLS)
        d.line(_p((x, y0), (x, y1)), fill=color, width=w // 2)
    for j in range(1, ROWS):
        y = y0 + (y1 - y0) * j / float(ROWS)
        d.line(_p((x0, y), (x1, y)), fill=color, width=w if j == 1 else w // 2)

    # The crown, with a jewel on each point.
    d.line(_p((24, 32), (20, 10), (36, 22), (48, 6), (60, 22), (76, 10),
              (72, 32), (24, 32)), fill=color, width=w, joint="curve")
    for x, y in ((20, 10), (48, 6), (76, 10)):
        d.ellipse(((x - 3) * SCALE, (y - 3) * SCALE,
                   (x + 3) * SCALE, (y + 3) * SCALE), fill=color)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for name, hex_color in palette.ICON_COLORS.items():
        path = os.path.join(TARGET, name)
        draw(_rgba(hex_color)).save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
