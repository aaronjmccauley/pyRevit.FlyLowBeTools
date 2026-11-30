# Rhino

Rhino's physically based (PBR) materials, how far a script can build them, and how Rhino renders on its own. Written for Rhino 8. Status and source rules: see [README.md](README.md).

## 1. PBR materials

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Rhino has a Physically Based material type. | Verified | [McNeel: Working with PBR Materials](https://www.rhino3d.com/docs/guides/rendering-new/working-pbr/) (Official) | 2026-11-30 |
| Its channels are: base colour, metallic, roughness, specular (and tint), anisotropy, sheen, clearcoat (with its own roughness and bump), opacity (with IOR and roughness), emission, alpha, subsurface, ambient occlusion, bump/normal and displacement. | Verified | Rhino 8 parameter dump in [McNeel forum: PBR material in headless doc (2024)](https://discourse.mcneel.com/t/physically-based-material-in-headless-doc/182696) (Vendor staff in thread) | 2026-11-30 |
| Bump/normal and displacement are separate slots, so a material can carry both. | Verified | Same thread; [McNeel forum: PBR material with Python (2021-22)](https://discourse.mcneel.com/t/how-to-create-physically-based-material-with-python/127254) (Vendor staff) | 2026-11-30 |
| Displacement maps are centred on mid-grey: 127 pushes in, 128 pushes out. | Verified | Python PBR thread (Vendor staff, Nathan Letwory) | 2026-11-30 |
| Rhino has a built-in way to build a PBR material from a folder of maps named in Poliigon style. | Untested | None found in the pages read. Assume a script has to match files to slots. | 2026-11-30 |

## 2. Building materials by script

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| A Python script can create a PBR material, attach an image to its base colour (`TextureType.PBR_BaseColor`) and add it to the document. | Verified | [rhipy: Create PBR material with textures](https://jesterking.github.io/rhipy/create_pbr_material_with_textures.html) (Vendor staff, Nathan Letwory); Python PBR thread, where the asker confirmed it worked (2021) | 2026-11-30 |
| The roughness, normal and other slots work the same way (other `TextureType.PBR_*` values). | Inferred | Same API pattern; no example for each slot found | 2026-11-30 |
| A second route: create the content by its type ID, then set values with `SetParameter` between `BeginChange` and `EndChange`. | Verified | Headless doc thread (Vendor staff) | 2026-11-30 |
| In 2022, some values set by script (sheen, specularity) didn't show in Rhino's material panel although they were saved. Logged as RH-69463. | Verified (for 2022) | Python PBR thread (Vendor staff) | 2026-11-30 |
| Building PBR materials in a headless (no window) Rhino had problems in 2024: "material is not attached to a document". | Verified (for 2024) | Headless doc thread | 2026-11-30 |
| A script can put a different material on an object for each render. | Inferred | Objects take a render material by script (headless thread shows `obj.RenderMaterial`); swapping per render not tested | 2026-11-30 |

## 3. Rendering without Enscape

Rhino's own renderer ("Rhino Render", built on Cycles; "Raytraced" is the same engine in a viewport).

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| The Render command renders with the current renderer into a separate window. Quality presets: Low 15, Draft 50, Good 500, Final 1500 samples. It can render the current viewport, a named view or a snapshot. | Verified | [McNeel: Render command (Rhino 8)](https://docs.mcneel.com/rhino/8/help/en-us/commands/render.htm) (Official) | 2026-11-30 |
| `SaveRenderWindowAs` saves the render (jpg, png, tif and others) and `CloseRenderWindow` closes it, so a script can render many images in a row. `BatchRenderNamedViews` also exists. | Verified | Same page (Official) | 2026-11-30 |
| Rhino can run commands at startup from the Windows command line: `Rhino.exe /runscript="..." file.3dm`, including render, save and exit, with `/nosplash`. | Verified | [McNeel: Running Rhino from the command line (2018)](https://developer.rhino3d.com/guides/cpp/running-rhino-from-command-line/) (Official) | 2026-11-30 |
| Saving a Raytraced viewport from a script can save too early, before the passes finish. Running `_-ViewCaptureToFile` with a pass count fixes it. | Verified | [McNeel forum: Saving Raytraced renders from script (2019-21)](https://discourse.mcneel.com/t/issue-programmatically-saving-raytraced-cycles-renderings/92655) (Vendor staff) | 2026-11-30 |
| So Rhino can render a batch of vignettes fully unattended, with no clicks. | Inferred | From the rows above; not tested end to end | 2026-11-30 |

## 4. Rhino vs. Revit + Enscape, for vignettes

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| A Rhino Render image won't exactly match what designers see in Revit + Enscape, because it's a different renderer. | Inferred | Different engines; not compared side by side | 2026-11-30 |
| A Rhino + Enscape image matches Revit + Enscape closely if Enscape reads the same maps from both. | Untested | Depends on the Enscape open questions (see [enscape.md](enscape.md)) | 2026-11-30 |
| Displacement is the map Rhino has a slot for and Revit doesn't (Revit only gets it through Enscape's editor). | Inferred | Rhino slot list above vs. [revit-materials.md](revit-materials.md) | 2026-11-30 |

## Open questions

1. Do the roughness and normal `PBR_*` texture slots work from Python like base colour does, in Rhino 8?
2. Does a full unattended loop (swap material, render, save) run cleanly in Rhino 8?
3. Which Rhino version and licences does the office have?
