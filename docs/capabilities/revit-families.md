# Revit families in a model

What the Revit API offers for browsing, previewing and placing families that are already loaded in a model. Written for Revit 2025; Autodesk's 2026 reference pages are linked where they're the closest online edition. First used by Valet Lite v2.4.0 ("This model" mode).

Status and source rules: see [README.md](README.md).

## 1. Preview images

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `ElementType.GetPreviewImage(Size size)` returns a `System.Drawing.Bitmap` of the type, "similar to what is seen in the Revit UI when selecting the type of an element". Size is in pixels; zero or less throws ArgumentException. | Verified | [rvtdocs: ElementType.GetPreviewImage (2025)](https://rvtdocs.com/2025/Autodesk.Revit.DB.ElementType.GetPreviewImage) (Community mirror of the official reference); [Autodesk 2026 reference](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/e79da134-713a-2202-4898-cca930202dff.htm) (Official) | 2026-12-01 |
| It returns null when the type has no stored preview. Many types (for example annotation symbols) may have none. | Verified (null case, reference page); the "which types" part is a forum mentor's opinion | Same page; [Revit API Forum thread](https://forums.autodesk.com/t5/revit-api-forum/but-the-preview-image-is-coming-null-while-opened-as-background/m-p/10752768) (Community) | 2026-12-01 |

## 2. Placing and dragging

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `UIApplication.DoDragDrop(Object dropData, IDropHandler handler)` takes "any arbitrary data to be passed to the drop handler"; a plain `IDropHandler` runs on drop "without any condition". | Verified | [UIApplication.DoDragDrop(Object, IDropHandler)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/205f588e-23a2-e41d-b141-b575fccff2e8.htm) (Official) | 2026-12-01 |
| `IDropHandler.Execute(UIDocument document, Object data)` gets the document the data was dropped on and the data. | Verified | [IDropHandler.Execute](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/a2f59c67-81ed-c53e-ed43-d8d56a13e0f1.htm) (Official) | 2026-12-01 |
| Transactions and `PostRequestForElementTypePlacement` work inside `IDropHandler.Execute`. | Inferred (the reference says nothing; Valet Lite's library drag has loaded and placed this way since v2) | | 2026-12-01 |
| `UIDocument.PostRequestForElementTypePlacement(ElementType)` starts Revit's own placement of a type once the current API call returns. | Inferred (Valet Lite's Load + Place uses it) | | 2026-12-01 |

## 3. Listing and selecting

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `FilteredElementCollector(doc).OfClass(Family)` lists loaded families; `Family.IsInPlace` marks in-place families, `GetFamilySymbolIds()` gives the types. | Inferred (Valet Lite and general use) | | 2026-12-01 |
| `doc.GetElement(uniqueId)` finds an element by its UniqueId string. | Untested | | 2026-12-01 |
| `uidoc.Selection.SetElementIds(ICollection<ElementId>)` replaces the selection in the active view. | Untested | | 2026-12-01 |

## 4. Edit modes

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Revit runs no external code, external commands included, while in group edit mode or almost any other edit mode. | Verified (Autodesk Developer Advocacy reply on the forum) | [Revit API Forum: How to enable buttons in Group Edit mode](https://forums.autodesk.com/t5/revit-api-forum/how-to-enable-buttons-in-group-edit-mode/m-p/11710053) (Community, Autodesk staff answer) | 2026-12-01 |
| `IExternalEventHandler` jobs and the Idling event don't fire in group or assembly edit mode; they wait until the edit ends. | Inferred (a third-party developer's test in the same thread, and Valet Lite 2.4.0 listing nothing during a group edit, 2026-12-01) | Same thread; [assembly edit thread](https://forums.autodesk.com/t5/revit-api-forum/is-it-possible-to-run-an-api-in-revit-while-in-assembly-editing/m-p/12833493) (Community) | 2026-12-01 |
