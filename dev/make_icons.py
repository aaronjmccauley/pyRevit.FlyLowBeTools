"""Generate the Schedule Editor ribbon icons: a 4 x 3 cell grid.

Run with CPython 3 and Pillow (off firm machines):
    python3 dev/make_icons.py

Writes icon.png (light ribbon) and icon.dark.png (dark ribbon) at 96 x 96 px
into every pushbutton folder listed in TARGETS. pyRevit scales them down for
the ribbon, so drawing large keeps them crisp on high-DPI screens.
"""
from __future__ import print_function

import os

from PIL import Image, ImageDraw

SIZE = 96          # final icon size in px
SCALE = 4          # supersampling factor for smooth edges
COLS, ROWS = 4, 3
CELL = 20          # cell size in final px -> grid is 80 x 60
STROKE = 4         # line width in final px
RADIUS = 7         # outer corner radius in final px
EDITED_CELL = (1, 2)  # (col, row) of the highlighted "edited" cell

THEMES = {
    "icon.png": {
        "line": (60, 70, 80, 255),
        "fill": (255, 255, 255, 255),
        "header": (59, 130, 196, 255),
        "accent": (242, 163, 58, 255),
    },
    "icon.dark.png": {
        "line": (214, 219, 224, 255),
        "fill": (58, 63, 69, 255),
        "header": (96, 160, 224, 255),
        "accent": (242, 163, 58, 255),
    },
}

HERE = os.path.dirname(os.path.abspath(__file__))
TARGETS = [os.path.join(HERE, "..", "ScheduleEditor.extension",
                       "ScheduleEditor.tab", "Schedules.panel",
                       "Schedule Editor.pushbutton")]


def draw_icon(colors):
    """Return a SIZE x SIZE RGBA image of the grid in the given colours."""
    s = SCALE
    big = SIZE * s
    width, height = COLS * CELL * s, ROWS * CELL * s
    x0 = (big - width) // 2
    y0 = (big - height) // 2
    x1, y1 = x0 + width, y0 + height
    box = (x0, y0, x1, y1)

    # Cell fills, clipped to the rounded outline by a mask.
    fills = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fills)
    fd.rectangle(box, fill=colors["fill"])
    fd.rectangle((x0, y0, x1, y0 + CELL * s), fill=colors["header"])
    ec, er = EDITED_CELL
    fd.rectangle((x0 + ec * CELL * s, y0 + er * CELL * s,
                  x0 + (ec + 1) * CELL * s, y0 + (er + 1) * CELL * s),
                 fill=colors["accent"])
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=RADIUS * s, fill=255)
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    img.paste(fills, (0, 0), mask)

    # Grid lines, then the outline on top.
    d = ImageDraw.Draw(img)
    w = STROKE * s
    for c in range(1, COLS):
        x = x0 + c * CELL * s
        d.line((x, y0, x, y1), fill=colors["line"], width=w // 2)
    for r in range(1, ROWS):
        y = y0 + r * CELL * s
        d.line((x0, y, x1, y), fill=colors["line"], width=w // 2)
    d.rounded_rectangle(box, radius=RADIUS * s, outline=colors["line"],
                        width=w)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    """Write both icon variants into every target folder."""
    for folder in TARGETS:
        if not os.path.isdir(folder):
            os.makedirs(folder)
        for name, colors in THEMES.items():
            path = os.path.join(folder, name)
            draw_icon(colors).save(path)
            print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
