# Schedule Master

A pyRevit tool that opens a Revit schedule in an Excel-style grid beside the model. You can paste ranges from Excel, fill down, delete rows, undo, then review and save everything as **one Revit undo step**. It works in workshared models: it saves what it can and explains anything it skips.

Targets Revit 2025, pyRevit 6.4, IronPython 2.7. Version 2.0.0. It was called Schedule Editor up to v1.2.0.

## Install

Schedule Master ships as part of the FlyLowBeTools extension (see the repo README). It's the `FlyLowBeTools.tab/Schedules.panel/Schedule Master.pushbutton` folder, which contains its own `schedule_master` package. To use it in another extension, copy that one folder into a panel there.

Then click pyRevit → **Reload**. After updating the files, always reload, because pyRevit keeps the tool's code in memory while Revit runs.

Upgrading from Schedule Editor: pulling the repo replaces the old button. The remembered window size resets once, because pyRevit stores settings under the tool's name.

## Use

1. Open a schedule, or select one in the Project Browser, and click **Schedule Master**. Pick any schedule from the dropdown (type to filter, Enter to open).
   - **Sync** (next to the dropdown, off by default) makes the editor follow Revit: whichever schedule becomes the active view loads, asking first if you have unsaved edits. Turning it on jumps to the active schedule. The editor remembers your choice.
2. Edit in the grid:
   - Type to replace a cell, or press F2 to edit it.
   - Ctrl+C / Ctrl+V copies and pastes, including to and from Excel.
   - Ctrl+D fills down and Ctrl+R fills right. You can also drag the small square at the bottom-right corner of the selection, as in Excel. It follows Excel's series rules:
     - Text ending in a number counts up: `D-101` → D-102, D-103. Leading zeros are kept.
     - Two or more cells with a steady step continue it: 10, 15 → 20, 25.
     - A single plain number copies.
     - Anything else repeats.
     - Dragging up or left counts down.
     - Hold **Ctrl** as you release to switch between copy and series.
   - **Delete on cells** clears text cells.
   - **Delete on whole rows** marks those elements for deletion. Click a row header to select a row (Shift- or Ctrl-click for more). Marked rows are struck through and locked. Press Delete again, or Ctrl+Z, to restore them. Nothing is deleted until you save.
   - Ctrl+Z / Ctrl+Y undo and redo, edits and deletion marks alike.
3. Click **Save & Update** (Ctrl+S). The review lists every change, deletion, conflict and skip before anything is written. If Revit would delete other elements along with the marked rows (a wall's doors, a door's tags), a warning names them first.
4. Saved cells lose their tint. Deleted rows disappear (the grid reloads, keeping your other unsaved edits). Skipped cells stay orange and skipped deletions stay struck through; hover over one to see why.

The bottom-left corner of the window always shows the keys for what you have selected (for example, `Del delete rows · Ctrl+Z undo` when whole rows are selected). Hover the **?** beside it for the full list.

### Itemize every instance

The **Itemize every instance** checkbox starts out matching the schedule's own Revit setting.

- **On:** one row per element.
- **Off:** elements that share every sort/group value share one row, as Revit shows them. The row header shows how many elements a row holds, and a Count column shows the same number. Cells whose elements differ show `<varies>`.
  - Typing or pasting into a shared row writes that value to every element in it.
  - Copying or filling from a `<varies>` cell is skipped, so it never writes the placeholder.
  - Deleting a shared row marks every element in it.
  - Elements locked inside a shared row (read-only, in a model group) are left unchanged; the tooltip says how many.

The checkbox only changes the editor's view; the Revit schedule keeps its own setting. Your edits are kept when you switch back and forth.

Other controls:

- **Filter rows** narrows the grid without changing the model.
- **Refresh** (F5) reloads values from the model and keeps your unsaved edits and deletion marks.
- Double-click a row header to select and zoom to that element (or every element of a shared row) in Revit.

**Cell colours:** blue = edited · grey = locked (still readable; hover for the reason). Calculated and related-element columns (formulas, Room fields) show the values the schedule displays, wherever a row can be matched to its element without doubt · purple = owned by someone else · red = invalid · amber = conflict (the model changed since you edited) · orange = skipped at the last save · muted red, struck through = marked for deletion.

**Lengths:** type them as you would in Revit (`3'-6"`, `42"`, `1067 mm`). A bare number is read in project units: `42` means 42 feet, just as in Revit. The review flags any length that changes by more than 10×.

**Type parameters:** editing a type value changes every row of that type, and every instance of the type in the model.

## Safety

- Nothing is written until you confirm the review. A save is one Revit undo step, so one Ctrl+Z in Revit undoes all of it, deletions included.
- Deleting skips pinned elements and members of model groups; unpin or edit the group in Revit first. The review counts anything else Revit deletes with the marked rows.
- In workshared models, edited elements are checked out (borrowed) at save time. Anything owned by someone else, or changed in central, is skipped with a reason. After large saves the tool suggests Synchronize with Central, but it never syncs on its own.
- If Revit rejects one element (for example, a Room offset error), only that element is skipped. The rest are still saved.
- The tool only writes to the document it opened on. If you switch to another document, editing pauses.

## If something goes wrong

Errors appear in the yellow banner. Full details go to the pyRevit output window. Copy the banner text, or the output window text, into the conversation and we'll fix it.

## Development

The code is split in two:

- **Pure Python** (`config`, `values`, `clipboard`, `series`, `table_model`, `hints`, `review_text`) imports no .NET and is tested with pytest under CPython 3.
- **Revit and UI** (`revit_*`, `bridge`, `doc_watch`, `ui/`) only runs inside Revit.

Run the tests (from the repo root) and regenerate the icons with:

```bash
pip install -r requirements-dev.txt
```

```bash
python3 -m pytest
```

```bash
python3 dev/make_schedule_master_icon.py
```

## Known limits (v1)

- Key schedules, sheet and view lists, material takeoffs and other special schedules are not listed.
- Element-reference parameters (Level, Phase…), calculated fields and fields from related elements (Room, host) are read-only.
- Linked-model elements are not shown.
- Closing the window or switching schedules with unsaved edits offers discard or cancel; save first if you want to keep them.
- With Itemize off, rows group by the text of the schedule's sort/group fields. Hidden sort fields that read from a related element (Room, host) don't take part, so grouping can differ slightly from Revit's in that case.
- In a one-column schedule, selecting a cell selects the whole row, so Delete marks the row rather than clearing the cell.
