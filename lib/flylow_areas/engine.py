# -*- coding: utf-8 -*-
"""Area Boundaries engine: Revit side. IronPython only.

For each space (a click, or a circuit in place-all):
1. In a throwaway transaction, take the room already in the space (same
   level and phase) or place a temporary one in the area plan's phase,
   and read its Finish boundary: each edge sits on the face of the wall
   that looks into the room, and names the wall (or link) behind it.
2. Roll that back. Convert the edges to flylow_areas.geometry segments,
   push each one out by the rule for its wall, and re-close the corners.
3. Cut out any stretch already drawn as an area boundary line, draw the
   rest, place an area unless the space already has one, and stamp the
   chosen parameter values on it.

The caller wraps a whole run in one TransactionGroup, so it is one undo.
"""
import clr

from Autodesk.Revit.DB import (
    Arc, BuiltInCategory, BuiltInParameter, CheckoutStatus, ElementId,
    FailureProcessingResult, FailureSeverity, FilteredElementCollector,
    IFailuresPreprocessor, Line, RevitLinkInstance, SketchPlane,
    SpatialElementBoundaryLocation, SpatialElementBoundaryOptions,
    SpecTypeId, StorageType, Transaction, TransactionStatus, UnitFormatUtils,
    UV, ViewPlan, Wall, WallFunction, WorksharingUtils, XYZ,
)
import System

from flylow_areas import APP_NAME, geometry as G, rules as R

# Parameters never offered in the window: set elsewhere or risky to stamp.
SKIP_PARAMS = ("AREA_TYPE", "ELEM_PARTITION_PARAM", "AREA_SCHEME_ID")


class _Quiet(IFailuresPreprocessor):
    """Dismiss warnings (no pop-ups mid-run); record errors, which roll the
    transaction back."""

    def __init__(self):
        self.errors = []

    def PreprocessFailures(self, accessor):
        has_error = False
        for failure in accessor.GetFailureMessages():
            if failure.GetSeverity() == FailureSeverity.Warning:
                accessor.DeleteWarning(failure)
            else:
                has_error = True
                self.errors.append(failure.GetDescriptionText())
        if has_error:
            return FailureProcessingResult.ProceedWithRollBack
        return FailureProcessingResult.Continue


def transaction(doc, label):
    t = Transaction(doc, u"{0}: {1}".format(APP_NAME, label))
    options = t.GetFailureHandlingOptions()
    quiet = _Quiet()
    options.SetFailuresPreprocessor(quiet)
    options.SetClearAfterRollback(True)
    t.SetFailureHandlingOptions(options)
    return t, quiet


def is_area_plan(view):
    try:
        return (view is not None and not view.IsTemplate
                and view.AreaScheme is not None)
    except Exception:
        return False


def area_plans_on_level(doc, level_id):
    """{scheme id int: (scheme, view)} for the area plans on one level."""
    found = {}
    for view in FilteredElementCollector(doc).OfClass(
            clr.GetClrType(ViewPlan)):
        if not is_area_plan(view) or view.GenLevel is None:
            continue
        if view.GenLevel.Id != level_id:
            continue
        key = _id_int(view.AreaScheme.Id)
        if key not in found:
            found[key] = (view.AreaScheme, view)
    return found


def _id_int(eid):
    try:
        return eid.Value          # Revit 2024+
    except AttributeError:
        return eid.IntegerValue


def view_phase(doc, view):
    pid = view.get_Parameter(BuiltInParameter.VIEW_PHASE).AsElementId()
    return doc.GetElement(pid)


def owner_of(doc, eid):
    try:
        if WorksharingUtils.GetCheckoutStatus(doc, eid) == \
                CheckoutStatus.OwnedByOtherUser:
            return WorksharingUtils.GetWorksharingTooltipInfo(doc, eid).Owner
    except Exception:
        pass
    return None


# ----- area parameter fields ----------------------------------------------------

def _builtin_name(param):
    try:
        bip = param.Definition.BuiltInParameter
        return u"{0}".format(bip)
    except Exception:
        return u""


def _kind(param):
    st = param.StorageType
    if st == StorageType.String:
        return "text"
    if st == StorageType.Double:
        return "number"
    if st == StorageType.Integer:
        try:
            if param.Definition.GetDataType() == SpecTypeId.Boolean.YesNo:
                return "yesno"
        except Exception:
            pass
        return "integer"
    return None


def area_fields(doc, area_view):
    """Writable instance parameters of an area, as window fields.

    Read from an existing area; if the model has none, from a temporary
    one that is rolled back."""
    sample = FilteredElementCollector(doc).OfCategory(
        BuiltInCategory.OST_Areas).WhereElementIsNotElementType()
    area = None
    for element in sample:
        area = element
        break
    if area is not None:
        return _fields_of(area)
    t, _ = transaction(doc, u"read area parameters")
    t.Start()
    try:
        temp = doc.Create.NewArea(area_view, UV(0, 0))
        return _fields_of(temp) if temp is not None else []
    finally:
        t.RollBack()


def _fields_of(area):
    fields = []
    for param in area.Parameters:
        if param.IsReadOnly:
            continue
        if _builtin_name(param) in SKIP_PARAMS:
            continue
        kind = _kind(param)
        if kind is None:
            continue
        name = param.Definition.Name
        fields.append({"key": u"{0}".format(_id_int(param.Id)),
                       "name": name, "kind": kind,
                       "spec": _spec(param)})
    seen, out = set(), []
    for f in sorted(fields, key=lambda f: f["name"].lower()):
        if f["name"] in seen:
            continue        # same name twice (e.g. shared + project)
        seen.add(f["name"])
        out.append(f)
    return out


def _spec(param):
    try:
        return param.Definition.GetDataType()
    except Exception:
        return None


def number_parser(doc, field):
    """parse_number callback for flylow_areas.params, in project units."""
    units = doc.GetUnits()

    def parse(text):
        spec = field.get("spec")
        try:
            ref = clr.Reference[System.Double]()
            if spec is not None and UnitFormatUtils.TryParse(
                    units, spec, text, ref):
                return True, ref.Value
        except Exception:
            pass
        try:
            return True, float(text)
        except ValueError:
            return False, None
    return parse


def _write_params(area, fields, values):
    errors = []
    by_key = dict((f["key"], f) for f in fields)
    for param in area.Parameters:
        key = u"{0}".format(_id_int(param.Id))
        if key not in values or param.IsReadOnly:
            continue
        value = values[key]
        try:
            kind = by_key[key]["kind"]
            if kind in ("integer", "yesno"):
                param.Set(int(value))
            elif kind == "number":
                param.Set(float(value))
            else:
                param.Set(u"{0}".format(value))
        except Exception as err:
            errors.append(u"{0}: {1}".format(param.Definition.Name, err))
    return errors


# ----- curve conversion ---------------------------------------------------------

def to_seg(curve, tag=None):
    """Revit curve -> list of geometry Segs (non-arc curves tessellated)."""
    p0 = curve.GetEndPoint(0)
    p1 = curve.GetEndPoint(1)
    if isinstance(curve, Line):
        return [G.Seg.line((p0.X, p0.Y), (p1.X, p1.Y), tag)]
    if isinstance(curve, Arc) and curve.IsBound:
        c = curve.Center
        return [G.Seg.arc((p0.X, p0.Y), (p1.X, p1.Y), (c.X, c.Y),
                          curve.Normal.Z > 0, tag)]
    pts = list(curve.Tessellate())
    return [G.Seg.line((a.X, a.Y), (b.X, b.Y), tag)
            for a, b in zip(pts[:-1], pts[1:])
            if G.dist((a.X, a.Y), (b.X, b.Y)) > G.TOL]


def to_curve(seg, z):
    p0 = XYZ(seg.p0[0], seg.p0[1], z)
    p1 = XYZ(seg.p1[0], seg.p1[1], z)
    if seg.kind == "line":
        return Line.CreateBound(p0, p1)
    m = G.point_at(seg, 0.5)
    return Arc.Create(p0, p1, XYZ(m[0], m[1], z))


# ----- the run ------------------------------------------------------------------

class Space(object):
    """One space to process: a point, and in place-all its circuit's point
    so the circuit can be found again inside each throwaway transaction."""

    def __init__(self, uv, from_circuit=False):
        self.uv = uv
        self.from_circuit = from_circuit


class Engine(object):

    def __init__(self, doc, area_view, rules, fields, values):
        self.doc = doc
        self.view = area_view
        self.rules = R.clean(rules)
        self.fields = fields
        self.values = values
        self.level = area_view.GenLevel
        self.phase = view_phase(doc, area_view)
        self.min_length = doc.Application.ShortCurveTolerance
        self.counts = {"areas": 0, "lines": 0, "lines_skipped": 0,
                       "areas_existing": 0, "not_enclosed": 0, "failed": 0}
        self.details = []
        self.sketch_plane = None
        self.z = 0.0
        self.rooms = None       # placed rooms, read once
        self.existing = self._existing_lines()

    # -- setup

    def _existing_lines(self):
        segs = []
        lines = FilteredElementCollector(self.doc, self.view.Id).OfCategory(
            BuiltInCategory.OST_AreaSchemeLines).WhereElementIsNotElementType()
        for line in lines:
            try:
                segs.extend(to_seg(line.GeometryCurve))
            except Exception:
                pass
        return segs

    def _ensure_sketch_plane(self):
        if self.sketch_plane is not None:
            return
        t, _ = transaction(self.doc, u"sketch plane")
        t.Start()
        plane = SketchPlane.Create(self.doc, self.level.Id)
        t.Commit()
        self.sketch_plane = plane
        self.z = plane.GetPlane().Origin.Z

    def circuit_spaces(self):
        """Every enclosed space on the level in the plan's phase."""
        topo = self.doc.get_PlanTopology(self.level, self.phase)
        spaces = []
        for circuit in topo.Circuits:
            try:
                spaces.append(Space(circuit.GetPointInside(), True))
            except Exception:
                pass
        return spaces

    # -- step 1: borrow the room engine

    def _probe(self, uv):
        return XYZ(uv.U, uv.V, self.level.ProjectElevation + 1.0)

    def _room_phase_ok(self, room):
        """True when the room sits in the area plan's phase."""
        pid = None
        try:
            pid = room.get_Parameter(BuiltInParameter.ROOM_PHASE).AsElementId()
        except Exception:
            pass
        if pid is None or pid == ElementId.InvalidElementId:
            pid = room.CreatedPhaseId
        if pid is None or pid == ElementId.InvalidElementId:
            return True         # can't tell: trust it
        return pid == self.phase.Id

    def _existing_room(self, uv):
        """A placed room already in this space (same level and phase).

        Its boundary is the one a temporary room would get, and a second
        room in the same space would only be a redundant one."""
        if self.rooms is None:
            self.rooms = []
            for room in FilteredElementCollector(self.doc).OfCategory(
                    BuiltInCategory.OST_Rooms).WhereElementIsNotElementType():
                try:
                    if (room.Area > 0 and room.LevelId == self.level.Id
                            and self._room_phase_ok(room)):
                        self.rooms.append(room)
                except Exception:
                    pass
        probe = self._probe(uv)
        for room in self.rooms:
            try:
                if room.IsPointInRoom(probe):
                    return room
            except Exception:
                pass
        return None

    def _room_at(self, space):
        """A room in the plan's phase that fills the space, or None.

        Uses an existing room if there is one; otherwise places a temporary
        one (the caller's transaction is rolled back afterwards)."""
        doc = self.doc
        room = self._existing_room(space.uv)
        if room is not None:
            return room
        if space.from_circuit:
            room = self._room_in_circuit(space.uv)
            if room is not None:
                return room
        room = doc.Create.NewRoom(self.level, space.uv)
        if room is not None and self._room_phase_ok(room):
            return room
        # NewRoom(level, point) picked another phase: find the circuit in
        # the plan's phase that holds the point instead.
        if room is not None:
            doc.Delete(room.Id)
        probe = self._probe(space.uv)
        topo = doc.get_PlanTopology(self.level, self.phase)
        for circuit in list(topo.Circuits):
            try:
                candidate = doc.Create.NewRoom(
                    doc.Create.NewRoom(self.phase), circuit)
            except Exception:
                continue
            if candidate is None:
                continue
            if candidate.IsPointInRoom(probe):
                return candidate
            doc.Delete(candidate.Id)
        return None

    def _room_in_circuit(self, uv):
        topo = self.doc.get_PlanTopology(self.level, self.phase)
        for circuit in topo.Circuits:
            try:
                p = circuit.GetPointInside()
            except Exception:
                continue
            if abs(p.U - uv.U) < 1e-6 and abs(p.V - uv.V) < 1e-6:
                try:
                    return self.doc.Create.NewRoom(
                        self.doc.Create.NewRoom(self.phase), circuit)
                except Exception:
                    return None
        return None

    def _read_space(self, space):
        """Outer boundary of the space as [(Seg, offset)], or None."""
        t, _ = transaction(self.doc, u"temporary room")
        t.Start()
        try:
            room = self._room_at(space)
            if room is None or room.Area <= 0:
                return None
            options = SpatialElementBoundaryOptions()
            options.SpatialElementBoundaryLocation = \
                SpatialElementBoundaryLocation.Finish
            loops = []
            for loop in room.GetBoundarySegments(options) or []:
                segs = []
                for bs in loop:
                    offset = self._offset(bs)
                    for seg in to_seg(bs.GetCurve(), offset):
                        segs.append(seg)
                if segs:
                    loops.append(G.orient(segs))
            return G.outer_loop(loops)
        finally:
            if t.HasStarted() and not t.HasEnded():
                t.RollBack()

    def _offset(self, bs):
        """Outward distance for one boundary segment, from its wall."""
        element = self.doc.GetElement(bs.ElementId)
        if isinstance(element, RevitLinkInstance):
            link_doc = element.GetLinkDocument()
            element = (link_doc.GetElement(bs.LinkElementId)
                       if link_doc is not None else None)
        if not isinstance(element, Wall):
            return 0.0
        try:
            exterior = element.WallType.Function == WallFunction.Exterior
            return R.offset_for(exterior, element.Width, self.rules)
        except Exception:
            return 0.0

    # -- steps 2 and 3

    def place(self, space):
        """Process one space. Returns a short status word for the caller."""
        loop = self._read_space(space)
        if not loop:
            self.counts["not_enclosed"] += 1
            return "not_enclosed"
        closed = G.offset_loop(loop, [s.tag or 0.0 for s in loop],
                               self.min_length)
        new = []
        skipped = 0
        drawn = list(self.existing)
        for seg in closed:
            pieces = G.uncovered(seg, drawn, min_length=self.min_length)
            if not pieces:
                skipped += 1
            new.extend(pieces)
            drawn.extend(pieces)
        polygon = G.sample(closed)
        existing_areas = self._areas_inside(polygon)
        self._ensure_sketch_plane()

        t, quiet = transaction(self.doc, u"place area")
        t.Start()
        added_area = False
        try:
            for seg in new:
                self.doc.Create.NewAreaBoundaryLine(
                    self.sketch_plane, to_curve(seg, self.z), self.view)
            if new:
                self.doc.Regenerate()
            if not existing_areas:
                area = self.doc.Create.NewArea(self.view, space.uv)
                self.doc.Regenerate()
                if area is not None and area.Area > 0:
                    added_area = True
                    for err in _write_params(area, self.fields, self.values):
                        self.details.append(err)
                elif area is not None:
                    self.doc.Delete(area.Id)
        except Exception as err:
            t.RollBack()
            self._failed(u"{0}".format(err), existing_areas)
            return "failed"
        if t.Commit() != TransactionStatus.Committed:
            self._failed(u"; ".join(quiet.errors) or u"Revit rolled it back",
                         existing_areas)
            return "failed"
        self.existing.extend(new)
        self.counts["lines"] += len(new)
        self.counts["lines_skipped"] += skipped
        if added_area:
            self.counts["areas"] += 1
        elif existing_areas:
            self.counts["areas_existing"] += 1
        else:
            self.counts["not_enclosed"] += 1
            self.details.append(
                u"Lines drawn but no area fits at ({0:.2f}, {1:.2f}): the "
                u"boundary may not close.".format(space.uv.U, space.uv.V))
        return "placed" if added_area else "lines"

    def _areas_inside(self, polygon):
        """Existing areas of this plan whose location lies in the polygon."""
        found = []
        areas = FilteredElementCollector(self.doc, self.view.Id).OfCategory(
            BuiltInCategory.OST_Areas).WhereElementIsNotElementType()
        for area in areas:
            loc = getattr(area, "Location", None)
            point = getattr(loc, "Point", None)
            if point is not None and G.point_in_polygon(
                    (point.X, point.Y), polygon):
                found.append(area.Id)
        return found

    def _failed(self, reason, area_ids):
        self.counts["failed"] += 1
        owners = sorted(set(o for o in (owner_of(self.doc, i)
                                        for i in area_ids) if o))
        if owners:
            reason += u" (owned by {0})".format(u", ".join(owners))
        self.details.append(reason)
