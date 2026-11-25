# pyRevit.FlyLowBeTools

In-house pyRevit tools for Revit 2025 (pyRevit 6.4, IronPython 2.7), packaged as one extension: **FlyLowBeTools**.

| Tool | Panel | What it does | Docs |
| --- | --- | --- | --- |
| Valet Lite (v2.2.0) | Library | Family browser: search office libraries with thumbnails, load only the types you need, place them or drag them into a view | [docs/valet-lite.md](docs/valet-lite.md) |
| Schedule Master (v2.0.0) | Schedules | Edit a schedule in an Excel-style grid (paste, fill down, delete rows, undo) and save as one reviewed Revit undo step, safely in workshared models | [docs/schedule-master.md](docs/schedule-master.md) |
| Rename&Dup (v1.1.0) | Views | Duplicate and rename views, sheets, legends and schedules in one window: prefix, suffix, find and replace, or a full rename with tokens and a counter, with a live clash-checked preview | [docs/rename-dup.md](docs/rename-dup.md) |
| NoMoreCopy1 (v1.1.1) | Views | Toggle: duplicate one view or sheet and a rename box pops up (a sheet's views too), so "Copy 1" names never stick | [docs/no-more-copy1.md](docs/no-more-copy1.md) |

## Install

The repo root is the pyRevit extension, so pyRevit can install it straight from GitHub and keep it up to date.

1. Open a Command Prompt and run:

   ```
   pyrevit extend ui FlyLowBeTools https://github.com/aaronjmccauley/pyRevit.FlyLowBeTools.git --branch=main
   ```

   pyRevit clones the repo into its extensions folder as `FlyLowBeTools.extension` (add `--dest="<folder>"` to put it somewhere else).
2. **Private repo:** add `--username=<your GitHub user> --password=<token>`. Use a GitHub [fine-grained personal access token](https://github.com/settings/personal-access-tokens) with read-only **Contents** access to this repo only. pyRevit may save the token with the extension's settings so it can pull updates, so don't use a broader token.
3. Click pyRevit → **Reload** (or restart Revit). A **FlyLowBeTools** tab appears.
4. **Update at startup:** pyRevit → Settings → Core Settings, turn on **Check for updates at startup** and **Automatically update**, then **Save Settings and Reload**. From the command line: `pyrevit configs checkupdates enable` and `pyrevit configs autoupdate enable`.

To update by hand: pyRevit → **Update**, or `pyrevit extensions update FlyLowBeTools`. Reload afterwards: Valet Lite and Schedule Master keep their code in memory while their windows are open.

## Layout

```
                                  the repo root is the extension; pyRevit loads only
                                  FlyLowBeTools.tab/, lib/ and startup.py
FlyLowBeTools.tab/
  Library.panel/ValetLite.pushbutton/
  Schedules.panel/Schedule Master.pushbutton/
  Views.panel/RenameDup.pushbutton/
  Views.panel/NoMoreCopy1.smartbutton/
startup.py                        runs when pyRevit loads (starts NoMoreCopy1's listener)
lib/flylow_ui/                    shared UI palette and WPF theme, importable by every tool
lib/flylow_rename/                shared rename engine (rules, tokens, sheet numbers)
lib/flylow_nomorecopy/            NoMoreCopy1: duplicate detection, rename form, listener
docs/                             one page per tool
  handoffs/                       dated coding-session handoffs (YYYY.MM.DD Handoff - <Topic>.md)
  ui-standards.md                 house look: colours, magenta icons, tagline
tests/<tool>/                     pytest suites for pure-Python code
dev/                              developer scripts (icon generator)
```

Add a new tool as a pushbutton folder under a panel, with its docs in `docs/` and any tests in `tests/<tool>/`. New tools follow [docs/ui-standards.md](docs/ui-standards.md).

## Development

To work on the code and try it in Revit, clone into a folder named `FlyLowBeTools.extension` (pyRevit only loads folders ending in `.extension`) and add its **parent** folder in pyRevit → Settings → **Custom Extension Directories**:

```
git clone https://github.com/aaronjmccauley/pyRevit.FlyLowBeTools.git FlyLowBeTools.extension
```

Don't have both this and the `extend ui` install loaded at once: the tab would appear twice.

Install the dev requirements:

```bash
pip install -r requirements-dev.txt
```

Run every tool's tests:

```bash
python3 -m pytest
```

## Versions and history

Tools are versioned separately. Tags are prefixed with the tool name (`schedule-master-v2.0.0`, `valet-lite-v2.2.0`, `rename-dup-v1.1.0`, `nomorecopy1-v1.0.0`; Schedule Master's tags up to v1.2.0 use its old name, `schedule-editor-v1.2.0`). Each tool keeps its original history: Valet Lite came from `aaronjmccauley/Valet-Lite` and Schedule Master (then Schedule Editor) from its own repository.
