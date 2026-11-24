# pyRevit.FlyLowBeTools

In-house pyRevit tools for Revit 2025 (pyRevit 6.4, IronPython 2.7), packaged as one extension: **FlyLowBeTools**.

| Tool | Panel | What it does | Docs |
| --- | --- | --- | --- |
| Valet Lite (v2.2.0) | Library | Family browser: search office libraries with thumbnails, load only the types you need, place them or drag them into a view | [docs/valet-lite.md](docs/valet-lite.md) |
| Schedule Master (v2.0.0) | Schedules | Edit a schedule in an Excel-style grid (paste, fill down, delete rows, undo) and save as one reviewed Revit undo step, safely in workshared models | [docs/schedule-master.md](docs/schedule-master.md) |
| Rename&Dup (v1.0.0) | Views | Duplicate and rename views, sheets, legends and schedules in one window: prefix, suffix, find and replace, or a full rename with tokens and a counter, with a live clash-checked preview | [docs/rename-dup.md](docs/rename-dup.md) |
| Schedule Editor (v1.2.0) | Schedules | Edit a schedule in an Excel-style grid (paste, fill down, undo) and save as one reviewed Revit undo step, safely in workshared models | [docs/schedule-editor.md](docs/schedule-editor.md) |

## Install

1. Clone or download this repo anywhere, for example `O:\Employee Folders\<you>\pyRevit\pyRevit.FlyLowBeTools`.
2. In pyRevit → Settings → **Custom Extension Directories**, add the repo folder (the one that contains `FlyLowBeTools.extension`).
3. Click pyRevit → **Reload**. A **FlyLowBeTools** tab appears.

To update, pull or re-download, then reload pyRevit. Reloading matters: Valet Lite and Schedule Editor keep their code in memory while their windows are open.

## Layout

```
FlyLowBeTools.extension/          the pyRevit extension (only this is loaded by pyRevit)
  FlyLowBeTools.tab/
    Library.panel/ValetLite.pushbutton/
    Schedules.panel/Schedule Master.pushbutton/
  lib/flylow_ui/                  shared UI palette, importable by every tool
    Schedules.panel/Schedule Editor.pushbutton/
    Views.panel/RenameDup.pushbutton/
  lib/flylow_ui/                  shared UI palette and WPF theme, importable by every tool
  lib/flylow_rename/              shared rename engine (rules, tokens, sheet numbers)
docs/                             one page per tool
  handoffs/                       dated session handoff notes (YYYY.MM.DD Handoff - <Tool>.md)
  ui-standards.md                 house look: colours, magenta icons, tagline
tests/<tool>/                     pytest suites for pure-Python code
dev/                              developer scripts (icon generator)
```

Add a new tool as a pushbutton folder under a panel, with its docs in `docs/` and any tests in `tests/<tool>/`. New tools follow [docs/ui-standards.md](docs/ui-standards.md).

## Development

Install the dev requirements:

```bash
pip install -r requirements-dev.txt
```

Run every tool's tests:

```bash
python3 -m pytest
```

## Versions and history

Tools are versioned separately. Tags are prefixed with the tool name (`schedule-master-v2.0.0`, `valet-lite-v2.2.0`; Schedule Master's tags up to v1.2.0 use its old name, `schedule-editor-v1.2.0`). Each tool keeps its original history: Valet Lite came from `aaronjmccauley/Valet-Lite` and Schedule Master (then Schedule Editor) from its own repository.
Tools are versioned separately. Tags are prefixed with the tool name (`schedule-editor-v1.0.0`, `valet-lite-v2.2.0`, `rename-dup-v1.0.0`). Each tool keeps its original history: Valet Lite came from `aaronjmccauley/Valet-Lite` and Schedule Editor from its own repository.
