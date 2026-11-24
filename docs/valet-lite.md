# Valet Lite

A pyRevit family browser. It shows your office family libraries as a thumbnail grid you can search, then loads only the types you pick: you can load them, load and place them, or drag them straight into a view.

Targets Revit 2025, pyRevit 6.4, IronPython 2.7. Version 2.3.0. It's a script plus one small helper module, with nothing to install.

## Install

Valet Lite ships as part of the FlyLowBeTools extension (see the repo README). It's the `FlyLowBeTools.tab/Library.panel/ValetLite.pushbutton` folder. To use it in another extension, copy that one folder into a panel there.

Then click pyRevit → **Reload**.

## First run

1. **Shift-click** the Valet Lite button to open **Settings**. (Or click it and choose **Settings...**.)
2. Click **Add folder...** and pick a family library. Add as many as you like. Subfolders are included.
3. Close Settings and click the button. The first open of a library reads every family in the background, and tiles appear as they're read. Later opens only re-read new or changed families.

## Use

- **Search** matches every word you type against the family name, Revit category, folder path, OmniClass number and type names. For example, `door 36` finds door families with a 36" type.
  - **Just start typing** while Valet Lite is the active window: the keys go to the search box from anywhere in the window (the tile grid, the types list, a dropdown). Typing inside another text box stays there.
  - **Esc** clears the search, wherever the focus is.
  - **Enter** runs Load + Place on the selected family.
- The **category** and **library** dropdowns narrow the grid. The category list only shows categories that exist in the chosen library.
- **Click a tile** to see its types on the right. Pick one or several with Ctrl/Shift.
- **Get it into the model:**
  - **Drag** the tile, or the large picture on the right, into a view. Only the picked types are loaded, and placement starts with the first one.
  - **Load** loads the picked types without placing.
  - **Load + Place** loads them and starts placing the first one.
  - With no types picked, the whole family is loaded.
- **Show in folder** opens the family's folder in Explorer.
- The **Size** slider sets the thumbnail size.

**Type catalogs.** If a family has a type catalog (`Door.txt` next to `Door.rfa`), its types come from the catalog. You must pick at least one, and only those are loaded. Type names containing inch marks (`24" Base`) are read correctly.

**Already loaded families.** If the family is already in the project, it is reloaded and existing parameter values are kept.

**Custom thumbnails.** Put an image with the same name next to the family (`Door.png`, `.jpg` or `.jpeg` beside `Door.rfa`) and Valet Lite shows it instead of Revit's embedded preview. The library itself is never changed.

**Skipping folders.** Keep archives and old versions out of the browser without moving them. In Settings:

- **Untick folders in the tree.** Pick a library on the left, and its folders appear on the right. Untick a folder to skip it and everything inside it. The tree loads one level at a time as you expand it, so big network libraries open quickly.
- **Skip folders named…** skips any folder whose whole name matches, at any depth, in every library. Example: `Archive, Superseded`.
- **Skip folders containing…** skips any folder whose name contains the text. Example: `old` skips `_old` and `Old Families`.

Separate entries with commas; case doesn't matter. Folders a rule skips show greyed out in the tree, with the reason on hover. Skipped folders are never scanned, which also speeds up scans of big libraries, and their families drop out of the browser as soon as you close Settings.

**Theme.** In Settings, choose Match Revit (the default), Match Windows, Light or Dark.

## Where things are kept

- **Library folders, skipped folders and rules, theme, thumbnail size and window position:** pyRevit's config, under `ValetLite`.
- **Indexes and cached thumbnails:** `%APPDATA%\ValetLite`. There is one index per library.
- Revit backup files such as `Door.0003.rfa` are skipped.

## If something goes wrong

- **A library looks stale or thumbnails are wrong:** open Settings, select the library and click **Rebuild index**. Every family is re-read in the background.
- **A family is missing:** check whether its folder is skipped in Settings (unticked, or caught by a "named" or "containing" rule).
- **Changes to the tool don't show up:** click pyRevit → Reload. Valet Lite keeps its window, and its code, alive while Revit runs.
- **"Loaded, but can't be placed in this view":** the family loaded fine. Switch to a view that can host it (for example a plan for doors) and place it from the Project Browser.

## Development

`valet_folders.py` holds the folder-skipping rules and the folder walk as pure Python, tested with pytest under CPython 3 (`tests/valet_lite/`). Everything else is in `script.py` and runs only inside Revit.

```bash
python3 -m pytest tests/valet_lite
```

## Related

Valet Lite is the pyRevit-only sibling of [Valet](https://github.com/aaronjmccauley/Valet), the planned standalone app with a separate index and a thin Revit add-in.
