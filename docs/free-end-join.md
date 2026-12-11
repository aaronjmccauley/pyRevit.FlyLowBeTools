# Free End Join (v0.1)

**Modify panel → Free End Join.** Flips Allow Join / Disallow Join on the free ends of walls: the ends that aren't joined to another wall. Joined ends are never touched. Personal-use version: whole numbers are kept for versions that are ready to share.

## How it works

- **Walls selected:** all their free ends flip together. If any free end still allows join, every free end that allows it is set to Disallow Join; otherwise every disallowed free end is set back to Allow Join. Anything in the selection that isn't a wall is ignored. A balloon says what changed.
- **Nothing selected (or no walls in the selection):** works like Trim. Click a wall and its free ends flip; click the next; press Esc to finish. The status bar prompt says what the last click did.
- **Undo:** each run with a selection, and each click in the loop, is one Revit undo step named "Free End Join: Disallow Join" or "Free End Join: Allow Join".

An end that's set to Disallow Join is never joined, so it always counts as free and can always be allowed again.

## Skipped walls

The result names what was skipped and why:

- **Walls in groups.** Grouped walls are left alone, and in the click loop they can't be picked (a click picks the group).
- **Walls someone else is editing** in a workshared model.
- **Parts of a stacked wall.** Select the stacked wall itself; the change then covers every part at that end.

## Limits

- **Edit Group mode:** Revit runs no add-in commands while editing a group (or in other edit modes), so the button and its keyboard shortcut do nothing there. Finish the group edit first.

## Code

| File | What |
| --- | --- |
| `FlyLowBeTools.tab/Modify.panel/FreeEndJoin.pushbutton/` | The button |
| `lib/flylow_freeends/plan.py` | Which ends flip, and the result wording (pure Python, tested) |
| `lib/flylow_freeends/revit.py` | Reads join state per end, flips through `WallUtils`, one transaction |
| `lib/flylow_freeends/app.py` | Entry point: selection or click loop, messages |
| `dev/make_free_end_join_icon.py` | Icon generator |
| `tests/free_end_join/` | Tests |

API facts and what's still untested: [capabilities/revit-walls.md](capabilities/revit-walls.md).
