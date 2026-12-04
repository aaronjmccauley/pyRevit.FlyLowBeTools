"""Generate the Tab Layouts ribbon icons. Monochrome magenta line art
(docs/ui-standards.md).

- Tab Layouts (pulldown): a window with two tabs on top, split into two
  tiled panes.
- Save Layout: a smaller tiled window with an arrow down into a tray.
- Load Layout: the same window with an arrow up out of the tray.

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_tab_layouts_icons.py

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
PULLDOWN = os.path.join(HERE, "..", "FlyLowBeTools.tab", "Tabs.panel",
                        "Tab Layouts.pulldown")


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _rect(d, color, w, s, box):
    x1, y1, x2, y2 = box
    d.rectangle((x1 * s, y1 * s, x2 * s, y2 * s), outline=color, width=w)


def _line(d, color, w, s, points):
    d.line([(x * s, y * s) for x, y in points], fill=color, width=w,
           joint="curve")


def _window(d, color, w, s, x1, y1, x2, y2):
    """Window with two tabs on top and a split down the middle."""
    tab = (y2 - y1) // 5
    top = y1 + tab
    _rect(d, color, w, s, (x1, top, x2, y2))
    # two tabs: the first filled (active), the second outlined
    width = (x2 - x1) // 3
    d.rectangle((x1 * s, y1 * s, (x1 + width) * s, top * s), fill=color)
    _rect(d, color, w, s, (x1 + width + 6, y1 + 2, x1 + 2 * width + 6, top))
    mid = (x1 + x2) // 2
    _line(d, color, w, s, [(mid, top), (mid, y2)])


def _arrow(d, color, w, s, x, y_from, y_to):
    _line(d, color, w, s, [(x, y_from), (x, y_to)])
    head = 8 if y_to > y_from else -8
    _line(d, color, w, s, [(x - 8, y_to - head), (x, y_to),
                           (x + 8, y_to - head)])


def _tray(d, color, w, s):
    _line(d, color, w, s, [(14, 70), (14, 86), (82, 86), (82, 70)])


def draw(color, kind):
    s = SCALE
    img = Image.new("RGBA", (SIZE * s, SIZE * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = STROKE * s
    if kind == "pulldown":
        _window(d, color, w, s, 10, 14, 86, 82)
    else:
        _window(d, color, w, s, 10, 8, 58, 56)
        _tray(d, color, w, s)
        if kind == "save":
            _arrow(d, color, w, s, 72, 20, 74)
        else:
            _arrow(d, color, w, s, 72, 74, 20)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    targets = [("pulldown", PULLDOWN),
               ("save", os.path.join(PULLDOWN, "Save Layout.pushbutton")),
               ("load", os.path.join(PULLDOWN, "Load Layout.pushbutton"))]
    for kind, folder in targets:
        for name, hex_color in palette.ICON_COLORS.items():
            path = os.path.join(folder, name)
            draw(_rgba(hex_color), kind).save(path)
            print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
