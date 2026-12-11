"""Generate the Free End Join ribbon icons: an L of walls in plan, the
corner joined, and the free end of the long wall shown with Revit's
disallow-join break (a gap and a short bar) and a two-way arrow for the
flip. Monochrome magenta line art (docs/ui-standards.md).

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_free_end_join_icon.py

Writes icon.png (light ribbon) and icon.dark.png (dark ribbon), 96 x 96 px,
transparent, in the colours from flylow_ui.palette.ICON_COLORS.
"""
from __future__ import print_function

import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
from flylow_ui import palette  # noqa: E402

SIZE = 96
SCALE = 4
STROKE = 6
FOLDER = os.path.join(HERE, "..", "FlyLowBeTools.tab", "Modify.panel",
                      "FreeEndJoin.pushbutton")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def draw(color):
    s = SCALE
    img = Image.new("RGBA", (SIZE * s, SIZE * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * s

    def line(points):
        d.line([(x * s, y * s) for x, y in points], fill=color, width=w,
               joint="curve")

    # L of walls in plan: vertical wall on the left, horizontal wall
    # running right from its foot. Outer and inner faces.
    line([(12, 8), (12, 86), (60, 86)])
    line([(30, 8), (30, 66), (60, 66)])
    line([(12, 8), (30, 8)])           # top end (closed)
    line([(60, 66), (60, 86)])         # free end of the horizontal wall
    # disallow-join break: a gap, then a short bar
    line([(74, 60), (74, 92)])
    # two-way arrow above the free end: the flip
    line([(52, 40), (88, 40)])
    line([(60, 32), (52, 40), (60, 48)])
    line([(80, 32), (88, 40), (80, 48)])
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for name, hex_color in palette.ICON_COLORS.items():
        path = os.path.join(FOLDER, name)
        draw(_rgba(hex_color)).save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
