# -*- coding: utf-8 -*-
"""Edits -> model: preflight and the save pipeline. IronPython only.

Save pipeline (spec, "Save pipeline and worksharing"):
 1. group items by target element; drop missing, read-only, unchanged
 2. conflict check against the value the edit was based on
 3. CheckoutElements (workshared), skip what can't be checked out
 4. skip elements updated or deleted in central
 5. TransactionGroup "Schedule Editor: N edits"
 6. one Transaction for everything, failures recorded without dialogs
 7. if that commit rolls back, retry one transaction per element
 8. Assimilate (one Revit undo step) or roll back if nothing was written
 9. read back saved values and report
"""
from collections import OrderedDict

from System import String
from System.Collections.Generic import List

from Autodesk.Revit.DB import (
    CheckoutStatus, ElementId, ModelUpdatesStatus, Transaction,
    TransactionGroup, TransactionStatus, WorksharingUtils,
)
import clr

from schedule_editor import config
from schedule_editor import values as V
from schedule_editor.revit_common import (
    FailureRecorder, ParamResolver, eid_value, make_eid, parse_double,
    read_param, spec_type_id,
)


def _owner(doc, element_id):
    name = clr.Reference[String]()
    status = WorksharingUtils.GetCheckoutStatus(doc, element_id, name)
    return status, (name.Value or u"another user")


def _check_item(doc, resolver, item):
    """Return (element, param, problem) where problem is (code, detail)."""
    element = doc.GetElement(make_eid(item["target_id"]))
    if element is None:
        return None, None, ("deleted", u"Element no longer exists.")
    param = resolver.get(element, item["param_id"])
    if param is None:
        return element, None, ("missing", u"Parameter no longer exists.")
    if param.IsReadOnly:
        return element, param, ("readonly", u"Parameter became read-only.")
    return element, param, None


def _new_value(doc, param, item):
    """(ok, raw, text, message) of the value the item will write."""
    if item["raw"] is not None:
        return True, item["raw"], item["text"], u""
    if item["kind"] == V.KIND_DOUBLE:
        return parse_double(doc, spec_type_id(param), item["text"])
    parsed = V.parse_local(item["kind"], item["text"])
    return parsed.ok, parsed.raw, parsed.text, parsed.message


def preflight(doc, items):
    """What a save would do, without changing anything.

    Returns {"items": {key: {...}}, "borrow": n, "workshared": bool}.
    """
    resolver = ParamResolver(doc)
    report, to_borrow = {}, set()
    for item in items:
        entry = {"status": "ok", "detail": u"", "new_raw": None,
                 "new_text": item["text"], "current_text": item["old_text"]}
        report[item["key"]] = entry
        element, param, problem = _check_item(doc, resolver, item)
        if problem:
            entry["status"], entry["detail"] = problem
            continue
        current_raw, current_text = read_param(param, item["kind"])
        entry["current_text"] = current_text
        ok, raw, text, message = _new_value(doc, param, item)
        if not ok:
            entry["status"], entry["detail"] = "invalid", message
            continue
        entry["new_raw"], entry["new_text"] = raw, text
        if not V.values_equal(item["kind"], current_raw, item["base_raw"]):
            entry["status"] = "conflict"
            entry["detail"] = u"Model value is now '{0}'.".format(current_text)
        if item["kind"] == V.KIND_DOUBLE and V.big_change(current_raw, raw):
            entry["flag"] = u"Check: changes by more than {0:g}x.".format(
                config.LENGTH_CHANGE_FACTOR)
        if doc.IsWorkshared and entry["status"] == "ok":
            status, owner = _owner(doc, element.Id)
            if status == CheckoutStatus.OwnedByOtherUser:
                entry["status"], entry["detail"] = "owned", owner
                continue
            updates = WorksharingUtils.GetModelUpdatesStatus(doc, element.Id)
            if updates == ModelUpdatesStatus.UpdatedInCentral:
                entry["status"] = "reload"
                continue
            if updates == ModelUpdatesStatus.DeletedInCentral:
                entry["status"] = "deleted"
                continue
            if status != CheckoutStatus.OwnedByCurrentUser:
                to_borrow.add(item["target_id"])
    return {"items": report, "borrow": len(to_borrow),
            "workshared": doc.IsWorkshared}


def _set(param, kind, raw):
    if kind == V.KIND_STRING:
        return param.Set(raw if raw is not None else u"")
    if kind in (V.KIND_INTEGER, V.KIND_YESNO):
        return param.Set(int(raw))
    if kind == V.KIND_DOUBLE:
        return param.Set(float(raw))
    return False


def _write(doc, name, work, results):
    """One transaction writing `work` [(item, param, raw)].

    Returns (committed, error texts). Per-cell failures go into results;
    commit failures are returned for the caller to handle.
    """
    recorder = FailureRecorder()
    transaction = Transaction(doc, name)
    recorder.attach(transaction)
    transaction.Start()
    written = []
    try:
        for item, param, raw in work:
            try:
                if _set(param, item["kind"], raw):
                    written.append(item)
                else:
                    results[item["key"]] = {
                        "status": "failed",
                        "reason": u"Revit refused the value."}
            except Exception as exc:
                results[item["key"]] = {
                    "status": "failed",
                    "reason": u"Revit error: {0}".format(exc)}
        if not written:
            transaction.RollBack()
            return True, []
        status = transaction.Commit()
    except Exception:
        if transaction.HasStarted() and not transaction.HasEnded():
            transaction.RollBack()
        raise
    if status != TransactionStatus.Committed:
        return False, recorder.errors or [u"Revit rolled the change back."]
    for item in written:
        warnings = recorder.warnings.get(item["target_id"])
        results[item["key"]] = {
            "status": "warning" if warnings else "saved",
            "reason": u"; ".join(warnings) if warnings else u""}
    return True, []


def save(doc, items, keep_mine=False):
    """Run the save pipeline. Returns a dict for the window to apply."""
    resolver = ParamResolver(doc)
    results = OrderedDict()
    pending = []  # (item, element, param, raw)

    # 1-2: checks that need no transaction
    for item in items:
        element, param, problem = _check_item(doc, resolver, item)
        if problem:
            results[item["key"]] = {"status": "skipped",
                                    "reason": problem[1]}
            continue
        ok, raw, _, message = _new_value(doc, param, item)
        if not ok:
            results[item["key"]] = {"status": "skipped",
                                    "reason": u"Invalid value: " + message}
            continue
        current_raw, current_text = read_param(param, item["kind"])
        if not keep_mine and not V.values_equal(
                item["kind"], current_raw, item["base_raw"]):
            results[item["key"]] = {
                "status": "skipped", "conflict_text": current_text,
                "reason": u"Conflict: model value is now '{0}'.".format(
                    current_text)}
            continue
        pending.append((item, element, param, raw))

    # 3-4: worksharing
    borrowed = 0
    if doc.IsWorkshared and pending:
        before = {}
        for item, element, _, _ in pending:
            before[item["target_id"]] = _owner(doc, element.Id)[0]
        ids = List[ElementId]([make_eid(t) for t in before])
        checked = set(eid_value(i) for i in
                      WorksharingUtils.CheckoutElements(doc, ids))
        borrowed = sum(1 for t, status in before.items() if t in checked
                       and status != CheckoutStatus.OwnedByCurrentUser)
        kept = []
        for entry in pending:
            item, element = entry[0], entry[1]
            if item["target_id"] not in checked:
                _, owner = _owner(doc, element.Id)
                results[item["key"]] = {
                    "status": "skipped",
                    "reason": u"Owned by {0}.".format(owner)}
                continue
            updates = WorksharingUtils.GetModelUpdatesStatus(doc, element.Id)
            if updates == ModelUpdatesStatus.UpdatedInCentral:
                results[item["key"]] = {"status": "skipped",
                                        "reason": u"Needs Reload Latest."}
            elif updates == ModelUpdatesStatus.DeletedInCentral:
                results[item["key"]] = {"status": "skipped",
                                        "reason": u"Deleted in central."}
            else:
                kept.append(entry)
        pending = kept

    # 5-8: write
    fallback = False
    if pending:
        name = u"{0}: {1} edit{2}".format(config.TRANSACTION_PREFIX,
                                          len(pending),
                                          u"" if len(pending) == 1 else u"s")
        group = TransactionGroup(doc, name)
        group.Start()
        try:
            work = [(item, param, raw) for item, _, param, raw in pending]
            committed, _ = _write(doc, name, work, results)
            if not committed:
                fallback = True
                by_target = OrderedDict()
                for entry in work:
                    by_target.setdefault(entry[0]["target_id"], []).append(entry)
                for target, entries in by_target.items():
                    ok, errors = _write(doc, u"{0}: element {1}".format(
                        config.TRANSACTION_PREFIX, target), entries, results)
                    if not ok:
                        for item, _, _ in entries:
                            results[item["key"]] = {
                                "status": "failed",
                                "reason": u"Revit error: " + u"; ".join(errors)}
            if any(r["status"] in ("saved", "warning")
                   for r in results.values()):
                group.Assimilate()
            else:
                group.RollBack()
        except Exception:
            if group.HasStarted() and not group.HasEnded():
                group.RollBack()
            raise

    # 9: read back saved values
    for item, element, param, _ in pending:
        outcome = results.get(item["key"])
        if outcome and outcome["status"] in ("saved", "warning"):
            fresh = resolver.get(doc.GetElement(make_eid(item["target_id"])),
                                 item["param_id"])
            if fresh is not None:
                outcome["raw"], outcome["text"] = read_param(fresh,
                                                             item["kind"])
    return {"results": results, "borrowed": borrowed, "fallback": fallback}
