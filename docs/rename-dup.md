# Rename&Dup

Duplicate and rename Project Browser items in one window. Tick the views, sheets, legends or schedules you want, choose how Revit should copy them, set the naming rules, check the live preview and click **Duplicate**. It can also rename items without copying them.

The usual job takes three steps: select items in the Project Browser, open Rename&Dup, type a suffix, then click Duplicate. The window remembers your last settings, so a repeat job is open and click.

Targets Revit 2025, pyRevit 6.4, IronPython 2.7. Version 1.1.0.

## Install

Rename&Dup is part of the FlyLowBeTools extension (see the repo README). It's the **Rename&Dup** button on the **Views** panel, in the folder `FlyLowBeTools.tab/Views.panel/RenameDup.pushbutton`. It uses two shared packages from the extension's `lib/` folder: `flylow_rename` (the rename engine) and `flylow_ui` (colours and theme).

After pulling an update, click pyRevit → **Reload**.

## Use

```
┌ Rename&Dup ─────────────────────────────────────────────────────────┐
│ Mode [Duplicate|Rename only]                                        │
├──────────────────────┬──────────────────────────────────────────────┤
│ ITEMS                │ DUPLICATE OPTIONS                            │
│ [Filter by name   ]  │  Copies of each [3]                          │
│ [All kinds ▾] ☑Ticked│  Views   (•) Duplicate ( ) Detailing ( ) Dep │
│ ☑ Level 1 - Plan     ├──────────────────────────────────────────────┤
│ ☑ Level 2 - Plan     │ RENAME  [Views|Sheet number|Sheet name|...]  │
│ ☑ A101 - Plans       │ Groups*  │ Prefix [OPT {#} ] Suffix [      ] │
│                      │ Main · 4 │ Find [    ] Replace [    ]        │
│                      │ Opt B · 2│ ☐ Full [{name}     ] [Insert token]│
│                      │ [name][x]│ Case [Keep] ☑ Remove " Copy 1"    │
│                      │          │ Counter {#} [Letters A B C] start 1│
│                      ├──────────────────────────────────────────────┤
│                      │ PREVIEW [New group from selection] [Rows ▾]  │
│                      │  Type · Original · New · Group · Option · …  │
├──────────────────────┴──────────────────────────────────────────────┤
│ 6 to create · 1 name clash   [Fix name clashes] [Cancel] [Duplicate]│
└───────────────────────────────────────────────────── Fly Low, Be Cool┘
  * The Groups list shows only once you've made a group.
```

1. **Pick items.** Anything selected in the Project Browser opens ticked, with **Ticked only** switched on. Viewports selected on a sheet tick their views. With nothing selected, the list shows every item, unticked.
   - Type in the filter box to search names. The kind dropdown narrows the list to views, sheets, legends or schedules.
   - Select several rows and press **Space** to tick or untick them together. **Tick shown** and **Untick shown** act on the list as it's filtered.
2. **Choose the mode.** **Duplicate** makes copies; **Rename only** renames the ticked items themselves.
3. **Duplicate options.** **Copies of each** (1 to 50) makes several copies of every item. Below it, only the kinds you've ticked show up.
   - **Views, legends and schedules:** Duplicate, With Detailing or As Dependent. A row that Revit can't copy that way (for example a drafting view as dependent) is marked *Skipped* and doesn't stop the rest.
   - **Sheets:** Empty sheet or With sheet detailing, and **Placed views:** don't copy, Duplicate, With Detailing or As Dependent. Copying placed views always copies the sheet's detailing too, because Revit requires it. Legends and schedules aren't copied; the new sheet shows the same ones.
   - **One row different:** select rows in the preview and pick an option from **Selected rows**.
4. **Set the rename rules.** The preview updates as you type. The tabs give each kind its own rules:
   - **Views:** views, legends and schedules.
   - **Sheet number** and **Sheet name:** sheets, separately.
   - **Views on sheets:** views copied with a sheet. By default they get the same suffix as the sheet name; untick that to give them their own rules.
5. **Give some rows different rules (groups).** See [Groups and typed names](#groups-and-typed-names).
6. **Check the preview.** Rows are coloured by status; hover over a row to see why. **Duplicate** (or **Rename**) stays greyed out until nothing is invalid or clashing. **Fix name clashes** adds (2), (3) ... to clashing names.
7. **Run.** The window closes, the changes are made, and a summary lists anything that didn't work. **Ctrl+Z** undoes the whole batch.

## Rename rules

Rules run in this fixed order, which is also shown under the rules:

1. **Start from** the original name, or from the **Full** pattern if it's ticked.
2. **Remove " Copy 1"** strips the ending Revit adds to copies (on by default).
3. **Find / Replace.** Matching ignores capitals unless **Match case** is ticked. Leave Replace empty to delete the found text.
4. **Prefix / Suffix** are added.
5. **Case:** Keep, UPPER, Title (first letter of each word; acronyms like HVAC are left alone) or lower.

### Tokens

Tokens work in the Full pattern, Prefix, Suffix and Replace boxes. Use **Insert token** to put one where the cursor is in the last box you typed in.

| Token | Value |
| --- | --- |
| `{name}` | original name (after Remove " Copy 1") |
| `{#}` | counter |
| `{level}` | the view's level |
| `{number}`, `{sheetname}` | for a sheet, its own number and name. For a view, the sheet it's placed on. In **Views on sheets** rules, the *new* sheet. |
| `{template}` | the view template's name |
| `{param:Name}` | any parameter, e.g. `{param:Title on Sheet}` |

A token with no value for an item (a drafting view has no level) or a misspelled token marks that row *Invalid*, so nothing is ever silently left blank.

**Counter `{#}`.** With **Copies of each** above 1, it counts the copies of each item. Otherwise it counts down the list. The counter row under the rules sets:
- **Style:** Numbers (1 2 3), Letters (A B C or a b c), or **My list**: your own values separated with commas, e.g. `Existing, Demo, New`. Copy 1 gets the first value, copy 2 the second, and so on. A list that's too short marks the extra rows *Invalid*.
- **Start** and **step.** For letters and lists, start 1 means A or the first value.
- **Digits** (numbers only): 3 gives 001.

For example, three copies with prefix `OPT {#} ` and Letters give OPT A, OPT B, OPT C, all from one rule set. The counter is shared by every group.

**Regular expressions.** Click **Advanced** and tick **Find uses regular expressions**. Use `\1`, `\2` in Replace for captured groups. An invalid pattern marks the rows *Invalid*, and hovering over a row shows the error.

### Sheet numbers

Every sheet number in a project must be different. After the number rules run, a number that's already taken is changed using **If taken**:

| Mode | A101 becomes |
| --- | --- |
| Add a letter (default) | A101a, A101b ... |
| Add a point | A101.1, A101.2 ... |
| Next number | A102, or the next free one (A099 becomes A100) |

## Groups and typed names

Most jobs need only one rule set: use the counter to tell copies apart. When some rows need different rules, use groups.

- **Make a group:** select rows in the preview (Ctrl or Shift for several) and click **New group from selection**. The rows move to the new group, which starts with a copy of the current rules. Name it in the box under the list (e.g. Option B).
- **Groups list:** appears beside the rules once there's more than one group. It shows each group and how many rows it has, and scrolls, so many groups fit. Click a group to edit its rules. Clicking a single row in the preview also picks its group. The preview's **Group** column shows which group each row uses.
- **Delete** removes the selected group; its rows go back to **Main**.
- Each group has its own Views, Sheet number, Sheet name and Views on sheets rules. Views copied with a sheet follow their sheet's group unless you put them in a group themselves.
- **Main** is remembered between sessions; extra groups and typed names last until the window closes.

**Typed names.** For a one-off, double-click a name in the preview's **New** column and type over it. The name is still checked for invalid characters and clashes, the Group column shows *Typed*, and the name stays even if you change the rules. Clear it (or type the rules' name back) to return to the rules. Sheets can't be typed; put them in a group instead.

## Checks

- Names and numbers can't be empty or contain a backslash, colon, braces, square brackets, pipe, semicolon, angle brackets, question mark, backtick or tilde.
- View names must be unique within their view type (two floor plans can't share a name; a floor plan and a ceiling plan can). Legend names must be unique among legends, and schedule names among schedules. Comparisons ignore capitals.
- **Rename only:** an item can take a name another ticked item is giving up, so names can be swapped. In a workshared model, items owned by someone else are marked *Owned* and skipped.

Status colours follow the house meanings (`flylow_ui.palette.STATE_MEANINGS`): invalid, conflict (a name clash), skipped and owned. *No change* rows are greyed out and left alone.

## Hover help

Every option, rule box and token has a short tooltip. Tooltips appear after about one second, so they don't pop up while the mouse is just passing, and stay up for 20 seconds. The timing is set once for every FlyLowBeTools window in `flylow_ui/theme.py` (`TOOLTIP_DELAY_MS`).

## How it runs

- The window only plans. Nothing changes until you click Duplicate or Rename.
- The batch is one Revit transaction group, so one Ctrl+Z undoes it. Each item gets its own transaction inside it: a failure rolls back that item only and appears in the summary.
- Revit warnings during the batch are dismissed rather than shown as pop-ups. Errors roll the item back.
- Sheets are copied with `ViewSheet.Duplicate`. The views Revit copies onto the new sheet are matched to their originals by view type and viewport position, then renamed with the **Views on sheets** rules.

## Where things are kept

- **Last-used settings** (mode, options, every rule set, counter): pyRevit's config, under `RenameDup`, as JSON. A broken or old value falls back to the default.

## If something goes wrong

- **A row says Skipped:** Revit can't copy that item with the chosen option. Pick another option for that row with **Selected rows**.
- **A copied placed view kept Revit's name:** the summary says which one. Rename it in the Project Browser, or run Rename&Dup again in Rename only mode.
- **The preview says something went wrong:** the details are in the pyRevit log (pyRevit → Settings → Logging).

## Code layout

- `FlyLowBeTools.extension/FlyLowBeTools.tab/Views.panel/RenameDup.pushbutton/`
  - `rename_dup/app.py`: entry point. Shows the window, saves the settings, runs the batch and shows the summary.
  - `rename_dup/collect.py`: reads views and sheets into the plain item dicts the engine uses.
  - `rename_dup/execute.py`: duplicates and renames in the model.
  - `rename_dup/ui/`: the window (XAML and code).
- `FlyLowBeTools.extension/lib/flylow_rename/`: the rename engine (`rules`, `sheetnum`, `plan`, `settings`). Pure Python, tested in `tests/rename_dup/`, and reusable by other tools.
- `FlyLowBeTools.extension/lib/flylow_ui/theme.py` and `styles.xaml`: the shared WPF theme (palette brushes, title bar, tooltip timing).
- `dev/make_rename_dup_icon.py`: draws the ribbon icons.

## Later

- Saved presets ("Phasing copies", "Enlarged plans"), first per user, then shared with the office.
- More kinds: family types and group types (duplicate and rename), families and groups (rename only).
- Selecting the new items in the Project Browser after a run.
