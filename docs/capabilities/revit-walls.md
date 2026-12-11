# Revit walls

What the Revit API can do with wall joins at wall ends. Written for Revit 2025; the API reference pages linked are the 2026 edition (the closest online), so re-check anything version-sensitive. First used by Free End Join v0.1.

Status and source rules: see [README.md](README.md).

## 1. Join at wall ends

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `WallUtils.DisallowWallJoinAtEnd(wall, end)` stops a wall end joining; end 0 is the start of the location curve, 1 its end. If the end is joined, it is disconnected. On a stacked wall it applies to every subwall at that end. | Verified | [DisallowWallJoinAtEnd](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/e8669ee5-322c-de8e-8f53-a7884cb3bb39.htm) (Official) | 2026-12-11 |
| `WallUtils.AllowWallJoinAtEnd(wall, end)` lets a disallowed end join again; ends allow join by default. On a stacked wall it applies to every subwall at that end. | Verified | [AllowWallJoinAtEnd](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/e77a6d4e-bfbc-a146-0e29-54276bbb8056.htm) (Official) | 2026-12-11 |
| `WallUtils.IsWallJoinAllowedAtEnd(wall, end)` says whether that end may join. | Verified | [IsWallJoinAllowedAtEnd](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/d5028e5c-92d2-0b84-b258-26d1b758b378.htm) (Official) | 2026-12-11 |
| `LocationCurve.ElementsAtJoin[end]` (`get_ElementsAtJoin(end)` in Python) lists the elements joined at that end. | Verified | [LocationCurve.ElementsAtJoin](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/ddb745bd-7bf5-1e2d-6166-1dffa8427565.htm) (Official) | 2026-12-11 |
| When an end is joined, that list includes the wall itself, so an end has either no elements or two or more; filter the wall out. | Verified | [The Building Coder: Wall Graph](https://raw.githubusercontent.com/jeremytammik/tbc/gh-pages/a/0047_wall_graph.htm) (Vendor staff) | 2026-12-11 |
| An end whose join is disallowed lists no joined elements. | Inferred (disallowing disconnects the join) | | 2026-12-11 |
| Allowing join on a free end makes Revit rejoin it to a wall it touches, as the Allow Join control in the UI does. | Untested | | |
| `WallUtils` join changes on a wall inside a placed group (outside Edit Group) work. | Untested (Free End Join skips grouped walls; Aaron declined group handling 2026-12-11) | | |
| Revit runs no add-in commands in Edit Group mode, so a pyRevit button or its keyboard shortcut can't run there. | Verified (see [revit-families.md](revit-families.md) §4) | [Revit API Forum](https://forums.autodesk.com/t5/revit-api-forum/how-to-enable-buttons-in-group-edit-mode/m-p/11710053) (Community, Autodesk staff answer) | 2026-12-01 |

## Open questions

1. Does Allow Join rejoin a free end to a nearby wall straight away, or only after the wall is moved?
2. Do curtain walls and stacked walls flip cleanly through these calls?
