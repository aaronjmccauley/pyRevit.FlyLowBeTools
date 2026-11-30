# -*- coding: utf-8 -*-
"""Where the rename box opens. Pure Python.

The box opens centred on the Project Browser, like Revit's own Sheet
Title and Rename boxes, so it lands where your eyes already are and in
the same place every time. If the Project Browser is closed or can't be
found it opens centred on Revit. Everything is in physical screen pixels
(what Win32 reports), so DPI scaling never mixes units.
"""

# Windows smaller than this (either side, physical px) are never taken
# for the Project Browser: collapsed or auto-hidden panes report a
# sliver.
MIN_PANE_SIDE = 40


def _norm(text):
    return u" ".join(u"{0}".format(text or u"").split()).lower()


def title_matches(window_text, pane_title):
    """True if a window's text is the pane's title. Revit may add the
    model name ("Project Browser - Tower.rvt"), so a title followed by
    " - " also counts."""
    text, title = _norm(window_text), _norm(pane_title)
    if not text or not title:
        return False
    return text == title or text.startswith(title + u" - ")


def pick_pane(windows, pane_title):
    """The Project Browser's rect (left, top, right, bottom) from
    `windows`, a list of (text, rect, visible) entries, or None.

    Only visible windows with the pane's title and a real size count.
    The largest one wins: the pane's outer frame (title bar included) is
    what Revit centres its own boxes on, and it encloses any inner window
    that carries the same title.
    """
    best, best_area = None, 0
    for text, rect, visible in windows:
        if not visible or rect is None or not title_matches(text,
                                                            pane_title):
            continue
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        if w < MIN_PANE_SIDE or h < MIN_PANE_SIDE:
            continue
        if w * h > best_area:
            best, best_area = tuple(rect), w * h
    return best


def centre_on(owner, size):
    """Top-left corner that centres a box of `size` (w, h) on the
    `owner` rect (left, top, right, bottom)."""
    left, top, right, bottom = owner
    w, h = size
    return (int(round(left + (right - left - w) / 2.0)),
            int(round(top + (bottom - top - h) / 2.0)))


def centre_point(rect):
    """(x, y) centre of a rect, to find which monitor it is on."""
    return ((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)


def fit(pos, size, work):
    """Clamp a top-left corner so a box of `size` stays inside the
    monitor's working area `work` (taskbar excluded). A box bigger than
    the area keeps its top-left corner visible."""
    x, y = pos
    w, h = size
    left, top, right, bottom = work
    x = max(left, min(x, right - w))
    y = max(top, min(y, bottom - h))
    return int(x), int(y)


def place(owner, size, work):
    """Top-left corner for the box: centred on `owner` (the Project
    Browser or Revit), kept on that monitor when `work` is known."""
    pos = centre_on(owner, size)
    if work is None:
        return pos
    return fit(pos, size, work)
