# Schedule Editor

A pyRevit tool that opens a Revit schedule in an Excel-style grid beside the model. You can paste ranges from Excel, fill down, undo, then review and save everything as **one Revit undo step**. It works in workshared models: it saves what it can and explains anything it skips.

Targets Revit 2025, pyRevit 6.4, IronPython 2.7. Version 1.2.0.

## Install

Schedule Editor ships as part of the FlyLowBeTools extension (see the repo README). It's the `FlyLowBeTools.tab/Schedules.panel/Schedule Editor.pushbutton` folder, which contains its own `schedule_editor` package. To use it in another extension, copy that one folder into a panel there. If you installed the spike earlier, delete its `ScheduleEditor.pushbutton` folder.

Then click pyRevit → **Reload**. After updating the files, always reload, because pyRevit keeps the tool's code in memory while Revit runs.

## Use

1. Open a schedule, or select one in the Project Browser, and click **Schedule Editor**. The editor follows Revit: switch to another schedule in Revit and it loads that one, asking first if you have unsaved edits. You can also pick any schedule from the dropdown (type to filter, Enter to open).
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
   - Delete clears text cells.
   - Ctrl+Z / Ctrl+Y undo and redo.
3. Click **Save & Update** (Ctrl+S). The review lists every change, conflict and skip before anything is written.
4. Saved cells lose their tint. Skipped cells stay orange; hover over one to see why.

Other controls:

- **Filter rows** narrows the grid without changing the model.
- **Refresh** (F5) reloads values from the model and keeps your unsaved edits.
- Double-click a row header to select and zoom to that element in Revit.

**Cell colours:** blue = edited · grey = locked (still readable; hover for the reason). Calculated and related-element columns (formulas, Room fields) show the values the schedule displays, wherever a row can be matched to its element without doubt · purple = owned by someone else · red = invalid · amber = conflict (the model changed since you edited) · orange = skipped at the last save.

**Lengths:** type them as you would in Revit (`3'-6"`, `42"`, `1067 mm`). A bare number is read in project units: `42` means 42 feet, just as in Revit. The review flags any length that changes by more than 10×.

**Type parameters:** editing a type value changes every row of that type, and every instance of the type in the model.

## Safety

- Nothing is written until you confirm the review. A save is one Revit undo step, so one Ctrl+Z in Revit undoes all of it.
- In workshared models, edited elements are checked out (borrowed) at save time. Anything owned by someone else, or changed in central, is skipped with a reason. After large saves the tool suggests Synchronize with Central, but it never syncs on its own.
- If Revit rejects one element (for example, a Room offset error), only that element is skipped. The rest are still saved.
- The tool only writes to the document it opened on. If you switch to another document, editing pauses.

## If something goes wrong

Errors appear in the yellow banner. Full details go to the pyRevit output window. Copy the banner text, or the output window text, into the conversation and we'll fix it.

## Development

The code is split in two:

- **Pure Python** (`config`, `values`, `clipboard`, `table_model`) imports no .NET and is tested with pytest under CPython 3.
- **Revit and UI** (`revit_*`, `bridge`, `doc_watch`, `ui/`) only runs inside Revit.

Run the tests (from the repo root) and regenerate the icons with:

```bash
pip install -r requirements-dev.txt
```

```bash
python3 -m pytest
```

```bash
python3 dev/make_icons.py
```

## Known limits (v1)

- Key schedules, sheet and view lists, material takeoffs and other special schedules are not listed.
- Element-reference parameters (Level, Phase…), calculated fields and fields from related elements (Room, host) are read-only.
- Linked-model elements are not shown.
- Closing the window or switching schedules with unsaved edits offers discard or cancel; save first if you want to keep them.
