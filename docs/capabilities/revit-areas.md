# Revit areas and rooms

What the Revit API can do with area plans, area boundary lines, areas and the room engine that finds the walls around a point. Written for Revit 2025; the API reference pages linked are the 2026 edition (the closest online), so re-check anything version-sensitive. First used by Area Boundaries v1.0.0.

Status and source rules: see [README.md](README.md).

## 1. Creating area boundaries and areas

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Revit only offers to place area boundaries automatically when an area plan is first made, and only along exterior walls in a closed loop. | Verified | [Autodesk Help: Create an Area Plan](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-Model/files/GUID-D237E6DA-CC5B-4BBE-86E1-3C8AC28CF8AF.htm) (Official) | 2026-12-03 |
| `Document.Create.NewAreaBoundaryLine(sketchPlane, curve, areaView)` draws an area boundary line in an area plan and returns a `ModelCurve`. | Verified | [NewAreaBoundaryLine](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/0a905433-bd87-58d5-903b-344c47ad2519.htm) (Official) | 2026-12-03 |
| `Document.Create.NewArea(areaView, uv)` places an area at a point "which lies in the enclosed region of AreaBoundaryLines". | Verified | [NewArea](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/e7aa9e51-49c2-19b0-9a5b-c1f3ae6a9a1b.htm) (Official) | 2026-12-03 |
| Boundary lines made with `NewAreaBoundaryLine` are plain sketch lines, not tied to the walls they were measured from, so they don't move when a wall moves. | Inferred (the method takes a bare curve and no wall; nothing on the page mentions a link) | | 2026-12-03 |
| `Document.Create.NewAreaTag(areaView, area, uv)` tags an area with the default area tag type. | Inferred (method name and signature from memory; not on a page read here); Area Boundaries 1.2.0 uses it and reports a failure | | 2026-12-03 |
| `NewAreaTag` can put the tag head away from its area, with a leader: in Area Boundaries 1.2.0 all nine tags stacked at one point below the plan, leaders to each area. 1.2.1 sets `HasLeader = False` and `TagHeadPosition` to the area's point. | Verified: seen in Revit 2025 on 2026-12-03 (the fix is untested) | Aaron's live run | 2026-12-03 |
| `View.GetCropRegionShapeManager().GetCropShape()` returns the crop region as curve loops in model coordinates; `View.CropBox` (with its Transform) is the rectangular fallback. | Inferred | | 2026-12-03 |
| An area placed where the lines don't close gets an area of 0 (Revit's "Not Enclosed"). | Inferred (matches the UI; Area Boundaries checks `Area > 0` and deletes the area otherwise) | | 2026-12-03 |

## 2. The room engine (finding the walls around a point)

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `NewRoom(level, uv)` places a room at a point and regenerates the document, even in manual regeneration mode. Its page doesn't say which phase the room goes in. | Verified | [NewRoom(Level, UV)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/28262c8c-d18a-338c-eb17-f406438949d8.htm) (Official) | 2026-12-03 |
| `NewRoom(level, uv)` uses the current phase; there's no overload that takes a level, a point and a phase. | Verified, but old: 2009 | [Building Coder: Create Room on Level in Phase](https://blog.autodesk.io/create-room-on-level-in-phase/) (Vendor staff) | 2026-12-03 |
| `NewRoom(phase)` makes an unplaced room in a phase; `NewRoom(room, circuit)` then places it in a plan circuit. | Verified | [NewRoom(Phase)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/0bf2d8e2-593f-1ba7-c0dc-5274749abe19.htm), [NewRoom(Room, PlanCircuit)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/9ceb1869-e41b-8a3f-557c-0b13eb062e0b.htm) (Official) | 2026-12-03 |
| `doc.get_PlanTopology(level, phase).Circuits` lists every enclosed region on a level in a phase; `PlanCircuit.GetPointInside()` returns a point inside one, and `IsRoomLocated` says whether it already holds a room. | Verified | [PlanTopology](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/32cd44a8-9c84-47c4-5c8e-853559f05d41.htm), [GetPointInside](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/e9d7c5d6-f791-a338-5ada-0f65e5ac9dd5.htm), [IsRoomLocated](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/c8f370bd-6395-06c0-6221-7df52adeda81.htm), [Building Coder](https://blog.autodesk.io/create-room-on-level-in-phase/) (Official, Vendor staff) | 2026-12-03 |
| `NewRooms2(level)` only fills circuits with no room yet, so spaces that already hold a room are missed. Since 1.1.1 Area Boundaries deletes the level's rooms inside its rolled-back transaction first, then uses `NewRooms2(level, phase)`. | Inferred (from `IsRoomLocated` and the NewRooms2 overloads' purpose); flagged in review | [NewRooms2(Level)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/5d5f7f56-c86c-d87e-ff6c-eb4e465a5183.htm) (Official) | 2026-12-03 |
| `GetBoundarySegments` returns null when the room isn't in an enclosed region; each loop is a chain where one segment joins the next. | Verified (2018 guide) | [Revit API guide: Rooms (2018)](https://help.autodesk.com/cloudhelp/2018/ENU/Revit-API/Revit_API_Developers_Guide/Discipline_Specific_Functionality/Architecture/Rooms.html) (Official) | 2026-12-03 |
| Loop direction (clockwise or counter-clockwise) isn't documented. Area Boundaries works it out from the loop's signed area. | Verified (absent from the guide) | Same page | 2026-12-03 |
| `SpatialElementBoundaryOptions.SpatialElementBoundaryLocation = Finish` puts each segment on the face of the wall that looks into the room, so neighbours either side of a wall each get their own face. | Inferred (the enum's Finish / Center / CoreBoundary / CoreCenter values; not on a page read here) | | 2026-12-03 |
| `BoundarySegment.ElementId` is the element that makes the edge; for a linked wall it's the `RevitLinkInstance`, and `LinkElementId` is the wall inside the link. | Verified | [ElementId](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/eaf7d628-d9c2-80a3-2fd7-00013bab1377.htm), [LinkElementId](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/ab09f25f-d5c6-942d-e0f6-8c27becbb53a.htm) (Official) | 2026-12-03 |
| A room's phase can be read from its `ROOM_PHASE` parameter (an ElementId). | Verified, but old: 2009 comments | [Building Coder](https://blog.autodesk.io/create-room-on-level-in-phase/) (Vendor staff) | 2026-12-03 |

## 3. Design options

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| A room in a secondary option is bounded by the main model, the primary options of other option sets and its own option; it can't see other secondary options. Room-bounding elements include walls, room separation lines, roofs, floors, ceilings, columns and curtain systems. | Verified | [Autodesk Help: About Design Options and Rooms (2016)](https://help.autodesk.com/cloudhelp/2016/ENU/Revit-Model/files/GUID-0EBE7972-4C7C-4727-AB4D-80D30C5694A7.htm) (Official) | 2026-12-03 |
| A room in the main model is bounded by the main model plus each set's primary option, not by what a view shows. | Verified: confirmed in Revit 2025 on 2026-12-03 (Area Boundaries 1.0.0 Place All in a plan showing Option 3 followed the primary option's walls) | Aaron's live run | 2026-12-03 |
| The API can't set an element's design option or the active design option (the design option parameter is read-only). | Verified (forum, no API method offered; Autodesk staff pointed to the Revit Ideas wish) | [Revit API forum: Set an element's design option](https://forums.autodesk.com/t5/revit-api-forum/set-an-element-s-design-option-through-the-api/td-p/11754005) (Community, Vendor staff) | 2026-12-03 |
| `ElementTransformUtils.CopyElements(doc, ids, translation)` copies elements and doesn't rehost hosted ones; its page doesn't say which design option the copies land in. | Verified | [CopyElements(Document, ICollection, XYZ)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/0e533605-477f-dd92-2376-15ff7cd4411c.htm) (Official) | 2026-12-03 |
| Copies made while no design option is being edited land in the main model. | Untested, and doubtful: Area Boundaries 1.1.0, which relied on it, found no spaces at all in a plan showing Option 3 (2026-12-03); either the copies stayed in the option or `NewRoom(room, circuit)` failed. 1.1.1 rebuilds option walls with `Wall.Create` instead and reports any copy left in an option. | Aaron's live run | 2026-12-03 |
| A view's element collector (`FilteredElementCollector(doc, view.Id)`) only returns elements of the design options the view shows. | Inferred | | 2026-12-03 |

## 4. Picking and undo

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `Selection.PickPoint(prompt)` shows the prompt on the status bar, picks on the view's work plane, throws `InvalidOperationException` when the view has no work plane and `OperationCanceledException` on Esc. | Verified | [PickPoint(ObjectSnapTypes, String)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/af8ad302-7196-8e2f-f1eb-e5929cda30d9.htm) (Official) | 2026-12-03 |
| A `TransactionGroup` can only start when no transaction is open; `Assimilate()` merges its transactions into one undo step. | Verified | [TransactionGroup](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/f1113d30-4c36-7844-1537-aad7f095cea0.htm) (Official) | 2026-12-03 |
| `PickPoint` works while a `TransactionGroup` is open (no transaction). | Untested (neither page says) | | |

## Open questions

1. Area Boundaries 1.1.0: do copies of a secondary option's walls (made in the throwaway transaction) land in the main model and bound the temporary rooms as expected? And in a workshared model, does deleting rooms or walls someone else owns inside a transaction that's rolled back go through?
2. Does `PickPoint` work with a TransactionGroup open? Area Boundaries' click mode depends on it for one undo step per run.
3. Which phase does `NewRoom(level, uv)` use in Revit 2025? No longer matters: since 1.1.0 Area Boundaries only uses `NewRoom(phase)` + `NewRoom(room, circuit)`.
4. Do area boundary lines hidden in a view (Visibility/Graphics) still come back from a view collector? If not, Area Boundaries can't see them and may draw duplicates.
