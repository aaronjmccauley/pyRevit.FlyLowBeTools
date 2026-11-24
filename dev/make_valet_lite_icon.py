"""Generate the Valet Lite ribbon icons: a bow tie (a valet's). Monochrome
magenta line art (docs/ui-standards.md).

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_valet_lite_icon.py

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
TARGET = os.path.join(HERE, "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Library.panel",
                      "ValetLite.pushbutton")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _p(x, y):
    return (x * SCALE, y * SCALE)


def draw(color):
    big = SIZE * SCALE
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * SCALE

    # Wings: flared outer edge with a slight pinch, meeting the knot.
    left = [_p(39, 41), _p(9, 22), _p(16, 48), _p(9, 74), _p(39, 55)]
    right = [(big - x, y) for x, y in left]
    for wing in (left, right):
        d.line(wing + [wing[0]], fill=color, width=w, joint="curve")
        for x, y in (wing[0], wing[1], wing[3], wing[4]):
            r = w // 2
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)
    # Knot, cleared first so the wing ends don't show through.
    knot = (_p(39, 37)[0], _p(39, 37)[1], _p(57, 59)[0], _p(57, 59)[1])
    d.rounded_rectangle(knot, radius=5 * SCALE, fill=(0, 0, 0, 0))
    d.rounded_rectangle(knot, radius=5 * SCALE, outline=color, width=w)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for name, hex_color in palette.ICON_COLORS.items():
        path = os.path.join(TARGET, name)
        draw(_rgba(hex_color)).save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
