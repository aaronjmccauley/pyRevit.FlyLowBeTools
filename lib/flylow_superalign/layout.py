# -*- coding: utf-8 -*-
"""Where each box goes: align and distribute maths. Pure Python.

Every element is reduced to a Box in the view's own 2D frame: u runs to
the right of the screen, v runs up. revit.py does the measuring and the
moving; this module only works out how far each box moves, so it can be
tested without Revit.

Rules (Illustrator-style, see docs/super-align.md):
- Align to the selection: Left goes to the leftmost left edge, Right to the
  rightmost right edge, Top to the highest top, Bottom to the lowest
  bottom, Center and Middle to the centre of the whole selection's box.
- Align to a key object: everything lines up with the key's edge; the key
  stays put.
- Align to a line: everything lines up with a given coordinate.
- Distribute with equal gaps: the two outer boxes stay put and the ones
  between are spaced so every gap is the same.
- Distribute with a fixed gap: the first box (leftmost, or topmost) stays
  put, or the key object when there is one, and the rest are laid out
  from it with that gap between edges.
"""

EDGES = ("left", "center", "right", "top", "middle", "bottom")
AXES = ("x", "y")
TOLERANCE = 1e-6      # feet; smaller moves are treated as already lined up


class LayoutError(Exception):
    """Raised when the selection can't be laid out as asked; the message
    is shown to the user as it is."""


class Box(object):
    """An element's extents in the view: left, right, bottom, top."""

    __slots__ = ("key", "left", "right", "bottom", "top")

    def __init__(self, key, left, right, bottom, top):
        self.key = key
        self.left = float(min(left, right))
        self.right = float(max(left, right))
        self.bottom = float(min(bottom, top))
        self.top = float(max(bottom, top))

    @property
    def center(self):
        return (self.left + self.right) / 2.0

    @property
    def middle(self):
        return (self.bottom + self.top) / 2.0

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.top - self.bottom

    def __repr__(self):
        return "Box(%r, %g, %g, %g, %g)" % (
            self.key, self.left, self.right, self.bottom, self.top)


def axis_of(edge):
    """'x' for Left, Center and Right; 'y' for Top, Middle and Bottom."""
    if edge in ("left", "center", "right"):
        return "x"
    if edge in ("top", "middle", "bottom"):
        return "y"
    raise ValueError("unknown edge: %r" % (edge,))


def edge_value(box, edge):
    return getattr(box, edge)


def from_points(key, points):
    """Box around (u, v) points, or None when there are none."""
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    if not us:
        return None
    return Box(key, min(us), max(us), min(vs), max(vs))


def union(boxes):
    """One box around every box (key None)."""
    boxes = list(boxes)
    if not boxes:
        return None
    return Box(None, min(b.left for b in boxes), max(b.right for b in boxes),
               min(b.bottom for b in boxes), max(b.top for b in boxes))


def selection_target(boxes, edge):
    """Where the selection lines up for this edge."""
    return edge_value(union(boxes), edge)


def _move(box, axis, delta):
    if axis == "x":
        return (box.key, delta, 0.0)
    return (box.key, 0.0, delta)


def align_moves(boxes, edge, target=None, key=None):
    """[(key, du, dv)] that line every box up on `edge`.

    target: a coordinate to line up with (a picked line). key: the key
    object's key; everything lines up with that box's edge and it stays
    put. Neither: the selection's own extreme (or centre). Boxes already
    in place are left out.
    """
    boxes = list(boxes)
    axis = axis_of(edge)
    if key is not None:
        keyed = [b for b in boxes if b.key == key]
        if not keyed:
            raise LayoutError(u"The key object isn't in the selection.")
        target = edge_value(keyed[0], edge)
    elif target is None:
        if not boxes:
            return []
        target = selection_target(boxes, edge)
    moves = []
    for box in boxes:
        if key is not None and box.key == key:
            continue
        delta = target - edge_value(box, edge)
        if abs(delta) > TOLERANCE:
            moves.append(_move(box, axis, delta))
    return moves


def _ordered(boxes, axis):
    """Left to right, or top to bottom, by centre (key breaks ties so the
    order is stable)."""
    if axis == "x":
        return sorted(boxes, key=lambda b: (b.center, b.left, str(b.key)))
    return sorted(boxes, key=lambda b: (-b.middle, -b.top, str(b.key)))


def _near(box, axis):
    """The edge a run starts from: left, or top."""
    return box.left if axis == "x" else box.top


def _size(box, axis):
    return box.width if axis == "x" else box.height


def _place(box, axis, near):
    """Move so the box's near edge (left, or top) lands on `near`."""
    if axis == "x":
        return near - box.left
    return near - box.top


def distribute_moves(boxes, axis, gap=None, key=None):
    """[(key, du, dv)] that space the boxes along `axis` ('x' or 'y').

    gap None: equal gaps, the outer two boxes stay put (needs 3 or more).
    gap a number (feet, already scaled for paper size): that gap between
    edges, laid out from the key object or else the first box (needs 2 or
    more). A negative gap overlaps the boxes, as Illustrator allows.
    """
    if axis not in AXES:
        raise ValueError("unknown axis: %r" % (axis,))
    boxes = list(boxes)
    sign = 1.0 if axis == "x" else -1.0    # top to bottom runs down
    order = _ordered(boxes, axis)
    targets = {}
    if gap is None:
        if len(order) < 3:
            raise LayoutError(u"Select three or more elements to space "
                              u"them equally.")
        first, last = order[0], order[-1]
        far = last.right if axis == "x" else last.bottom
        span = abs(far - _near(first, axis))
        sizes = sum(_size(b, axis) for b in order)
        step = (span - sizes) / float(len(order) - 1)
        near = _near(first, axis)
        for box in order:
            targets[box.key] = near
            near += sign * (_size(box, axis) + step)
    else:
        if len(order) < 2:
            raise LayoutError(u"Select two or more elements to space "
                              u"them.")
        gap = float(gap)
        if key is not None:
            index = [i for i, b in enumerate(order) if b.key == key]
            if not index:
                raise LayoutError(u"The key object isn't in the selection.")
            index = index[0]
        else:
            index = 0
        anchor = order[index]
        targets[anchor.key] = _near(anchor, axis)
        near = _near(anchor, axis) + sign * (_size(anchor, axis) + gap)
        for box in order[index + 1:]:
            targets[box.key] = near
            near += sign * (_size(box, axis) + gap)
        far = _near(anchor, axis)            # the anchor's near edge
        for box in reversed(order[:index]):
            near = far - sign * (gap + _size(box, axis))
            targets[box.key] = near
            far = near
    moves = []
    for box in order:
        delta = _place(box, axis, targets[box.key])
        if abs(delta) > TOLERANCE:
            moves.append(_move(box, axis, delta))
    return moves


def model_gap(typed, view_scale, paper):
    """The gap in model feet. Tags, text and other annotations are sized
    on paper, so a typed paper gap is multiplied by the view's scale
    (1 on a sheet)."""
    typed = float(typed)
    if paper:
        return typed * max(int(view_scale or 1), 1)
    return typed
