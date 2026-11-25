# -*- coding: utf-8 -*-
"""Schedule -> TableModel. IronPython only; runs in the ExternalEvent."""
import re

from System.Diagnostics import Stopwatch

from Autodesk.Revit.DB import (
    BuiltInCategory, CheckoutStatus, FilteredElementCollector,
    ScheduleFieldType, ScheduleSortOrder, SectionType, ViewSchedule,
    WorksharingUtils,
)
import clr
from System import String

from schedule_master import values as V
from schedule_master.revit_common import (
    ParamResolver, eid_value, is_invalid, make_eid, param_kind, read_param,
    spec_type_id,
)
from schedule_master.table_model import Cell, Column, Row, TableModel

EXCLUDED_CATEGORIES = set(int(c) for c in (
    BuiltInCategory.OST_Sheets, BuiltInCategory.OST_Views,
    BuiltInCategory.OST_Revisions, BuiltInCategory.OST_KeynoteTags,
))

RELATED_FIELDS = {
    "Room": "Room", "FromRoom": "FromRoom", "ToRoom": "ToRoom",
    "Space": "Space",
}

CALC_TEXT = u"(calculated)"


def is_eligible(view):
    """Regular model schedules only (see spec Scope)."""
    if not isinstance(view, ViewSchedule) or view.IsTemplate:
        return False
    for flag in ("IsTitleblockRevisionSchedule", "IsInternalKeynoteSchedule"):
        if getattr(view, flag, False):
            return False
    definition = view.Definition
    for flag in ("IsKeySchedule", "IsMaterialTakeoff", "IsNoteBlock"):
        if getattr(definition, flag, False):
            return False
    if getattr(view, "IsNoteBlock", False):
        return False
    return eid_value(definition.CategoryId) not in EXCLUDED_CATEGORIES


def eligible_schedules(doc):
    """[(id value, name)] sorted by name."""
    schedules = FilteredElementCollector(doc).OfClass(
        clr.GetClrType(ViewSchedule)).ToElements()
    found = [(eid_value(v.Id), v.Name) for v in schedules if is_eligible(v)]
    return sorted(found, key=lambda item: item[1].lower())


def _natural_key(text):
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", text or u"")]


def _read_columns(definition):
    columns, field_ids = [], {}
    for i in range(definition.GetFieldCount()):
        field = definition.GetField(i)
        if field.IsHidden:
            continue
        heading = field.ColumnHeading or field.GetName()
        field_type = field.FieldType
        param_id = None if is_invalid(field.ParameterId) else eid_value(
            field.ParameterId)
        lock = None
        if getattr(field, "IsCalculatedField", False) or param_id is None:
            lock = u"Calculated field (formula, count or percentage)."
        elif getattr(field, "IsCombinedParameterField", False):
            lock = u"Combined parameters field."
        elif field_type not in (ScheduleFieldType.Instance,
                                ScheduleFieldType.ElementType):
            lock = u"Reads from a related element ({0}).".format(field_type)
        column = Column(len(columns), heading,
                        field_id=field.FieldId.IntegerValue,
                        param_id=param_id,
                        is_type=field_type == ScheduleFieldType.ElementType,
                        lock_reason=lock,
                        is_count=field_type == ScheduleFieldType.Count)
        column.field_type = str(field_type)
        column.spec = None
        field_ids[field.FieldId.IntegerValue] = column.index
        columns.append(column)
    return columns, field_ids


def _related_element(element, field_type):
    name = RELATED_FIELDS.get(field_type)
    if not name:
        return None
    try:
        return getattr(element, name, None)
    except Exception:
        return None


def _read_cell(doc, resolver, element, type_element, row_in_group, column):
    if column.lock_reason:
        if column.param_id is None:
            return Cell(None, CALC_TEXT, V.KIND_NONE)
        related = _related_element(element, column.field_type)
        param = resolver.get(related, column.param_id)
        text = read_param(param)[1] if param is not None else u""
        return Cell(None, text, V.KIND_NONE)

    target = type_element if column.is_type else element
    param = resolver.get(target, column.param_id)
    if param is None:
        return Cell(None, u"", V.KIND_NONE,
                    lock=u"This element doesn't have this parameter.")
    kind = param_kind(param)
    raw, text = read_param(param, kind)
    lock = None
    if param.IsReadOnly:
        lock = u"Read-only parameter."
    elif kind == V.KIND_NONE:
        lock = u"Element references (Level, Phase...) can't be edited in v1."
    elif row_in_group and not column.is_type and not getattr(
            param.Definition, "VariesAcrossGroups", True):
        lock = (u"In a model group, and this parameter is the same for "
                u"every group instance.")
    if kind == V.KIND_DOUBLE and column.spec is None:
        column.spec = spec_type_id(param)
    if column.kind == V.KIND_NONE and kind != V.KIND_NONE:
        column.kind = kind
    return Cell(raw, text, kind, lock)


MAX_KEY_COLUMNS = 6


def _sort_fields(definition, field_ids):
    """[(column index or None, field, descending)] for each sort/group field.

    Column index is None for a hidden field.
    """
    found = []
    for i in range(definition.GetSortGroupFieldCount()):
        sort_field = definition.GetSortGroupField(i)
        try:
            field = definition.GetField(sort_field.FieldId)
        except Exception:
            continue
        found.append((field_ids.get(sort_field.FieldId.IntegerValue), field,
                      sort_field.SortOrder == ScheduleSortOrder.Descending))
    return found


def _hidden_field_text(resolver, element, type_element, field):
    """Display text of a hidden sort field, or u"" if it can't be read."""
    if is_invalid(field.ParameterId):
        return u""
    if field.FieldType == ScheduleFieldType.Instance:
        target = element
    elif field.FieldType == ScheduleFieldType.ElementType:
        target = type_element
    else:
        return u""
    param = resolver.get(target, eid_value(field.ParameterId))
    return read_param(param)[1] if param is not None else u""


def _group_key(resolver, element, type_element, cells, sort_fields):
    """What decides a row's group when the schedule isn't itemized: the
    text of every sort/group field, as Revit combines rows."""
    key = []
    for column_index, field, _ in sort_fields:
        if column_index is not None:
            key.append(_norm(cells[column_index].text))
        else:
            key.append(_norm(_hidden_field_text(resolver, element,
                                                type_element, field)))
    return tuple(key)


def _norm(text):
    return u" ".join((text or u"").split())


def _fill_from_schedule_text(schedule, definition, columns, rows):
    """Show calculated and related-element values as the schedule does.

    The API can't map schedule rows to elements, so each body row is matched
    to an element by the text of its editable columns. A value is filled in
    only when every body row with that key shows the same values, so an
    ambiguous match never shows another element's value. Itemized schedules
    only. Returns the number of rows filled.
    """
    display = [c for c, col in enumerate(columns) if col.lock_reason]
    if not display or not definition.IsItemized:
        return 0
    keys = [c for c, col in enumerate(columns) if not col.lock_reason
            and col.kind in (V.KIND_STRING, V.KIND_INTEGER)]
    if not keys:
        keys = [c for c, col in enumerate(columns) if not col.lock_reason
                and col.kind == V.KIND_DOUBLE]
    keys = keys[:MAX_KEY_COLUMNS]
    if not keys:
        return 0
    body = schedule.GetTableData().GetSectionData(SectionType.Body)
    if body.NumberOfColumns != len(columns):
        return 0
    text = schedule.GetCellText
    options = {}
    for r in range(body.FirstRowNumber, body.LastRowNumber + 1):
        key = tuple(_norm(text(SectionType.Body, r, c)) for c in keys)
        shown = tuple(text(SectionType.Body, r, c) for c in display)
        options.setdefault(key, set()).add(shown)
    filled = 0
    for row in rows:
        key = tuple(_norm(row.cells[c].text) for c in keys)
        found = options.get(key)
        if found and len(found) == 1:
            for c, value in zip(display, next(iter(found))):
                row.cells[c].text = value
            filled += 1
    return filled


def read_schedule(doc, schedule_id):
    """Read a schedule into a TableModel. Returns (model, stats dict)."""
    clock = Stopwatch.StartNew()
    schedule = doc.GetElement(make_eid(schedule_id))
    if schedule is None or not is_eligible(schedule):
        raise RuntimeError("That schedule can't be edited in v1.")
    definition = schedule.Definition
    columns, field_ids = _read_columns(definition)
    elements = FilteredElementCollector(doc, schedule.Id) \
        .WhereElementIsNotElementType().ToElements()

    resolver = ParamResolver(doc)
    sort_fields = _sort_fields(definition, field_ids)
    type_cache = {}
    workshared = doc.IsWorkshared
    rows = []
    for element in elements:
        type_id = element.GetTypeId()
        type_value = None if is_invalid(type_id) else eid_value(type_id)
        if type_value is not None and type_value not in type_cache:
            type_cache[type_value] = doc.GetElement(type_id)
        type_element = type_cache.get(type_value)
        in_group = not is_invalid(element.GroupId)

        owner = None
        if workshared:
            name = clr.Reference[String]()
            status = WorksharingUtils.GetCheckoutStatus(doc, element.Id, name)
            if status == CheckoutStatus.OwnedByOtherUser:
                owner = name.Value or u"another user"

        cells = [_read_cell(doc, resolver, element, type_element, in_group,
                            column) for column in columns]
        rows.append(Row(eid_value(element.Id), element.UniqueId, type_value,
                        cells, owner, in_group,
                        group_key=_group_key(resolver, element, type_element,
                                             cells, sort_fields)))

    try:
        shown = _fill_from_schedule_text(schedule, definition, columns, rows)
    except Exception:
        shown = 0

    # Follow the schedule's own sort and grouping fields (hidden ones too:
    # the group key holds their text).
    def sort_text(row, k, c):
        return row.cells[c].text if c is not None else row.group_key[k]

    for k in reversed(range(len(sort_fields))):
        c, _, descending = sort_fields[k]
        rows.sort(key=lambda row: _natural_key(sort_text(row, k, c)),
                  reverse=descending)

    model = TableModel(columns, rows, schedule.Name, schedule_id)
    model.set_itemized(definition.IsItemized)
    stats = {"rows": len(rows), "columns": len(columns),
             "ms": int(clock.Elapsed.TotalMilliseconds),
             "itemized": definition.IsItemized, "display_filled": shown}
    return model, stats


def schedule_element_ids(doc, schedule_id):
    """Element id values currently listed by a schedule."""
    schedule = doc.GetElement(make_eid(schedule_id))
    if schedule is None:
        return set()
    return set(eid_value(i) for i in FilteredElementCollector(
        doc, schedule.Id).WhereElementIsNotElementType().ToElementIds())


def parse_requests(doc, requests):
    """[(key, spec id, text)] -> {key: (ok, raw, text, message)}."""
    from schedule_master.revit_common import parse_double
    return dict((key, parse_double(doc, spec, text))
                for key, spec, text in requests)
