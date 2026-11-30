# Enscape

What Enscape (by Chaos) reads from Revit and Rhino, how it renders, and how far it can be automated. The current release named on Chaos's site is **Enscape 4.22** ([What's new](https://www.chaos.com/enscape/whats-new), Official, checked 2026-11-30). Which version the office runs: not yet recorded.

Chaos moved its docs from learn.enscape3d.com to documentation.chaos.com, which our research tools can't read (it needs JavaScript). Old learn.enscape3d.com links now land on the docs home page. The sources below are the Chaos blog and the Chaos docs on Atlassian. Status and source rules: see [README.md](README.md).

## 1. What Enscape reads from Revit materials

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Enscape renders from the Revit **Appearance** asset only when its Material Selection setting (Enscape General Settings > Revit tab) is on Appearance. On Graphics it uses the shaded-view colours. | Verified | [Chaos: Enscape for Revit, Materials](https://docs-chaos.atlassian.net/wiki/spaces/EREVIT/pages/128385040/Materials) (Official); [Chaos blog: 9 tips, Revit and Enscape material editors (Feb 2026)](https://blog.chaos.com/9-tips-revit-and-enscape-material-editors) (Official) | 2026-11-30 |
| Enscape's Material Editor in Revit only works on **legacy Generic** appearances. A material with a class-specific appearance (Masonry, for example) won't show in it until its appearance is replaced with Generic. | Verified | 9 tips (Official); [Chaos blog: Managing custom materials (Jun 2026)](https://blog.chaos.com/managing-custom-materials) (Official) | 2026-11-30 |
| Revit **Advanced** (physically based) materials still render in Enscape "with a few minor exceptions", but don't appear in Enscape's Material Editor. | Verified | Managing custom materials (Official) | 2026-11-30 |
| Which exceptions, and whether Advanced materials ever look washed out: not listed by Chaos. An Autodesk class handout by Dan Stine suggests falling back to Generic when they do. | Untested | Handout cited in the material library thread, not re-read here | 2026-11-30 |
| Edits made in Enscape's Material Editor change the actual Revit material. | Verified | 9 tips (Official) | 2026-11-30 |
| Enscape uses roughness rather than glossiness in its own editor. | Verified | 9 tips (Official) | 2026-11-30 |
| Enscape reads the **image** in a Revit Generic material's Glossiness slot (not just the slider). | Untested | No source found. Test: gloss map on a tile material, check whether the grout renders matte. | 2026-11-30 |
| Enscape finds texture images through Revit's Additional render appearance paths. | Verified | Enscape for Revit, Materials (Official) | 2026-11-30 |
| Material name keywords (for example "Glass", "Water") still change how Enscape treats a material. | Verified | Enscape for Revit, Materials (Official) | 2026-11-30 |

## 2. Enscape's own Material Editor

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Material types: Generic, Carpet, Clearcoat, Foliage, Glass, Grass, Self-illuminated, Water. | Verified | Enscape for Revit, Materials (Official) | 2026-11-30 |
| Slots: Albedo (colour or image, with image fade and tint), Transparency (opacity image, refraction, frosted glass), Height (one image with a type of Bump, Normal or Displacement), Reflections (roughness with its own image, metallic, specular). | Verified | Enscape for Revit, Materials (Official) | 2026-11-30 |
| Normal maps must be RGB. Bump maps are greyscale. | Verified | Enscape for Revit, Materials (Official); [Chaos blog: Revit materials in Enscape, stone and masonry (Jul 2026)](https://blog.chaos.com/best-practices-revit-materials-enscape-stone-masonry) (Official) | 2026-11-30 |
| **Displacement** (real depth without extra geometry) is available here, and is not compatible with transparent materials. | Verified | Same two pages (Official) | 2026-11-30 |
| No modelling program Enscape supports stores the texture images inside the project file. | Verified | Managing custom materials (Official) | 2026-11-30 |
| Textures imported through the editor go to a storage folder set from the editor's gear icon. It defaults to a local folder, and a coworker opening the project without access to it must re-import and reassign. Pointing it at a network folder avoids that. | Verified | Enscape for Revit, Materials (Official) | 2026-11-30 |
| Materials can be shared as `.matpkg` packages, which move between Revit, SketchUp and Rhino. | Verified | Managing custom materials (Official) | 2026-11-30 |
| A script can fill in Enscape-only settings (displacement, Enscape roughness map). | Untested | No documented scripting interface found. Unlikely without one. | 2026-11-30 |

**Correction:** an earlier design note said Enscape keeps its editor settings "in its own library folder, outside the Revit model". The sources say the edits change the Revit material itself; what lives outside the model is the texture image files (2026-11-30).

## 3. Rendering

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| **Batch Rendering** renders several saved views and panoramas at once: tick the views, choose an output folder. Each view uses the visual preset linked to it, so settings can differ per view. | Verified | [Chaos blog: Export options in Enscape (Feb 2026)](https://blog.chaos.com/export-options-in-enscape) (Official) | 2026-11-30 |
| Export options work the same in Revit, SketchUp, Archicad and Rhino (except "render image into document", Revit only). | Verified | Same page (Official) | 2026-11-30 |
| The **Screenshot** command saves to a default folder with a timestamp in the file name. | Verified | Same page (Official) | 2026-11-30 |
| How Batch Rendering names its output files (for example after the view name). | Untested | Not stated. Matters for sorting batch output into material folders. | 2026-11-30 |
| Batch Rendering renders a list of views; it can't render one view several times with a different material each time. | Inferred | From the description above | 2026-11-30 |

## 4. Automation

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Enscape has no documented scripting API or command line. | Inferred | None found in Chaos's docs or blog. Forum users said so in 2018-2019 ([McNeel forum, 2019](https://discourse.mcneel.com/t/enscape-scipting-python-rhinoscript/76988/4), Community). Old, so re-check. | 2026-11-30 |
| In Rhino, Enscape adds commands such as `_EnscapeStartCommand` and `_EnscapeTakeScreenshotCommand`. | Verified | [McNeel forum: Script help needed (2018)](https://discourse.mcneel.com/t/script-help-needed/53710) (Community); [Chaos forum: Command to ask Enscape to refresh (2018)](https://forums.chaos.com/t/command-to-ask-enscape-to-refresh/165146) (Community) | 2026-11-30 |
| Calling those commands from a script was unreliable in 2018: the screenshot command stopped for a save dialog, and users fell back on fixed waits and simulated key presses. Enscape also didn't refresh until a running Python script ended. | Verified (for 2018) | Same two threads (Community) | 2026-11-30 |
| A script loop in Rhino 8 (swap material, screenshot, file the image) works reliably with current Enscape. | Untested | Nothing newer than 2018 found. Needs a test on Aaron's machine. | 2026-11-30 |

## 5. Enscape for Rhino materials

| Claim | Status | Source | Checked |
| --- | --- | --- | --- |
| Enscape for Rhino works alongside Rhino's own Material Editor, and adds its own Enscape Material Editor on top of Rhino materials. | Verified | [Chaos: Enscape for Rhino](https://www.chaos.com/enscape/rhino-rendering) (Official) | 2026-11-30 |
| The Enscape editor needs a named material in Rhino first, then maps (colour, roughness, normal or displacement) are assigned in Enscape. | Verified | [Lightbeans: textures in Enscape (2024)](https://lightbeans.com/en/blog/tutorials/how-to-use-lightbeans-textures-in-enscape) (Community) | 2026-11-30 |
| Enscape reads a Rhino **PBR** material's maps (base colour, roughness, normal, metallic) directly, with no Enscape editor step. | Untested | Claimed in the material library thread; no source found. Decides whether Rhino PBR materials built by script render correctly in Enscape. | 2026-11-30 |
| Where Enscape stores its editor settings in a Rhino file. | Untested | Not documented in what we could read | 2026-11-30 |

## Open questions

1. Does Enscape for Rhino read a scripted Rhino PBR material's roughness and normal maps without the Enscape editor?
2. Does Enscape for Revit read the Generic Glossiness image?
3. How does Batch Rendering name its files?
4. Does a scripted Rhino 8 loop of `_EnscapeTakeScreenshotCommand` still need key-press workarounds?
5. Which Revit Advanced material features does Enscape not support?
6. Which Enscape version does the office run?
