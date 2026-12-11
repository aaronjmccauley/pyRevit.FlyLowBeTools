# -*- coding: utf-8 -*-
"""Free End Join: which ends to flip, and the words for what happened.

Pure Python (2/3), no Revit imports, so pytest runs it under CPython.

A free end is a wall end not joined to any other wall. An end whose join
is disallowed is never joined, so it always counts as free. The rule for
a batch of walls (a selection, or one clicked wall):

* if any free end still allows join, disallow join on every free end
  that allows it;
* otherwise allow join on every free end that is disallowed.
"""
from flylow_freeends import APP_NAME

DISALLOW = "disallow"
ALLOW = "allow"

# Why a wall was left alone. Keys are used in Result.skipped.
SKIP_GROUP = "group"
SKIP_OWNED = "owned"
SKIP_NO_CURVE = "no_curve"
SKIP_STACKED_MEMBER = "stacked_member"

_SKIP_WORDS = {
    SKIP_GROUP: (u"wall in a group", u"walls in groups"),
    SKIP_OWNED: (u"wall someone else is editing",
                 u"walls someone else is editing"),
    SKIP_NO_CURVE: (u"wall with no location line",
                    u"walls with no location line"),
    SKIP_STACKED_MEMBER: (u"stacked wall part (pick the stacked wall)",
                          u"stacked wall parts (pick the stacked wall)"),
}
_SKIP_ORDER = (SKIP_GROUP, SKIP_OWNED, SKIP_STACKED_MEMBER, SKIP_NO_CURVE)


class End(object):
    """One end of one wall: end is 0 (start) or 1 (end of its curve)."""

    __slots__ = ("wall", "end", "allowed", "joined")

    def __init__(self, wall, end, allowed, joined):
        self.wall = wall
        self.end = end
        self.allowed = bool(allowed)
        self.joined = bool(joined)

    @property
    def free(self):
        return not self.joined

    def __repr__(self):
        return "End(%r, %d, allowed=%s, joined=%s)" % (
            self.wall, self.end, self.allowed, self.joined)


def choose_action(ends):
    """DISALLOW, ALLOW, or None when there's no free end."""
    free = [e for e in ends if e.free]
    if not free:
        return None
    if any(e.allowed for e in free):
        return DISALLOW
    return ALLOW


def targets(ends, action):
    """The ends to change for the action."""
    if action == DISALLOW:
        return [e for e in ends if e.free and e.allowed]
    if action == ALLOW:
        return [e for e in ends if e.free and not e.allowed]
    return []


class Result(object):
    """What one run did, for the status line or balloon."""

    def __init__(self, action=None, changed=None, walls=0, skipped=None):
        self.action = action
        self.changed = list(changed or [])   # End objects changed
        self.walls = walls                   # walls looked at (not skipped)
        self.skipped = dict(skipped or {})   # reason -> count

    @property
    def ends_changed(self):
        return len(self.changed)

    @property
    def walls_changed(self):
        return len(set(e.wall for e in self.changed))


def plan(ends):
    """(action, ends to change) for the ends of a batch of walls."""
    action = choose_action(ends)
    return action, targets(ends, action)


def _n(count, one, many):
    return u"%d %s" % (count, one if count == 1 else many)


def skipped_text(skipped):
    parts = []
    for key in _SKIP_ORDER:
        count = skipped.get(key, 0)
        if count:
            one, many = _SKIP_WORDS[key]
            parts.append(_n(count, one, many))
    if not parts:
        return u""
    return u"Skipped " + u", ".join(parts) + u"."


def result_text(result):
    """One or two plain sentences on what happened."""
    if result.action is None:
        if result.walls:
            main = (u"No free ends: every end is joined to another wall. "
                    u"Nothing changed.")
        else:
            main = u"No walls to change."
    else:
        verb = (u"Disallowed join" if result.action == DISALLOW
                else u"Allowed join")
        main = u"%s on %s of %s." % (
            verb, _n(result.ends_changed, u"free end", u"free ends"),
            _n(result.walls_changed, u"wall", u"walls"))
    skip = skipped_text(result.skipped)
    return main + (u" " + skip if skip else u"")


def pick_prompt(last=None):
    """Status bar prompt for the click-a-wall loop."""
    ask = u"Click a wall to flip join on its free ends, or press Esc to finish."
    if last is None:
        return APP_NAME + u": " + ask
    return APP_NAME + u": " + result_text(last) + u" " + \
        u"Click the next wall, or press Esc to finish."


def undo_name(action):
    """Transaction name: what Ctrl+Z will say it undoes."""
    if action == ALLOW:
        return APP_NAME + u": Allow Join"
    return APP_NAME + u": Disallow Join"
