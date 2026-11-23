"""The editable table: rows, cells, edits, undo, paste, fill, diff.

Pure Python, 2/3 compatible, no Revit or .NET imports, so it is unit-tested
outside Revit. Coordinates: `r` and `c` are model indexes. The UI works in
visible coordinates (`vr`, `vc`) because the grid can be sorted, filtered and
its columns are displayed in field order; it passes `vis_rows` / `vis_cols`
lists that map visible positions to model indexes.

A value spec describes what to write into a cell:
    ("text", text)                 typed or pasted text, parsed per cell kind
    ("raw", kind, raw, text)       an exact model value (copy, fill)
"""
from schedule_editor import config
from schedule_editor import values as V
from schedule_editor.series import line_filler

# Edit states
OK = "ok"
PENDING = "pending"      # double typed as text, waiting for Revit to parse
INVALID = "invalid"
CONFLICT = "conflict"    # model changed since the edit was made
SKIPPED = "skipped"      # a save skipped or failed it

SAVEABLE_STATES = (OK, PENDING, CONFLICT, SKIPPED)


class Column(object):
    """One visible schedule field."""

    def __init__(self, index, heading, field_id=None, param_id=None,
                 is_type=False, kind=V.KIND_NONE, lock_reason=None):
        self.index = index
        self.spec = None          # unit spec TypeId for doubles (set by reader)
        self.field_type = u""     # ScheduleFieldType name (set by reader)
        self.heading = heading
        self.field_id = field_id
        self.param_id = param_id
        self.is_type = is_type
        self.kind = kind
        self.lock_reason = lock_reason


class Cell(object):
    """A model value: raw value, display text, kind, lock reason."""

    __slots__ = ("raw", "text", "kind", "lock")

    def __init__(self, raw=None, text=u"", kind=V.KIND_NONE, lock=None):
        self.raw = raw
        self.text = text if text is not None else u""
        self.kind = kind
        self.lock = lock


class Row(object):
    """One element."""

    def __init__(self, element_id, unique_id=None, type_id=None, cells=None,
                 owner=None, in_group=False):
        self.element_id = element_id
        self.unique_id = unique_id if unique_id is not None else element_id
        self.type_id = type_id
        self.cells = cells or []
        self.owner = owner
        self.in_group = in_group
        self.left = False  # no longer passes the schedule's filters


class Edit(object):
    """A pending change to one cell."""

    __slots__ = ("raw", "text", "state", "message", "base_raw")

    def __init__(self, raw, text, state=OK, message=u"", base_raw=None):
        self.raw = raw
        self.text = text
        self.state = state
        self.message = message
        self.base_raw = base_raw

    def same_as(self, other):
        return (other is not None and self.raw == other.raw
                and self.text == other.text and self.state == other.state
                and self.message == other.message)

    def copy(self, **changes):
        clone = Edit(self.raw, self.text, self.state, self.message,
                     self.base_raw)
        for key, value in changes.items():
            setattr(clone, key, value)
        return clone


class Result(object):
    """What an operation changed, for the UI to redraw and report."""

    def __init__(self):
        self.keys = set()
        self.counts = {"changed": 0, "locked": 0, "overflow": 0,
                       "not_cleared": 0, "type_rows": 0}

    def summary(self):
        """Short status-bar text, or empty when nothing worth saying."""
        parts = []
        c = self.counts
        if c["locked"]:
            parts.append(u"{0} locked cell(s) skipped".format(c["locked"]))
        if c["overflow"]:
            parts.append(u"{0} value(s) past the grid edge dropped".format(
                c["overflow"]))
        if c["not_cleared"]:
            parts.append(u"{0} number or Yes/No cell(s) can't be blank, "
                         u"left unchanged".format(c["not_cleared"]))
        if c["type_rows"]:
            parts.append(u"type values also applied to {0} other row(s)"
                         .format(c["type_rows"]))
        return u"; ".join(parts)


def plan_paste(block_h, block_w, selected, n_rows, n_cols):
    """Map a pasted block onto visible cells.

    Returns (targets, overflow): targets is a list of (vr, vc, br, bc).
    Rules: one value fills every selected cell; a block tiles the selection
    when the selection is an exact multiple of it; otherwise it pastes once
    from the selection's top-left cell, dropping what falls off the grid.
    """
    if not selected or block_h == 0 or block_w == 0:
        return [], 0
    if block_h == 1 and block_w == 1:
        return [(vr, vc, 0, 0) for vr, vc in selected], 0

    top = min(vr for vr, _ in selected)
    left = min(vc for _, vc in selected)
    sel_h = max(vr for vr, _ in selected) - top + 1
    sel_w = max(vc for _, vc in selected) - left + 1
    full_rect = len(set(selected)) == sel_h * sel_w

    targets, overflow = [], 0
    if (full_rect and (sel_h > block_h or sel_w > block_w)
            and sel_h % block_h == 0 and sel_w % block_w == 0):
        for dr in range(sel_h):
            for dc in range(sel_w):
                targets.append((top + dr, left + dc,
                                dr % block_h, dc % block_w))
        return targets, 0

    for br in range(block_h):
        for bc in range(block_w):
            vr, vc = top + br, left + bc
            if vr >= n_rows or vc >= n_cols:
                overflow += 1
            else:
                targets.append((vr, vc, br, bc))
    return targets, overflow


class TableModel(object):
    """Rows x columns of model values plus the user's pending edits."""

    def __init__(self, columns, rows, schedule_name=u"", schedule_id=None):
        self.columns = columns
        self.rows = rows
        self.schedule_name = schedule_name
        self.schedule_id = schedule_id
        self.edits = {}
        self.undo_stack = []
        self.redo_stack = []
        self._type_rows = {}
        for r, row in enumerate(rows):
            if row.type_id is not None:
                self._type_rows.setdefault(row.type_id, []).append(r)

    # ----- reading ----------------------------------------------------------

    def cell(self, r, c):
        return self.rows[r].cells[c]

    def cell_text(self, r, c):
        edit = self.edits.get((r, c))
        return edit.text if edit is not None else self.cell(r, c).text

    def lock_reason(self, r, c):
        """Why a cell can't be edited, or None."""
        column, cell = self.columns[c], self.cell(r, c)
        if column.lock_reason:
            return column.lock_reason
        if cell.lock:
            return cell.lock
        if cell.kind not in V.EDITABLE_KINDS:
            return u"This kind of value can't be edited in v1."
        return None

    def cell_state(self, r, c):
        """'', edited, locked, owned, invalid, conflict, pending, skipped, left."""
        edit = self.edits.get((r, c))
        if edit is not None:
            return u"edited" if edit.state == OK else edit.state
        row = self.rows[r]
        if row.left:
            return u"left"
        if self.lock_reason(r, c):
            return u"locked"
        if row.owner:
            return u"owned"
        return u""

    def type_row_count(self, r):
        row = self.rows[r]
        if row.type_id is None:
            return 1
        return len(self._type_rows.get(row.type_id, [r]))

    def tooltip(self, r, c):
        """Hover text explaining a cell's state, or None."""
        lines = []
        row, column = self.rows[r], self.columns[c]
        edit = self.edits.get((r, c))
        if edit is not None:
            cell = self.cell(r, c)
            if edit.state == OK:
                lines.append(u"Edited (was: {0})".format(cell.text or u"blank"))
            elif edit.message:
                lines.append(edit.message)
            elif edit.state == PENDING:
                lines.append(u"Checking this value with Revit...")
        reason = self.lock_reason(r, c)
        if reason:
            lines.append(u"Locked: " + reason)
        if row.owner:
            lines.append(u"Owned by {0}. Edits may be skipped at save."
                         .format(row.owner))
        if row.left:
            lines.append(u"No longer in this schedule. Refresh to remove.")
        if column.is_type and not reason:
            count = self.type_row_count(r)
            lines.append(u"Type parameter: affects {0} row(s) here and every "
                         u"instance of this type.".format(count))
        return u"\n".join(lines) if lines else None

    # ----- edit construction ------------------------------------------------

    def _make_edit(self, r, c, spec):
        """Edit for writing `spec` into a cell, or None if it equals the model."""
        cell = self.cell(r, c)
        kind = cell.kind
        if spec[0] == "raw" and spec[1] == kind:
            raw, text = spec[2], spec[3]
            if V.values_equal(kind, raw, cell.raw):
                return None
            if kind == V.KIND_YESNO:
                text = V.yesno_text(raw)
            return Edit(raw, text, OK, base_raw=cell.raw)

        text = spec[3] if spec[0] == "raw" else spec[1]
        text = text if text is not None else u""
        parsed = V.parse_local(kind, text)
        if parsed is None:  # double: Revit parses it
            if text.strip() == cell.text.strip():
                return None
            return Edit(None, text, PENDING, base_raw=cell.raw)
        if not parsed.ok:
            return Edit(None, text, INVALID, parsed.message, base_raw=cell.raw)
        if V.values_equal(kind, parsed.raw, cell.raw):
            return None
        return Edit(parsed.raw, parsed.text, OK, base_raw=cell.raw)

    def _targets(self, r, c):
        """Model rows a write to (r, c) affects: all rows of the type for
        type parameters, otherwise just r."""
        row = self.rows[r]
        if self.columns[c].is_type and row.type_id is not None:
            return self._type_rows.get(row.type_id, [r])
        return [r]

    def _assign(self, r, c, spec, changes, result):
        if self.lock_reason(r, c):
            result.counts["locked"] += 1
            return
        targets = self._targets(r, c)
        new = self._make_edit(r, c, spec)
        for rr in targets:
            if rr != r and self.lock_reason(rr, c):
                continue
            key = (rr, c)
            old = self.edits.get(key)
            if new is None:
                if old is None:
                    continue
                self.edits.pop(key)
            else:
                if new.same_as(old):
                    continue
                self.edits[key] = new.copy()
            if key not in changes:
                changes[key] = old
            if rr != r:
                result.counts["type_rows"] += 1
            else:
                result.counts["changed"] += 1
            result.keys.add(key)

    def _commit(self, changes):
        if not changes:
            return
        op = [(key, old, self.edits.get(key)) for key, old in changes.items()]
        self.undo_stack.append(op)
        if len(self.undo_stack) > config.UNDO_DEPTH:
            self.undo_stack.pop(0)
        self.redo_stack = []

    # ----- user operations --------------------------------------------------

    def set_text(self, r, c, text):
        """User typed into one cell."""
        result, changes = Result(), {}
        self._assign(r, c, ("text", text), changes, result)
        self._commit(changes)
        return result

    def paste(self, block, selected, vis_rows, vis_cols):
        """Paste a block of specs (rows of value specs) onto visible cells."""
        result, changes = Result(), {}
        if not block or not block[0]:
            return result
        targets, overflow = plan_paste(len(block), len(block[0]), selected,
                                       len(vis_rows), len(vis_cols))
        result.counts["overflow"] = overflow
        for vr, vc, br, bc in targets:
            self._assign(vis_rows[vr], vis_cols[vc], block[br][bc], changes,
                         result)
        self._commit(changes)
        return result

    def source_spec(self, r, c):
        """Value spec that copies a cell exactly (raw value when known)."""
        cell = self.cell(r, c)
        edit = self.edits.get((r, c))
        if edit is not None:
            if edit.raw is not None and edit.state != INVALID:
                return ("raw", cell.kind, edit.raw, edit.text)
            return ("text", edit.text)
        if cell.kind in V.EDITABLE_KINDS and cell.raw is not None:
            return ("raw", cell.kind, cell.raw, cell.text)
        return ("text", cell.text)

    def fill(self, selected, vis_rows, vis_cols, direction):
        """Ctrl+D (direction 'down') or Ctrl+R ('right')."""
        result, changes = Result(), {}
        groups = {}
        for vr, vc in selected:
            line = vc if direction == "down" else vr
            groups.setdefault(line, []).append((vr, vc))
        for cells in groups.values():
            cells.sort()
            if direction == "right":
                cells.sort(key=lambda p: p[1])
            src_vr, src_vc = cells[0]
            spec = self.source_spec(vis_rows[src_vr], vis_cols[src_vc])
            for vr, vc in cells[1:]:
                self._assign(vis_rows[vr], vis_cols[vc], spec, changes,
                             result)
        self._commit(changes)
        return result

    def fill_drag(self, source, target, vis_rows, vis_cols, invert=False):
        """Excel fill handle: extend the source block across the target.

        `source` and `target` are visible rectangles (top, left, bottom,
        right); target contains source and extends it in one direction.
        Each line along that direction continues as an Excel series where
        it can (see series.py) and otherwise repeats the source pattern,
        copying raw values. `invert` is the Ctrl modifier. One undo step.
        """
        result, changes = Result(), {}
        s_top, s_left, s_bottom, s_right = source
        t_top, t_left, t_bottom, t_right = target
        vertical = t_top < s_top or t_bottom > s_bottom
        if vertical:
            lines = [[(vr, vc) for vr in range(s_top, s_bottom + 1)]
                     for vc in range(s_left, s_right + 1)]
        else:
            lines = [[(vr, vc) for vc in range(s_left, s_right + 1)]
                     for vr in range(s_top, s_bottom + 1)]
        for line in lines:
            first_vr, first_vc = line[0]
            r0, c0 = vis_rows[first_vr], vis_cols[first_vc]
            specs = [self.source_spec(vis_rows[vr], vis_cols[vc])
                     for vr, vc in line]
            value_at = line_filler(specs, self.cell(r0, c0).kind, invert)
            if vertical:
                cells = [(vr, first_vc) for vr in range(t_top, t_bottom + 1)
                         if not s_top <= vr <= s_bottom]
            else:
                cells = [(first_vr, vc) for vc in range(t_left, t_right + 1)
                         if not s_left <= vc <= s_right]
            for vr, vc in cells:
                k = (vr - first_vr) if vertical else (vc - first_vc)
                self._assign(vis_rows[vr], vis_cols[vc], value_at(k), changes,
                             result)
        self._commit(changes)
        return result

    def clear(self, selected, vis_rows, vis_cols):
        """Delete key: blank text cells; other kinds can't be blank."""
        result, changes = Result(), {}
        for vr, vc in selected:
            r, c = vis_rows[vr], vis_cols[vc]
            if self.lock_reason(r, c):
                result.counts["locked"] += 1
            elif self.cell(r, c).kind != V.KIND_STRING:
                result.counts["not_cleared"] += 1
            else:
                self._assign(r, c, ("text", u""), changes, result)
        self._commit(changes)
        return result

    def copy_block(self, selected, vis_rows, vis_cols):
        """Bounding block of the selection as (texts, specs)."""
        if not selected:
            return [], []
        top = min(vr for vr, _ in selected)
        left = min(vc for _, vc in selected)
        bottom = max(vr for vr, _ in selected)
        right = max(vc for _, vc in selected)
        chosen = set(selected)
        texts, specs = [], []
        for vr in range(top, bottom + 1):
            text_row, spec_row = [], []
            for vc in range(left, right + 1):
                if (vr, vc) in chosen:
                    r, c = vis_rows[vr], vis_cols[vc]
                    text_row.append(self.cell_text(r, c))
                    spec_row.append(self.source_spec(r, c))
                else:
                    text_row.append(u"")
                    spec_row.append(("text", u""))
            texts.append(text_row)
            specs.append(spec_row)
        return texts, specs

    def _replay(self, op, use_new):
        result = Result()
        for key, old, new in op:
            target = new if use_new else old
            if target is None:
                self.edits.pop(key, None)
            else:
                self.edits[key] = target.copy()
            result.keys.add(key)
        result.counts["changed"] = len(op)
        return result

    def undo(self):
        if not self.undo_stack:
            return Result()
        op = self.undo_stack.pop()
        self.redo_stack.append(op)
        return self._replay(op, use_new=False)

    def redo(self):
        if not self.redo_stack:
            return Result()
        op = self.redo_stack.pop()
        self.undo_stack.append(op)
        return self._replay(op, use_new=True)

    def clear_history(self):
        self.undo_stack = []
        self.redo_stack = []

    # ----- parsing through Revit --------------------------------------------

    def pending_parses(self):
        """[(r, c, text)] for doubles waiting to be parsed by Revit."""
        return [(r, c, e.text) for (r, c), e in self.edits.items()
                if e.state == PENDING]

    def apply_parse(self, parsed):
        """Apply {(r, c): (ok, raw, text, message)} from Revit's parser.

        Ignores results for cells edited again since the request.
        """
        result = Result()
        for key, (ok, raw, text, message) in parsed.items():
            edit = self.edits.get(key)
            if edit is None or edit.state != PENDING:
                continue
            cell = self.cell(*key)
            if not ok:
                self.edits[key] = edit.copy(state=INVALID, message=message)
            elif V.values_equal(cell.kind, raw, cell.raw):
                self.edits.pop(key)
            else:
                self.edits[key] = edit.copy(raw=raw, text=text, state=OK,
                                            message=u"")
            result.keys.add(key)
        # Undo history holds the pre-parse edits; refresh it so undo/redo
        # restore parsed values rather than re-queuing parses.
        for op in self.undo_stack + self.redo_stack:
            for i, (key, old, new) in enumerate(op):
                if key in result.keys and new is not None \
                        and new.state == PENDING:
                    op[i] = (key, old, self.edits.get(key))
        return result

    # ----- saving -----------------------------------------------------------

    def invalid_count(self):
        return sum(1 for e in self.edits.values() if e.state == INVALID)

    def save_items(self):
        """Edits to write, one per (target element, column).

        A type parameter edited on several rows of one type is one item.
        """
        items, by_key = [], {}
        for (r, c) in sorted(self.edits):
            edit = self.edits[(r, c)]
            if edit.state not in SAVEABLE_STATES:
                continue
            row, column, cell = self.rows[r], self.columns[c], self.cell(r, c)
            is_type = column.is_type and row.type_id is not None
            target = row.type_id if is_type else row.element_id
            key = u"{0}:{1}".format(target, c)
            if key in by_key:
                by_key[key]["rows"].append(r)
                continue
            item = {
                "key": key, "target_id": target, "is_type": is_type,
                "element_id": row.element_id, "col": c,
                "param_id": column.param_id, "heading": column.heading,
                "kind": cell.kind, "raw": edit.raw, "text": edit.text,
                "base_raw": edit.base_raw, "old_text": cell.text,
                "state": edit.state, "rows": [r],
            }
            by_key[key] = item
            items.append(item)
        return items

    def pending_count(self):
        """Edits the counter shows: save items plus invalid cells."""
        return len(self.save_items()) + self.invalid_count()

    def apply_save_results(self, results, present_ids=None):
        """Apply writer results {item key: dict(status, reason, raw, text)}.

        Saved items update the model value and drop their edits; skipped or
        failed items keep their edits, marked with the reason.
        """
        result = Result()
        for item in self.save_items():
            outcome = results.get(item["key"])
            if outcome is None:
                continue
            for r in item["rows"]:
                key = (r, item["col"])
                if outcome["status"] in ("saved", "warning"):
                    cell = self.cell(*key)
                    cell.raw = outcome.get("raw", cell.raw)
                    cell.text = outcome.get("text", cell.text)
                    self.edits.pop(key, None)
                else:
                    edit = self.edits.get(key)
                    if edit is not None:
                        self.edits[key] = edit.copy(
                            state=SKIPPED, message=outcome.get("reason", u""))
                result.keys.add(key)
        if present_ids is not None:
            for r, row in enumerate(self.rows):
                left = row.element_id not in present_ids
                if left != row.left:
                    row.left = left
                    for c in range(len(self.columns)):
                        result.keys.add((r, c))
        self.clear_history()
        return result

    def mark_conflicts(self, conflicts):
        """Mark items as conflicts: {item key: current model text}."""
        result = Result()
        for item in self.save_items():
            if item["key"] not in conflicts:
                continue
            message = (u"Changed in the model to '{0}' since you edited it. "
                       u"Skipped unless you choose to keep your values."
                       .format(conflicts[item["key"]]))
            for r in item["rows"]:
                key = (r, item["col"])
                self.edits[key] = self.edits[key].copy(state=CONFLICT,
                                                       message=message)
                result.keys.add(key)
        return result

    # ----- refresh ----------------------------------------------------------

    def carry_edits_from(self, old):
        """Re-apply `old` model's edits to this freshly read model.

        Edits whose model value is unchanged carry over as they were; edits
        whose model value changed become conflicts. Returns (kept, conflicts,
        dropped) counts.
        """
        rows_by_uid = dict((row.unique_id, r) for r, row in enumerate(self.rows))
        cols_by_field = dict((col.field_id, c)
                             for c, col in enumerate(self.columns))
        kept = conflicts = dropped = 0
        for (r, c), edit in old.edits.items():
            new_r = rows_by_uid.get(old.rows[r].unique_id)
            new_c = cols_by_field.get(old.columns[c].field_id)
            if new_r is None or new_c is None or self.lock_reason(new_r, new_c):
                dropped += 1
                continue
            cell = self.cell(new_r, new_c)
            if V.values_equal(cell.kind, cell.raw, edit.base_raw):
                self.edits[(new_r, new_c)] = edit.copy()
                kept += 1
            else:
                self.edits[(new_r, new_c)] = edit.copy(
                    state=CONFLICT,
                    message=(u"Changed in the model to '{0}' since you edited "
                             u"it. Skipped unless you choose to keep your "
                             u"values.".format(cell.text)))
                conflicts += 1
        return kept, conflicts, dropped
