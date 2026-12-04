# Revit view windows (tabs, tiling, floating views)

What Revit and its API can do with open view windows. Used by Tab Layouts. Status and source rules: see [README.md](README.md).

## 1. Revit's own commands

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Views open as tabs by default; Tile Views splits the drawing area so each open view shows; Tab Views puts every tiled view in the drawing area back into one tabbed window and doesn't affect views outside Revit's window. | Verified | [Revit 2023 help: Tile or Tab Views](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-DocumentPresent/files/GUID-BB63FD7F-59D4-420B-BEE7-B59E1B6A1D64.htm) (Official) | 2026-12-04 |
| Dragging a tab to a spot in the drawing area docks the view there; dragging it outside Revit's window floats it, for example onto another monitor. | Verified | Same page (Official) | 2026-12-04 |
| `PostableCommand` includes `TileViews`, `TabViews` and `CloseInactiveViews`, so `UIApplication.PostCommand` can run them. | Verified | [Revit API 2025: PostableCommand](https://rvtdocs.com/2025/f6ccdc1b-6ac3-9c49-d0bb-8a7d1877eab0) (Community mirror of the API docs) | 2026-12-04 |
| A posted command runs only after the calling script returns, so it has to be the script's last step. | Verified | [Revit API forum: Create views and group them together in tabs](https://forums.autodesk.com/t5/revit-api-forum/create-views-and-group-them-together-in-tabs/td-p/9918818) (Community) | 2026-12-04 |

## 2. The API for open views

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| `UIDocument.GetOpenUIViews()` lists the open view windows. A sheet with an activated viewport returns the viewport's view, not the sheet. | Verified | [Revit API 2026: GetOpenUIViews](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/1ac8b262-9085-07e9-cef6-85377e8c70f3.htm) (Official) | 2026-12-04 |
| `UIView` has `ViewId`, `Close`, `GetWindowRectangle` (the drawing area's screen rectangle), `GetZoomCorners`, `Zoom`, `ZoomAndCenterRectangle`, `ZoomSheetSize` and `ZoomToFit`. Nothing sets a window's size, position, tab group or tiling. | Verified | [Revit API 2026: UIView](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/2a070256-00f0-5cab-1412-bee5bbfcfc5e.htm) (Official) | 2026-12-04 |
| There is no API call to tile or place a particular view; people asking on the API forum got only the AvalonDock workaround. | Verified | [Revit API forum: Tile UIViews API?](https://forums.autodesk.com/t5/revit-api-forum/tile-uiviews-api/m-p/12885061) (Community) | 2026-12-04 |
| Setting `UIDocument.ActiveView` opens a view (as a tab in the active tab group) and makes it active; `RequestViewChange` does the same asynchronously. | Inferred | Common pyRevit practice; the forum thread above uses `RequestViewChange`. Where the new tab lands is untested. | 2026-12-04 |
| `UIView.Close()` refuses to close the last open view. | Untested | Widely reported; Tab Layouts opens the layout's views before closing others, so it never hits this. | 2026-12-04 |

## 3. AvalonDock inside Revit (unsupported)

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Revit's view tabs are drawn by AvalonDock (`Xceed.Wpf.AvalonDock.dll` in Revit's folder); its `DockingManager` and `LayoutDocumentPaneGroupControl` can be found in Revit's main window. Unsupported, may give unexpected results. | Verified | [Revit API forum: Tile UIViews API?](https://forums.autodesk.com/t5/revit-api-forum/tile-uiviews-api/m-p/12885061) (Community); pyRevit's [DocumentTabLocator.cs](https://github.com/pyrevitlabs/pyRevit/blob/master/dev/pyRevitLabs.PyRevit.Runtime/DocumentTabLocator.cs) does the same (Official pyRevit source) | 2026-12-04 |
| Each tab is a `LayoutDocument` whose `Content` is a `MFCMDIChildFrameControl` holding a `MFCMDIFrameHost`; its `document` pointer matches the Revit document's native pointer (`getMFCDoc().GetPointerValue()`, non-public), which is how pyRevit tells which project a tab belongs to. | Verified | pyRevit's [DocumentTabLocator.cs](https://github.com/pyrevitlabs/pyRevit/blob/master/dev/pyRevitLabs.PyRevit.Runtime/DocumentTabLocator.cs) (Official pyRevit source) | 2026-12-04 |
| Use the AvalonDock types already loaded in Revit, not a NuGet copy, or lookups return nothing. | Verified | [Stack Overflow: Xceed AvalonDock Revit FindFirstChild returns null](https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/63203486/xceed-avalondock-revit-mainwindow-findfirstchild-returns-nul) (Community) | 2026-12-04 |
| Layout model: `LayoutRoot.RootPanel` → `LayoutDocumentPaneGroup` (Orientation, `DockWidth`/`DockHeight`) → `LayoutDocumentPane` (one tab group) → `LayoutDocument`; floating views are `LayoutRoot.FloatingWindows` of type `LayoutDocumentFloatingWindow`. | Verified | [AvalonDock source (Xceed WPF Toolkit)](https://github.com/xceedsoftware/wpftoolkit/tree/master/ExtendedWPFToolkitSolution/Src/Xceed.Wpf.AvalonDock/Layout) (Official, community edition) | 2026-12-04 |
| Adding a `LayoutDocument` to another pane's `Children` removes it from its old pane first; `LayoutRoot.CollectGarbage()` then removes empty panes. This is how AvalonDock moves a dragged tab. | Verified | Same source: `LayoutGroup._children_CollectionChanged`, `LayoutContent.DockAsDocument` (Official, community edition) | 2026-12-04 |
| `LayoutContent.Float()` puts a tab in a new floating window; `DockAsDocument()` docks a floating one back. | Verified | Same source: `LayoutContent.cs` (Official, community edition) | 2026-12-04 |
| Revit 2025's copy of AvalonDock behaves like the community source above, and moving tabs in its model keeps the views open and Revit in step. | Untested | The first thing to test in Tab Layouts. | 2026-12-04 |
| A tab's `Title` contains the view's title (`View.Title`, for example "Floor Plan: Level 1"), possibly with the project name. | Untested | `View.Title` is "the view name plus other modifiers, such as the view type, sheet number" ([Revit API 2026: View.Title](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/bfa96650-310e-5385-3a9d-1a1248b623ce.htm), Official); the tab title format itself isn't documented. | 2026-12-04 |

## Open questions

1. Does moving `LayoutDocument`s between panes in Revit 2025 keep every view open and working (the whole Tab Layouts rebuild depends on it)?
2. What exactly is a tab's `LayoutDocument.Title`? If it doesn't contain `View.Title`, Save lists every tab as unmatched; the fix is in `layout.match_tabs`.
3. Do floating windows come back where they were on multi-monitor setups with different scaling?
4. Is the `MFCMDIFrameHost.document` field reachable from IronPython (pyRevit reads it from C#)? If not, tabs are limited to this project by title instead.
