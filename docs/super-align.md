# Super Align (v0.1)

**Modify panel → Super Align.** A palette that stays open beside the model and lines up whatever is selected: tags, text, detail items, families, walls, viewports on sheets, in any mix. It adds to Revit's own Multiple Align (tags, text and keynotes only, since 2025) rather than replacing it. Personal-use version: whole numbers are kept for versions that are ready to share.

## How it works

Select elements in the view, then click a button on the palette. Each click is one Revit undo step, named after the button ("Super Align - Align left").

- **Align:** Left, Center, Right, Top, Middle, Bottom. Same words as Revit's Multiple Align.
- **Align to** (remembered):
  - **Selection:** Left goes to the leftmost left edge, Right to the rightmost right edge, Top to the highest top, Bottom to the lowest bottom. Center and Middle go to the centre of the whole selection.
  - **Key object:** pick one of the selected elements; everything lines up with it and it stays put. Choosing Key object asks for the pick straight away; **Pick key object** changes it. If the key isn't in the selection any more, the next click asks again.
  - **Line:** after each Align click, pick a line, grid, level or reference plane. A line that runs across the alignment direction (a vertical grid for Left, Center, Right) gives its exact position; any other line gives the point you clicked on it.
- **Distribute:** Horizontally (left to right) or Vertically (top to bottom).
  - **Equal gaps:** the two outer elements stay put and the ones between are spaced so every gap is the same. Needs three or more.
  - **Fixed gap:** the gap typed in the box, edge to edge, laid out from the first element (leftmost or topmost) or from the key object when Align to is Key object. Typed in the project's length units. When everything selected is annotation (tags, text, dimensions), or the view is a sheet, the gap is **paper size**; otherwise it's model size.
- **Directions follow the screen:** Left, Right, Top and Bottom are the view's own directions, so they work the same in plans, ceiling plans, sections, elevations, drafting views, legends, sheets and rotated plans.

## What counts as an edge

Every element is reduced to the box around what you see of it in the view, measured along the view's axes; its centre is the middle of that box (for a straight wall, its centre line).

| Element | Box |
| --- | --- |
| Viewport on a sheet | Its outline on the sheet, without the view title |
| Tags and text | Their box in the view, measured with leaders switched off (in a transaction that is rolled back), so a long leader doesn't count |
| Other annotations (dimensions, generic annotations) | Their box in the view |
| Everything else (walls, families, detail items, lines, filled regions) | The corners of the geometry Revit draws in this view. Revit's own boxes follow the model's axes and come out too big for anything rotated; this doesn't |

## What isn't moved

The status line after each click says what moved and what was left, and **Select skipped** selects the left-behind elements in Revit.

- **Pinned:** asks first. **Unpin and move** unpins them in the same undo step (Ctrl+Z puts the pins back); **Leave pinned** skips them. A pinned key object doesn't matter, since it doesn't move.
- **In a group:** members of a group are skipped. Select the whole group to move it.
- **Not in this view:** an annotation that belongs to another view.
- **No extents in this view:** nothing of it is drawn here.
- **Revit wouldn't move it:** the move failed (for example, constrained).
- **Hosted families** (doors, windows, face-based) still move, but only along their host; the status line counts the ones that ended up short.

## Keys

The "?" beside the hint line lists them: L, C, R align Left, Center, Right; T, M, B align Top, Middle, Bottom; H, V distribute; Esc closes. Ctrl+Z in Revit undoes the last click. Letters don't act while typing in the Gap box.

## Limits in v0.1

- 3D views aren't supported.
- Elements inside linked models can't be moved (only the link).
- Moving a wall drags walls joined to it, as Revit's Move does.
- In Edit Group and other edit modes Revit runs no add-in requests, so the palette does nothing until you finish.

## Code

| File | What |
| --- | --- |
| `FlyLowBeTools.tab/Modify.panel/SuperAlign.pushbutton/` | The button (persistent engine, for the modeless palette) |
| `lib/flylow_superalign/layout.py` | Align and distribute maths on boxes (pure Python, tested) |
| `lib/flylow_superalign/hints.py` | Status lines, keys and messages (pure Python, tested) |
| `lib/flylow_superalign/revit.py` | View frame, measuring, picking, the move transaction |
| `lib/flylow_superalign/app.py` | Entry point, ExternalEvent, one request from click to status |
| `lib/flylow_superalign/window.py`, `window.xaml` | The palette |
| `dev/make_super_align_icon.py` | Icon generator |
| `tests/super_align/` | Tests |

API facts and what's still untested: [capabilities/revit-alignment.md](capabilities/revit-alignment.md). Research and design decisions: [Align tool: research and proposal](https://claude.ai/artifact/8bbt9eQiWpEvhB4s9YJwfg).
