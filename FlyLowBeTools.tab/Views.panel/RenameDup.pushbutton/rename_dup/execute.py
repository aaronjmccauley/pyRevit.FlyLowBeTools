# -*- coding: utf-8 -*-
"""Make the changes in the model. IronPython only.

Runs from the launching script after the window closes, so it is inside
Revit's API context. The whole batch is one TransactionGroup (one Ctrl+Z).
Each item gets its own transaction: a failure rolls back that item only
and is reported, and the rest carry on.
"""
import math

from Autodesk.Revit.DB import (
    FailureProcessingResult, FailureSeverity, IFailuresPreprocessor,
    SheetDuplicateOption, Transaction, TransactionGroup, TransactionStatus,
)

from flylow_rename import plan
from rename_dup import APP_NAME
from rename_dup.collect import VIEW_OPTION_ENUMS, eid_value

# (sheet detailing, placed views option) -> SheetDuplicateOption member name
_SHEET_OPTIONS = {
    (False, "none"): "DuplicateEmptySheet",
    (True, "none"): "DuplicateSheetWithDetailing",
    (True, "duplicate"): "DuplicateSheetWithViewsOnly",
    (True, "detailing"): "DuplicateSheetWithViewsAndDetailing",
    (True, "dependent"): "DuplicateSheetWithViewsAsDependent",
}


def sheet_option(settings):
    views = settings.get("sheet_views", "none")
    detailing = plan.effective_sheet_detailing(settings)
    name = _SHEET_OPTIONS[(detailing, views)]
    option = getattr(SheetDuplicateOption, name, None)
    if option is None:
        raise RuntimeError(u"This Revit version has no sheet option "
                           u"{0}".format(name))
    return option


class _QuietFailures(IFailuresPreprocessor):
    """Dismiss warnings (no Revit pop-ups mid-batch) and record errors,
    which roll the item's transaction back."""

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


class Result(object):
    def __init__(self):
        self.created = {"view": 0, "legend": 0, "schedule": 0, "sheet": 0}
        self.renamed = 0
        self.placed_renamed = 0
        self.failures = []      # (row display, reason)
        self.notes = []         # things worth knowing that aren't failures
        self.new_ids = []


def _transaction(doc, label):
    t = Transaction(doc, u"{0}: {1}".format(APP_NAME, label)[:200])
    options = t.GetFailureHandlingOptions()
    quiet = _QuietFailures()
    options.SetFailuresPreprocessor(quiet)
    options.SetClearAfterRollback(True)
    t.SetFailureHandlingOptions(options)
    return t, quiet


def _run_one(doc, label, func, result, row):
    """Run func() in its own transaction; record a failure on any error."""
    t, quiet = _transaction(doc, label)
    t.Start()
    try:
        func()
    except Exception as err:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        result.failures.append((row["old"], _reason(err)))
        return False
    status = t.Commit()
    if status != TransactionStatus.Committed:
        reason = u"; ".join(quiet.errors) or u"Revit rolled it back"
        result.failures.append((row["old"], reason))
        return False
    return True


def _reason(err):
    text = u"{0}".format(getattr(err, "Message", None) or err)
    return text.strip().splitlines()[0] if text.strip() else u"Unknown error"


def run(doc, collector, items, rows, settings):
    """Apply the plan. Returns a Result."""
    result = Result()
    group = TransactionGroup(doc, APP_NAME)
    group.Start()
    try:
        if settings.get("mode") == "rename":
            _rename_all(doc, collector, items, rows, result)
        else:
            _duplicate_all(doc, collector, rows, settings, result)
    except Exception:
        # Unexpected error (item failures are caught per item): undo the
        # whole batch so the model is left as it was.
        group.RollBack()
        raise
    group.Assimilate()
    return result


# ----- duplicate ---------------------------------------------------------------

def _duplicate_all(doc, collector, rows, settings, result):
    children = {}
    for row in rows:
        if row["parent"]:
            children.setdefault(row["parent"], []).append(row)
    for row in rows:
        if row["parent"] or row["status"] != "ok":
            continue
        source = collector.element(row["id"])
        if source is None:
            result.failures.append((row["old"], u"No longer in the model"))
            continue
        if row["kind"] == "sheet":
            def work(row=row, source=source):
                _duplicate_sheet(doc, collector, source, row,
                                 children.get(row["key"], []), settings,
                                 result)
        else:
            def work(row=row, source=source):
                option = VIEW_OPTION_ENUMS[row["option_key"]]
                new = doc.GetElement(source.Duplicate(option))
                new.Name = row["new_name"]
                result.new_ids.append(eid_value(new.Id))
        if _run_one(doc, row["new"], work, result, row):
            result.created[row["kind"]] += 1


def _duplicate_sheet(doc, collector, source, row, child_rows, settings,
                     result):
    new = doc.GetElement(source.Duplicate(sheet_option(settings)))
    new.SheetNumber = row["new_number"]
    new.Name = row["new_name"]
    result.new_ids.append(eid_value(new.Id))
    if not child_rows:
        return
    doc.Regenerate()
    originals = dict((p["id"], p) for p in collector.placed(
        collector.by_id[row["id"]]))
    wanted = dict((r["id"], r) for r in child_rows if r["status"] == "ok")
    unclaimed = dict(originals)
    for vp_id in new.GetAllViewports():
        viewport = doc.GetElement(vp_id)
        view = doc.GetElement(viewport.ViewId)
        if view is None or eid_value(view.Id) in originals:
            continue   # legend, or a view Revit didn't copy
        center = viewport.GetBoxCenter()
        match = _nearest(unclaimed, u"{0}".format(view.ViewType),
                         (center.X, center.Y))
        if match is None:
            result.notes.append(u"{0}: a copied view on {1} couldn't be "
                                u"matched and keeps Revit's name ({2})"
                                .format(row["new"], row["new_number"],
                                        view.Name))
            continue
        del unclaimed[match["id"]]
        child = wanted.get(match["id"])
        if child is None:
            continue
        try:
            view.Name = child["new_name"]
            result.placed_renamed += 1
        except Exception as err:
            result.failures.append((child["old"], u"Copied, but not renamed "
                                    u"({0}); it's called {1}".format(
                                        _reason(err), view.Name)))


def _nearest(candidates, view_type, point):
    """The original placed view of the same type closest to point."""
    best, best_d = None, None
    for item in candidates.values():
        if item.get("view_type") != view_type:
            continue
        cx, cy = item["center"]
        d = math.hypot(cx - point[0], cy - point[1])
        if best_d is None or d < best_d:
            best, best_d = item, d
    return best


# ----- rename only -------------------------------------------------------------

def _set_names(element, row, name=None, number=None):
    if row["kind"] == "sheet":
        element.SheetNumber = number if number is not None \
            else row["new_number"]
    element.Name = name if name is not None else row["new_name"]


def _rename_all(doc, collector, items, rows, result):
    ok = [r for r in rows if r["status"] == "ok"]
    if not plan.swap_needed(ok, items):
        for row in ok:
            element = collector.element(row["id"])
            if element is None:
                result.failures.append((row["old"],
                                        u"No longer in the model"))
                continue
            if _run_one(doc, row["new"],
                        lambda e=element, r=row: _set_names(e, r),
                        result, row):
                result.renamed += 1
        return

    # Names swap between items (A -> B while B -> A): park every item on a
    # temporary name first, then give each its final name. One transaction,
    # so a failure puts the item back to its old name.
    t, quiet = _transaction(doc, u"rename")
    t.Start()
    parked = []
    for row in ok:
        element = collector.element(row["id"])
        item = collector.by_id[row["id"]]
        if element is None:
            result.failures.append((row["old"], u"No longer in the model"))
            continue
        tmp = u" rdtmp{0}".format(row["id"])   # safe in names and numbers
        try:
            _set_names(element, row, item["name"] + tmp,
                       (item.get("number") or u"") + tmp)
            parked.append((element, row, item))
        except Exception as err:
            result.failures.append((row["old"], _reason(err)))
    for element, row, item in parked:
        try:
            _set_names(element, row)
            result.renamed += 1
        except Exception as err:
            result.failures.append((row["old"], _reason(err)))
            try:
                _set_names(element, row, item["name"], item.get("number"))
            except Exception:
                result.notes.append(u"{0} was left as {1}".format(
                    row["old"], element.Name))
    if t.Commit() != TransactionStatus.Committed:
        result.renamed = 0
        result.failures.append((u"Rename", u"; ".join(quiet.errors)
                                or u"Revit rolled the renames back"))
