# -*- coding: utf-8 -*-
"""Free End Join: Revit side. IronPython only.

Reads each wall end's join state and flips it with WallUtils:
  * WallUtils.IsWallJoinAllowedAtEnd(wall, end)
  * WallUtils.DisallowWallJoinAtEnd / AllowWallJoinAtEnd(wall, end)
  * LocationCurve.get_ElementsAtJoin(end): the elements joined at that
    end. When the end is joined the list holds the wall itself too, so
    the wall is filtered out.
end is 0 for the start of the wall's location curve and 1 for its end.
See docs/capabilities/revit-walls.md.
"""
from Autodesk.Revit.DB import (
    CheckoutStatus, ElementId, LocationCurve, Transaction, Wall, WallUtils,
    WorksharingUtils,
)
from Autodesk.Revit.UI.Selection import ISelectionFilter

from flylow_freeends import plan as P


def id_int(eid):
    try:
        return eid.Value          # Revit 2024+
    except AttributeError:
        return eid.IntegerValue


def skip_reason(doc, wall):
    """Why this wall can't be changed, or None."""
    if wall.GroupId != ElementId.InvalidElementId:
        return P.SKIP_GROUP
    if wall.IsStackedWallMember:
        return P.SKIP_STACKED_MEMBER
    if not isinstance(wall.Location, LocationCurve):
        return P.SKIP_NO_CURVE
    if doc.IsWorkshared:
        status = WorksharingUtils.GetCheckoutStatus(doc, wall.Id)
        if status == CheckoutStatus.OwnedByOtherUser:
            return P.SKIP_OWNED
    return None


def read_ends(wall):
    """Both ends of a wall as plan.End objects."""
    loc = wall.Location
    me = id_int(wall.Id)
    ends = []
    for end in (0, 1):
        try:
            joined = loc.get_ElementsAtJoin(end)
        except Exception:
            joined = []
        others = [e for e in joined
                  if e is not None and id_int(e.Id) != me]
        ends.append(P.End(me, end,
                          WallUtils.IsWallJoinAllowedAtEnd(wall, end),
                          bool(others)))
    return ends


def walls_only(elements):
    return [e for e in elements if isinstance(e, Wall)]


def flip(doc, walls):
    """Flip the free ends of these walls in one transaction (one undo).

    Returns a plan.Result. Raises on an API problem, after rolling back.
    """
    skipped = {}
    by_id = {}
    ends = []
    for wall in walls:
        reason = skip_reason(doc, wall)
        if reason:
            skipped[reason] = skipped.get(reason, 0) + 1
            continue
        by_id[id_int(wall.Id)] = wall
        ends.extend(read_ends(wall))

    action, todo = P.plan(ends)
    result = P.Result(action, todo, len(by_id), skipped)
    if not todo:
        return result

    t = Transaction(doc, P.undo_name(action))
    t.Start()
    try:
        for e in todo:
            wall = by_id[e.wall]
            if action == P.DISALLOW:
                WallUtils.DisallowWallJoinAtEnd(wall, e.end)
            else:
                WallUtils.AllowWallJoinAtEnd(wall, e.end)
        t.Commit()
    except Exception:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        raise
    return result


class WallFilter(ISelectionFilter):
    """Only walls can be picked (a click on a grouped wall picks the
    group, which this refuses)."""

    def AllowElement(self, element):
        return isinstance(element, Wall)

    def AllowReference(self, reference, point):
        return False
