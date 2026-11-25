# NoMoreCopy1

Rename a duplicate the moment you make it. While NoMoreCopy1 is on, duplicating one view or sheet pops up a small rename box: type the name, press Enter, keep working. "Level 1 Copy 1" never makes it into the model.

Targets Revit 2025, pyRevit 6.4, IronPython 2.7. Version 1.1.1.

## Install

NoMoreCopy1 is part of the FlyLowBeTools extension (see the repo README). The toggle is the **NoMoreCopy1** button on the **Views** panel, next to Rename&Dup, in `FlyLowBeTools.tab/Views.panel/NoMoreCopy1.smartbutton`. The listener starts from the extension's `startup.py` each time pyRevit loads.

After pulling an update, click pyRevit → **Reload**.

## Use

1. **Turn it on or off** with the NoMoreCopy1 button. The icon shows the state (twin sheets; a slash through them means off). The state is remembered between Revit sessions. It starts on.
2. **Duplicate one view or sheet** as usual: right-click in the Project Browser, or View → Duplicate View. All duplicate types work: Duplicate, With Detailing, As Dependent, and the sheet duplicate options.
3. **The rename box appears** once Revit has made the copy, right at the mouse pointer: where you right-clicked Duplicate (or, for a sheet, by the OK of Revit's Duplicate Sheet box), so your eyes are already on it. It stays on that monitor and flips left or up near an edge. If you started the duplicate from the keyboard, it opens centred on Revit instead.
   - **View, legend or schedule:** one **Name** box, filled with Revit's name and selected, so typing replaces it.
   - **Sheet:** **Number** and **Name**, both filled in. The cursor starts in Name.
4. **Enter** renames. **Esc** (or **Keep name**) keeps the copy with Revit's name. The copy itself is never undone.

Duplicating several items at once shows no box: that's [Rename&Dup](rename-dup.md)'s job. Undo and redo never show it either.

### Views copied with a sheet

When a sheet is duplicated with its views, the views are renamed too. The box lists them under **Views copied with the sheet**:

- **Suffix** follows what you add after the sheet's name. Rename "Plans" to "Plans - Option B" and the suffix becomes " - Option B", so "Level 1 Copy 1" becomes "Level 1 - Option B".
- Type your own suffix to use it instead. Each view's name can also be typed over; a typed name stays put.
- With no suffix, the views keep Revit's names.

This naming default is a first choice and may change after testing.

## Checks

Rename stays greyed out, and a line under the box says why, while:

- a name or number is empty, or contains a backslash, colon, braces, square brackets, pipe, semicolon, angle brackets, question mark, backtick or tilde;
- another view of the same type already has the name (a floor plan and a ceiling plan may share one; legends and schedules are checked among themselves). Capitals are ignored, as in Revit;
- another sheet already has the number (sheet names may repeat);
- two views copied with the sheet would get the same name.

## How it runs

- **Spotting a duplicate.** NoMoreCopy1 binds Revit's Duplicate commands, so it knows when one starts, in any Revit language. A duplicate command it couldn't bind is still caught when the transaction name contains "Duplicate" (English Revit). Changes made by Rename&Dup and by NoMoreCopy1 itself are ignored.
- **Waiting for Revit.** The model is read-only while Revit reports a change, so NoMoreCopy1 only notes the new view or sheet, then shows the box once Revit is idle and the command has finished. If the copy is gone by then (a quick Ctrl+Z), or you've switched to another model, nothing appears.
- **Undo.** The rename is its own step, "NoMoreCopy1: rename". Ctrl+Z undoes the rename first, then the duplicate.
- **Cost.** One handler, loaded once. Turning the toggle off unsubscribes it completely.
- **Errors** are logged and never block the duplicate. If Revit refuses a name, a message lists it and the rest of the rename is kept.
- **Seeing what it sees.** Turn on pyRevit's debug mode (pyRevit → Settings) and the log shows, for each change, the operation, the transaction names and the added views. Which commands got bound is logged at startup.

## Where things are kept

- **On/off state:** pyRevit's config, section `NoMoreCopy1`, key `enabled`.

## If something goes wrong

- **No box after a duplicate:** check the button shows on. Turn on debug mode and duplicate again; the log shows whether the change was seen and what was added.
- **The box opens far from the pointer:** turn on debug mode, duplicate again, and look in the log for two lines: `NoMoreCopy1: anchor=(x, y) keyboard=... armed=...` (where the pointer was as the duplicate landed, and whether a held key made it centre) and `NoMoreCopy1: place anchor=... size=... work=... -> (x, y) moved=... now=...` (the monitor area it used and where the box ended up).
- **The box appears twice after a pyRevit Reload:** it shouldn't (Reload stops the old listener). Restart Revit and report it.
- **Other errors:** pyRevit → Settings → Logging.

## Code layout

- `startup.py`: starts the listener.
- `FlyLowBeTools.tab/Views.panel/NoMoreCopy1.smartbutton/`: the toggle (`script.py`), its icons.
- `lib/flylow_nomorecopy/`
  - `detect.py`: is a change a duplicate, and what to rename. Pure Python, tested.
  - `names.py`: the rename form: suggested names, suffix, checks. Pure Python, tested. Uses `flylow_rename` for the character checks and " Copy 1" stripping.
  - `placement.py`: where the box opens. Pure Python, tested.
  - `screen.py`: pointer position, held keys, monitor working area and DPI from Win32.
  - `listener.py`: command bindings, DocumentChanged, the ExternalEvent.
  - `revit.py`: reads names, writes the rename.
  - `dialog.py`, `rename_dialog.xaml`: the box.
  - `toggle.py`: on/off state shared by the button and the listener.
- `tests/no_more_copy1/`: tests.
- `dev/make_nomorecopy1_icon.py`: draws the icons.

## Not yet tested in Revit

- Opening at the pointer: on two monitors with different scaling, near the taskbar, and after a keyboard shortcut (should centre). A shortcut is detected by a key still being held as the command starts, which is best effort: a very quick key tap may read as a mouse start and open the box at wherever the pointer is.

- Which `PostableCommand` duplicate members exist in Revit 2025 and bind (the log says at startup). Anything unbound relies on the "Duplicate" name fallback.
- Transaction names and added elements for each duplicate type, including the sheet options.
- Whether Reload Latest or Sync raises a change with other people's new views (it shouldn't match: no Duplicate command, and its transaction name doesn't say Duplicate).
