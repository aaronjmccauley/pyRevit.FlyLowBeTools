"""Generate the ColorSchemeCopy ribbon icons: a three-swatch colour legend
copied, by an arrow, onto a second legend. Monochrome magenta line art
(docs/ui-standards.md); the left legend's swatches are filled so the
picture reads as "this legend to that one" at 16 px.

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_color_scheme_copy_icon.py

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
STROKE = 6        # px at final size; even weight across the set
FOLDER = os.path.join(HERE, "..", "FlyLowBeTools.tab", "Areas.panel",
                      "ColorSchemeCopy.pushbutton")
ROWS = (11, 40, 69)     # top of each swatch
SWATCH = 16


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _box(d, color, w, s, x, y, fill):
    h = w // 2
    box = (x * s - h, y * s - h, (x + SWATCH) * s + h, (y + SWATCH) * s + h)
    d.rectangle(box, outline=color, width=w, fill=color if fill else None)


def draw(color):
    s = SCALE
    img = Image.new("RGBA", (SIZE * s, SIZE * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * s
    for y in ROWS:
        _box(d, color, w, s, 11, y, True)
        _box(d, color, w, s, 69, y, False)
    # arrow, left to right, across the middle
    d.line([(38 * s, 48 * s), (56 * s, 48 * s)], fill=color, width=w)
    d.line([(49 * s, 40 * s), (57 * s, 48 * s), (49 * s, 56 * s)],
           fill=color, width=w, joint="curve")
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for name, hex_color in palette.ICON_COLORS.items():
        path = os.path.join(FOLDER, name)
        draw(_rgba(hex_color)).save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
