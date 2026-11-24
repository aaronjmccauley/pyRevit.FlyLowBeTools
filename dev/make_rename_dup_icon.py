"""Generate the Rename&Dup ribbon icons: two overlapping sheets, the front
one with a text cursor. Monochrome magenta line art (docs/ui-standards.md).

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_rename_dup_icon.py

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
STROKE = 6        # px at final size; even weight across the set
FOLD = 14         # folded corner size
TARGET = os.path.join(HERE, "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Views.panel",
                      "RenameDup.pushbutton")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _sheet(d, x0, y0, x1, y1, color, w, s):
    """Outline of a sheet with a folded top-right corner."""
    f = FOLD * s
    pts = [(x0, y0), (x1 - f, y0), (x1, y0 + f), (x1, y1), (x0, y1), (x0, y0)]
    d.line(pts, fill=color, width=w, joint="curve")
    d.line([(x1 - f, y0), (x1 - f, y0 + f), (x1, y0 + f)], fill=color,
           width=w, joint="curve")


def draw(color):
    s = SCALE
    big = SIZE * s
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * s
    # Back sheet: only the parts not hidden by the front sheet.
    bx0, by0, bx1, by1 = 10 * s, 6 * s, 56 * s, 64 * s
    fx0, fy0, fx1, fy1 = 32 * s, 28 * s, 84 * s, 90 * s
    d.line([(bx0, by1), (bx0, by0), (bx1, by0), (bx1, fy0 - w)],
           fill=color, width=w, joint="curve")
    d.line([(bx0, by1), (fx0 - w, by1)], fill=color, width=w)
    # Front sheet, cleared behind so lines don't cross it.
    d.rectangle((fx0, fy0, fx1, fy1), fill=(0, 0, 0, 0))
    _sheet(d, fx0, fy0, fx1, fy1, color, w, s)
    # Text cursor (I-beam) and a text line on the front sheet.
    cx = 50 * s
    d.line([(cx, 46 * s), (cx, 74 * s)], fill=color, width=w)
    d.line([(cx - 6 * s, 46 * s), (cx + 6 * s, 46 * s)], fill=color, width=w)
    d.line([(cx - 6 * s, 74 * s), (cx + 6 * s, 74 * s)], fill=color, width=w)
    d.line([(cx + 10 * s, 66 * s), (74 * s, 66 * s)], fill=color, width=w)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for name, hex_color in palette.ICON_COLORS.items():
        path = os.path.join(TARGET, name)
        draw(_rgba(hex_color)).save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
