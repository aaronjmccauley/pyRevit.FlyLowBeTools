# Revit groups

What the Revit API can do with model groups, detail groups and attached detail groups. Written for Revit 2025; the API reference pages linked are the 2026 edition (the closest online), so re-check anything version-sensitive. First used by Rename&Dup v1.2.0.

Status and source rules: see [README.md](README.md).

## 1. Kinds of group

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| There are three kinds of group: Model Group, Detail Group and Attached Detail Group. All are made with `NewGroup()`. | Verified | [Revit API guide: Grouping Elements (2015)](https://help.autodesk.com/cloudhelp/2015/ENU/Revit-API/files/GUID-1A0E4AB2-86B2-40C4-A11C-48636284FCE4.htm) (Official) | 2026-12-01 |
| A placed group is a `Group`; its definition is a `GroupType`, which can be placed many times. | Verified | [Group class](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/ca54af3c-52d8-0aed-cd22-440ec2584b89.htm), [GroupType class](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/5ce7e921-2a43-d7f1-8ef9-8a397dd27b75.htm) (Official) | 2026-12-01 |
| Group types can be collected by kind with `OfClass(GroupType).OfCategory(...)` using `OST_IOSModelGroups`, `OST_IOSDetailGroups`, `OST_IOSAttachedDetailGroups`. | Inferred (the built-in categories exist); Rename&Dup 1.2.1 collects them this way | | 2026-12-01 |
| Group type names must be unique within their kind (a model group and a detail group can share a name). | Inferred (`Duplicate` refuses a name "already in use for this element type"); Rename&Dup also treats attached detail group names as unique across all attached groups, which is the cautious reading | [ElementType.Duplicate](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/b0e7d5d5-f33a-8ff2-b471-78a213f06ef5.htm) (Official) | 2026-12-01 |

## 2. Renaming and duplicating

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| In IronPython (pyRevit), reading `.Name` on a group type raises AttributeError; read and set it through `Element.Name.__get__` / `__set__` instead, as pyRevit's own `revit.query.get_name` does. | Inferred (Rename&Dup 1.2.0 listed no groups in Revit 2025 on 2026-12-01, which fits this; pyRevit works around it the same way). Confirm when 1.2.1 lists groups | pyRevit `revit.query.get_name` (Community) | 2026-12-01 |
| A group type's `Name` can be set, and every placed group of that type shows the new name. | Verified (`Name` is settable on `ElementType`; the `NewGroup` page renames with `newGroup.GroupType.Name = newName`) | [NewGroup](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/8bdb7337-7063-cff8-28a4-958464f2fa5b.htm) (Official) | 2026-12-01 |
| `GroupType.Duplicate(name)` (from `ElementType`) makes an unplaced copy of the type with a new name. It throws if the name is empty, has forbidden characters or is taken, or if the type can't be copied. | Verified | [ElementType.Duplicate](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/b0e7d5d5-f33a-8ff2-b471-78a213f06ef5.htm) (Official) | 2026-12-01 |
| `GroupType.CanBeCopied` says whether the type can be copied. | Verified (listed on the class page) | [GroupType class](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/5ce7e921-2a43-d7f1-8ef9-8a397dd27b75.htm) (Official) | 2026-12-01 |
| A duplicated group type points at the same nested group types as the original. | Inferred (a type copy copies its contents as they are) | | 2026-12-01 |
| Duplicating a model group type also copies its attached detail group types, and the copies' names start with the originals' names. | Untested | | |
| An attached detail group type can't be copied without the model group type it belongs to. | Verified (failure "Cannot copy attached detail group type without copying the model group type it refers to") | [CopyPasteFailures.CannotCopyAttachedType](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/384b2cc9-d6ea-3d8d-052a-cbb890885ed7.htm) (Official) | 2026-12-01 |

## 3. Placed groups and attached detail groups

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `GroupType.Groups` returns every placed group of that type. | Verified | [GroupType.Groups](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/e16f237c-0055-ba0e-d6ee-5d8182fcfabd.htm) (Official) | 2026-12-01 |
| `Group.GroupType` can be set, which swaps the placed group to another type. | Verified | [Group.GroupType](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/d77ac466-dc1f-90cb-0b5f-d23fe88065d6.htm) (Official) | 2026-12-01 |
| A swapped group's new origin goes where the old group's origin was, and Revit tries to keep attached detail groups that have the same names. | Verified (user guide, 2014) | [Swapping Out Group Types](https://help.autodesk.com/cloudhelp/2014/ENU/Revit/files/GUID-DA159F50-6AA3-4C7E-8350-7F25541268CC.htm) (Official) | 2026-12-01 |
| `GroupType.GetAvailableAttachedDetailGroupTypeIds()` lists a model group type's attached detail group types, without needing a placed instance. | Verified | [GroupType.GetAvailableAttachedDetailGroupTypeIds](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/f1ad6c3a-aea1-fa43-b322-1e90abea12fe.htm) (Official) | 2026-12-01 |
| `Group.IsAttached` and `Group.AttachedParentId` tell whether a placed group is attached, and to which model group. | Verified | [Group.AttachedParentId](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/52a0655a-26fc-7f2b-17b1-5d48c75dea70.htm) (Official) | 2026-12-01 |
| Nested groups can only be read from a placed instance (`Group.GetMemberIds()`); an unplaced type's contents aren't readable. | Inferred (`GetMemberIds` is on `Group`, not `GroupType`) | [Group class](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/ca54af3c-52d8-0aed-cd22-440ec2584b89.htm) (Official) | 2026-12-01 |

## 4. Changing what's inside a group

There's no API for Revit's Edit Group mode, so contents change only by ungrouping and grouping again.

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `document.Create.PlaceGroup(location, groupType)` places a group with its origin at `location`. | Verified | [PlaceGroup](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/586d4f2e-0985-2d0b-dbb7-ea6d2f704336.htm) (Official) | 2026-12-01 |
| `document.Create.NewGroup(ids)` makes a new group type (named like "Group 1") from elements, and may pull in closely connected elements too. | Verified | [NewGroup](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/8bdb7337-7063-cff8-28a4-958464f2fa5b.htm) (Official) | 2026-12-01 |
| `Group.UngroupMembers()` ungroups a placed group and returns its members' ids. | Inferred (listed on the Group class page; its own page not read) | [Group class](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/ca54af3c-52d8-0aed-cd22-440ec2584b89.htm) (Official) | 2026-12-01 |
| `NewGroup` doesn't say where the new group's origin goes, so a rebuilt group's origin can differ from the original's. | Verified (the page is silent on it) | [NewGroup](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/8bdb7337-7063-cff8-28a4-958464f2fa5b.htm) (Official) | 2026-12-01 |
| A group type rebuilt with `NewGroup` has no attached detail groups. | Inferred (attached groups belong to the old type) | | 2026-12-01 |
| Deleting a group's last placed instance leaves the group type in the project. | Untested | | |
| A nested group swapped with `Group.GroupType` keeps its element id. | Untested (Rename&Dup re-reads the member list after swapping in case it doesn't) | | |

## Open questions

1. Does duplicating a model group type copy its attached detail groups, and what does Revit name the copies? Rename&Dup matches them by name and reports any it can't match.
2. Where does `NewGroup` put the origin (bounding-box centre?), and do mirrored placed groups need different handling when they're swapped to a rebuilt type?
3. Does deleting the temporary instance leave the rebuilt type in place every time?
