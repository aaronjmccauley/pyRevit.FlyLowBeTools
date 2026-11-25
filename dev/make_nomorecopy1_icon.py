"""Generate the NoMoreCopy1 ribbon icons: twin sheets, each with its own
letter (A and B), because each copy deserves its own name. The off state
adds a slash. Monochrome magenta line art (docs/ui-standards.md).

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_nomorecopy1_icon.py

Writes, 96 x 96 px, transparent, in flylow_ui.palette.MAGENTA:
    on.png / on.dark.png     toggle on (light / dark ribbon)
    off.png / off.dark.png   toggle off
    icon.png / icon.dark.png the on state, which pyRevit shows before the
                             button sets its own icon at startup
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
FOLD = 10         # folded corner size
TARGET = os.path.join(HERE, "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Views.panel",
                      "NoMoreCopy1.smartbutton")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _line(d, color, *pts):
    s = SCALE
    d.line([(x * s, y * s) for x, y in pts], fill=color, width=STROKE * s,
           joint="curve")


def _sheet(d, color, x0, y0, x1, y1):
    """Sheet with a folded top-right corner. The outline starts halfway
    down the left edge, so every corner is a rounded joint (including the
    top-left one)."""
    f = FOLD
    mid = (y0 + y1) / 2.0
    _line(d, color, (x0, mid), (x0, y0), (x1 - f, y0), (x1, y0 + f),
          (x1, y1), (x0, y1), (x0, mid))
    _line(d, color, (x1 - f, y0), (x1 - f, y0 + f), (x1, y0 + f))


def draw(color, on):
    s = SCALE
    img = Image.new("RGBA", (SIZE * s, SIZE * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * s
    _sheet(d, color, 6, 14, 44, 82)
    _sheet(d, color, 52, 14, 90, 82)
    # A
    _line(d, color, (16, 68), (25, 36), (34, 68))
    _line(d, color, (19, 57), (31, 57))
    # B
    _line(d, color, (62, 68), (62, 36))
    _line(d, color, (62, 36), (70, 36))
    _line(d, color, (62, 51), (71, 51))
    _line(d, color, (62, 68), (71, 68))
    # Bowls: the box grows by half a stroke so the arc's stroke is centred
    # on the same path as the straight lines it joins.
    h = STROKE / 2.0
    d.arc([(62.5 - h) * s, (36 - h) * s, (77.5 + h) * s, (51 + h) * s],
          270, 90, fill=color, width=w)
    d.arc([(62.5 - h) * s, (51 - h) * s, (79.5 + h) * s, (68 + h) * s],
          270, 90, fill=color, width=w)
    if not on:
        # Clear a gap behind the slash so it reads at 16 px.
        d.line([(8 * s, 88 * s), (88 * s, 8 * s)], fill=(0, 0, 0, 0),
               width=w * 3)
        _line(d, color, (10, 86), (86, 10))
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def files():
    """{file name: (hex colour, on)} for every icon the button uses."""
    out = {}
    for theme, suffix in (("light", ".png"), ("dark", ".dark.png")):
        color = palette.MAGENTA[theme]
        out["on" + suffix] = (color, True)
        out["off" + suffix] = (color, False)
        out["icon" + suffix] = (color, True)
    return out


def main(target=TARGET):
    for name, (hex_color, on) in sorted(files().items()):
        path = os.path.join(target, name)
        draw(_rgba(hex_color), on).save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else TARGET)
