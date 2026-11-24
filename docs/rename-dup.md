# Rename&Dup (spec)

**Status:** draft spec, not built yet. Targets Revit 2025, pyRevit 6.4, IronPython 2.7.

Rename&Dup duplicates and renames items from the Project Browser in one window. Pick the items, choose how Revit should duplicate them, set the naming rules, check the live preview and click **Run**. It can also rename items without duplicating them.

**Goal:** few clicks. Open it with the items already selected, type a suffix, click Run. That is the whole flow for the common case.

## 1. What it works on

The tool looks at the selection and shows only the options that apply. You never pick the item type yourself.

| Kind | Duplicate options | Rename | Phase |
| --- | --- | --- | --- |
| Views (plans, ceiling plans, sections, elevations, 3D, drafting, area plans) | Duplicate / With Detailing / As Dependent | Name | 1 |
| Legends | Duplicate / With Detailing | Name | 1 |
| Schedules | Duplicate | Name | 1 |
| Sheets | Empty sheet / With sheet detailing, then views on the sheet: none / Duplicate / With Detailing / As Dependent | Number and name, separately | 1 |
| Family types, group types | Duplicate type | Name | 2 |
| Families, groups (rename only) | n/a | Name | 2 |

- An option is offered only if Revit allows it for that item (`View.CanViewBeDuplicated`). If an option isn't allowed for some of the selected items, it is greyed out for those rows, with a tooltip saying why.
- **Mixed selection:** the Options area shows one short section for each kind present (for example "Views" and "Sheets"), and nothing for kinds that aren't selected.
- Linked files, revisions, levels and grids are out of scope.

## 2. Flow

```
┌ Rename&Dup ─────────────────────────────────────────────────────────┐
│ Mode: (•) Duplicate  ( ) Rename only          Copies of each: [ 1 ] │
├──────────────────────┬──────────────────────────────────────────────┤
│ ITEMS                │ OPTIONS (only kinds in the selection)        │
│ [filter...........]  │  Views:  (•) Duplicate ( ) Detailing ( ) Dep │
│ ☑ Level 1 - Plan     │  Sheets: (•) With detailing  Views: Duplicate│
│ ☑ Level 2 - Plan     ├──────────────────────────────────────────────┤
│ ☑ A101 - Plans       │ RENAME                                       │
│ ☐ A102 - Elevations  │  Prefix [     ]  Suffix [ - Opt B ]          │
│                      │  Find [     ] Replace [     ]  ☐ Match case  │
│                      │  ☐ Full rename  [{name} - {#}          ]     │
│                      │  Case [Keep ▾]  ☑ Strip " Copy 1"  Advanced ▸│
├──────────────────────┴──────────────────────────────────────────────┤
│ PREVIEW   Original              →  New                     Status   │
│           Level 1 - Plan           Level 1 - Plan - Opt B  ok       │
│           A101 Plans               A101a Plans - Opt B     ok       │
│           Level 2 - Plan           Level 2 - Plan - Opt B  conflict │
├─────────────────────────────────────────────────────────────────────┤
│ 1 conflict  [Fix conflicts]                    [Cancel]  [Run (3)]  │
│                                                     Fly Low, Be Cool│
└─────────────────────────────────────────────────────────────────────┘
```

1. **Open.** Items selected in the Project Browser come in ticked. With nothing selected, the list shows every supported item, unticked, with a filter box and a kind dropdown.
2. **Mode.** Duplicate (default) or Rename only. Rename only hides the Options area and the copies count.
3. **Options.** One setting per kind for the whole batch. Each preview row has a small dropdown to override that row.
4. **Rename.** Edit the rules; the preview updates as you type.
5. **Run.** Disabled while any row is invalid or clashes. The button shows the item count.
6. **Summary.** A short dialog: how many were created or renamed, and any rows that were skipped and why.

**Fewer clicks:** the window remembers the last mode, options and rename rules per user, so repeating a job is open, Run.

## 3. Renaming

### Rules, applied in this fixed order

1. **Start from:** the original name, or the **Full rename** pattern if ticked.
2. **Strip " Copy 1":** remove Revit's automatic ` Copy n` ending (on by default).
3. **Find / replace,** with optional Match case.
4. **Prefix / suffix.**
5. **Case:** Keep, UPPER, Title, lower.

The order is fixed and shown in the tooltip, so the result is predictable. A rule list you can reorder (Ideate style) is a possible later step.

### Tokens (Full rename, prefix, suffix and replace fields)

| Token | Value |
| --- | --- |
| `{name}` | original name |
| `{#}` | counter (see below) |
| `{level}` | associated level (views) |
| `{number}`, `{sheetname}` | sheet number and name (sheets, and views on a sheet) |
| `{template}` | view template name |
| `{param:Name}` | any text parameter on the item, e.g. `{param:Title on Sheet}` |

Unknown tokens or missing values show as invalid in the preview, never silently blank.

**Counter `{#}`:** start, step and padding (`1`, `01`, `001`). With **Copies of each** above 1, the counter counts the copies of each item (Plan - 1, Plan - 2, Plan - 3). Otherwise it counts down the list.

### Advanced (collapsed by default)

- **Regex** find / replace, with `\1` group references. Invalid patterns turn the field red with the error in its tooltip.

### Sheets

Sheets have two rule sets, **Number** and **Name**, on two tabs in the Rename area. Sheet numbers must be unique, so the number tab has an increment mode:

| Mode | A101 becomes |
| --- | --- |
| Letter (default) | A101a, A101b ... |
| Point | A101.1, A101.2 ... |
| Next free number | A102, or the next unused one |

**Views on a duplicated sheet** get their own rule set (a third tab), defaulting to the same suffix as the sheet name, because the copies would otherwise clash with the originals.

### Validation (live, in the preview)

- Characters Revit forbids in names: backslash, colon, braces, square brackets, pipe, semicolon, angle brackets, question mark, backtick and tilde.
- Empty names.
- Clashes with existing items and with other rows in the batch. Revit's uniqueness rules are applied for each kind: sheet numbers across the whole project, view names within their view type.
- Rows use the standard state colours from `palette.STATE_MEANINGS`: invalid, conflict, skipped, owned by another user.
- **Fix conflicts** appends ` (2)`, ` (3)` ... to clashing rows, in one click.

## 4. Tooltips

Short, plain instructions on every option, rule field and token, for example: *"Added to the start of every new name."*

- **Delay: about 1 second**, rather than 3 to 4. Windows shows tooltips after about 0.4 s. One second keeps them from popping up while the mouse is just passing over, and most people won't wait 3 or 4 seconds. Easy to change: one shared setting (`ToolTipService.InitialShowDelay`).
- Each tooltip stays up about 20 seconds (`ShowDuration`) so there's time to read it.
- One or two sentences, with an example where it helps. No jargon.

## 5. Running it

- The whole batch is one Revit **transaction group**, so a single Ctrl+Z undoes everything.
- Each item is attempted separately. A failure skips that row and appears in the summary; it doesn't stop the batch.
- **Workshared models:** duplicating is always fine. In Rename only mode, items owned by another user are shown as "owned" in the preview and skipped.
- Revit's own Duplicate API calls: `View.Duplicate(ViewDuplicateOption)`, `ViewSheet.Duplicate(SheetDuplicateOption)` (Revit 2023+), and `ElementType.Duplicate(name)` for types.

## 6. Look and placement

- Ribbon: new **Views** panel, button titled **Rename&Dup**. The folder is `RenameDup.pushbutton` and the title is set in `bundle.yaml`: an `&` in a folder name works on Windows but has to be escaped in command-line scripts, so it is kept out of paths. In XAML the window title is written `Rename&amp;Dup`.
- Follows [ui-standards.md](ui-standards.md): theme-following window, colours from `flylow_ui.palette`, magenta 96 px line-art icon (two overlapping sheets with a cursor), tagline bottom-right on the main window only.

## 7. Code layout

- `FlyLowBeTools.extension/FlyLowBeTools.tab/Views.panel/RenameDup.pushbutton/`: the window and the Revit calls.
- `FlyLowBeTools.extension/lib/flylow_rename/`: the rename engine (rules, tokens, counter, sheet numbering, validation). Pure Python with no Revit imports, so it can be tested and reused by other tools.
- `tests/rename_dup/`: pytest for the engine, covering every rule, the rule order, the token edge cases, the three sheet-number modes and the clash detection.

## 8. Later (not in v1)

- Presets ("Phasing copies", "Enlarged plans"), per user first, then shared with the office.
- A rule list you can reorder.
- Phase 2 kinds: family types, group types, families, groups.
- Select the new items in the Project Browser after a run.
