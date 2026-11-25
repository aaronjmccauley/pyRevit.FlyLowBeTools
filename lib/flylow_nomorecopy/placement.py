# -*- coding: utf-8 -*-
"""Where the rename box opens. Pure Python.

The box opens at the mouse, so it appears where you right-clicked
Duplicate and your eyes are already there. Everything is in physical
screen pixels (what Win32 reports), so DPI scaling and monitors with
different scaling never mix units.
"""

# Gap between the pointer and the box, in device-independent pixels;
# scaled by the monitor's DPI before use.
OFFSET_DIP = 12


def place(anchor, size, work, offset):
    """Top-left corner for a box of `size` (w, h) near `anchor` (x, y),
    kept inside the monitor's working area `work` (left, top, right,
    bottom; taskbar excluded).

    The box sits below-right of the pointer, flips to the left or above
    when there's no room, and is clamped so no part is off-screen. A box
    bigger than the work area keeps its top-left corner visible.
    """
    ax, ay = anchor
    w, h = size
    left, top, right, bottom = work
    x = ax + offset
    y = ay + offset
    if x + w > right:
        x = ax - offset - w
    if y + h > bottom:
        y = ay - offset - h
    x = max(left, min(x, right - w))
    y = max(top, min(y, bottom - h))
    return int(round(x)), int(round(y))


def scaled_offset(dpi_scale):
    """OFFSET_DIP in physical pixels (1.5 at 144 dpi gives 18)."""
    try:
        scale = float(dpi_scale)
    except (TypeError, ValueError):
        scale = 1.0
    if scale <= 0:
        scale = 1.0
    return int(round(OFFSET_DIP * scale))


def centre_on(owner, size):
    """Top-left corner that centres a box of `size` on the `owner`
    window's rect (left, top, right, bottom)."""
    left, top, right, bottom = owner
    w, h = size
    return (int(round(left + (right - left - w) / 2.0)),
            int(round(top + (bottom - top - h) / 2.0)))
