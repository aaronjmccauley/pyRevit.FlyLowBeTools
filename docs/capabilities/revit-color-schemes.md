# Revit colour schemes

What the Revit API can do with colour fill schemes (the schemes in Edit Color Scheme for Areas, Rooms, Spaces, Ducts, Pipes and HVAC Zones). Written for Revit 2025; member lists are from the 2025 reference on rvtdocs.com and the method pages from Autodesk's 2026 reference (the closest online). First used by ColorSchemeCopy v0.1.

Status and source rules: see [README.md](README.md).

## 1. Schemes

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `ColorFillScheme` (Revit 2022+) has `CategoryId`, `AreaSchemeId`, `Title`, `ParameterDefinition`, `IsByRange`, `IsLinkedFilesIncluded` and `StorageType`, and the methods `GetEntries`, `SetEntries`, `AddEntry`, `UpdateEntry`, `RemoveEntry`, `CanRemoveEntry`, `CanUpdateEntry`, `Duplicate(name)`, `IsValidSchemeName`, `GetSupportedParameterIds`, `SortEntries`, `GetFormatOptions`/`SetFormatOptions`. | Verified (the tail of the member list came from a summary of the page) | [rvtdocs: ColorFillScheme 2025](https://rvtdocs.com/2025/c405eb5b-14fa-0fea-a750-dcd9925a90b0) (Community mirror of the official reference) | 2026-12-03 |
| The only way to make a new scheme is `Duplicate(name)` on an existing one, which returns the new scheme's id. | Verified | Same page, class remarks | 2026-12-03 |
| A scheme's category and area scheme can't be changed (no setter is listed), so a copy for another category has to start from a scheme already in that category. | Inferred (no setter in the member list) | Same page | 2026-12-03 |
| Setting `ParameterDefinition` removes every entry in the scheme and sets `IsByRange` to false if the new parameter isn't numeric; an id the scheme can't use throws `ArgumentException`. | Verified | [ParameterDefinition](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/554f7720-d040-ebcf-5986-9910b8038b87.htm) (Official) | 2026-12-03 |
| `GetSupportedParameterIds()` lists every parameter the scheme can colour by. | Verified | rvtdocs page above | 2026-12-03 |
| Built-in parameters such as Name and Department have the same id for Areas, Rooms and Spaces, so a Rooms scheme's parameter can be found in an area scheme's supported list by id. | Inferred (built-in parameter ids are global; ColorSchemeCopy falls back to matching by name) | | 2026-12-03 |
| `Title` (the legend title) and `IsLinkedFilesIncluded` can be set. | Untested (no source says get/set; ColorSchemeCopy sets them and ignores a failure) | | |
| Setting `IsByRange` to false works. | Untested (ColorSchemeCopy only needs it when a duplicated base scheme is By range, and reports a failure) | | |
| Scheme changes don't update elements straight away, but `GetEntries()` returns entries matching the latest state of the model at once. For many changes, `SetEntries` beats per-entry calls. | Verified | rvtdocs page above, class remarks | 2026-12-03 |
| `View.SetColorFillSchemeId(categoryId, schemeId)` applies a scheme to a view; ColorSchemeCopy reads the view's current one with `GetColorFillSchemeId(categoryId)`. | Verified for the setter (forum, user code); getter Inferred | [Revit API forum: Creating Color Schemes through the API](https://forums.autodesk.com/t5/revit-api-forum/creating-color-schemes-through-the-api-revit-2022/m-p/10683364) (Community) | 2026-12-03 |

## 2. Entries

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `ColorFillSchemeEntry(StorageType)` makes an entry; it has `Color`, `FillPatternId`, `IsVisible`, `Caption`, read-only `IsInUse` and `StorageType`, with `Get/Set` String, Integer, Double and ElementId value methods. | Verified | [rvtdocs: ColorFillSchemeEntry 2025](https://rvtdocs.com/2025/065ddef3-065a-8bd5-9d34-4d2efd126e43), [constructor](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/bdc51109-355d-dc7d-9b43-c59ab1357479.htm) (Official) | 2026-12-03 |
| `IsInUse` means at least one element in the model has the entry's value. | Verified | [IsInUse](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/565dbec8-07a4-6d61-5da4-c82285727569.htm) (Official) | 2026-12-03 |
| `SetEntries` on a By value scheme: entries in the input update matching values or are added; existing entries not in the input are removed if unused and left unchanged if in use. Duplicate values, a wrong storage type or an invalid fill pattern throw `ArgumentException`. | Verified | [SetEntries](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/a2099010-ccb3-5ad1-5e80-5209422add42.htm) (Official) | 2026-12-03 |
| An entry that's in use can't be removed; the workaround is clearing the value from the elements first. | Verified (forum users, no Autodesk statement) | [Revit API forum: Update ColorFillScheme Entry](https://forums.autodesk.com/t5/revit-api-forum/update-colorfillscheme-entry-revit-2022/td-p/10577242) (Community) | 2026-12-03 |
| `UpdateEntry` often does nothing or throws; editing copies from `GetEntries()` and passing the whole list to `SetEntries` works. | Verified (several forum users; Autodesk staff didn't confirm) | Same thread (Community, Vendor staff) | 2026-12-03 |
| An entry with no value set throws "The entry value is out of range" when added; colours don't show without a fill pattern. | Verified (forum) | [Creating Color Schemes thread](https://forums.autodesk.com/t5/revit-api-forum/creating-color-schemes-through-the-api-revit-2022/m-p/10683364) (Community) | 2026-12-03 |
| `SetEntries` keeps the order of the list it's given in the legend. | Untested (ColorSchemeCopy passes entries in the source's order) | | |
| Two string values that differ only in case ("Studio", "STUDIO") are different entries. | Untested (ColorSchemeCopy treats them as different) | | |
| An empty Area scheme, Rooms or Spaces always has at least one colour scheme to duplicate. | Untested (Revit seems to make one when Edit Color Scheme is first opened for it; ColorSchemeCopy says so when there's none) | | |

## Open questions

1. Does `SetEntries` keep the given order in the legend, or sort? ColorSchemeCopy relies on it for the copied legend to read in the source's order.
2. Can `Title` be set? If not, copied schemes keep the base scheme's legend title.
3. In a workshared model, does `Duplicate` or `SetEntries` on a scheme another user has borrowed fail cleanly inside a transaction? ColorSchemeCopy checks ownership first and rolls back each target on its own.
4. Does setting `ParameterDefinition` on a scheme with entries in use throw?
