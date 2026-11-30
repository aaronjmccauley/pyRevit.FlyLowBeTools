# Reload

Reload pyRevit without leaving the FlyLowBeTools tab. It's the first button on the tab, on the **FlyLow** panel, in `FlyLowBeTools.tab/FlyLow.panel/Reload.pushbutton`.

Targets Revit 2025, pyRevit 6.4, IronPython 2.7. Version 1.0.0.

## Use

Click **Reload** after pulling a FlyLowBeTools update, or whenever a tool, button or icon has changed. It works with no model open.

It runs pyRevit's own reload, exactly like pyRevit → **Reload**, so:

- **Every pyRevit extension reloads**, not only FlyLowBeTools. The ribbon flickers while the tabs are rebuilt.
- **Memory grows a little with each reload**, because Revit can't unload old Python code. That's fine a few times a session; restart Revit if it starts to feel slow.
- **NoMoreCopy1 keeps working**: its listener restarts by itself, in the on/off state you left it in, and the old one is stopped first so you never get two rename boxes.

## Open windows

A reload clears the code behind any FlyLowBeTools window that stays open, so the window would stop responding, and Schedule Master would lose unsaved edits. If **Valet Lite** or **Schedule Master** is open, Reload says so and does nothing. Close them (save Schedule Master's edits first) and click Reload again.

pyRevit's own Reload button doesn't make this check, so prefer this one while those windows are open.

## Development

- Button: `FlyLowBeTools.tab/FlyLow.panel/Reload.pushbutton/script.py`.
- Open-window check: `lib/flylow_session/`. A tool with a modeless window that should block a reload puts the window in an AppDomain slot while it's open, clears the slot when it closes, and adds the slot to `flylow_session.WINDOWS`. Valet Lite uses `ValetLite.MainWindow`; Schedule Master uses `FlyLowBeTools.ScheduleMaster.MainWindow`.
- Panel order: `FlyLowBeTools.tab/bundle.yaml` lists the panels left to right. Add every new panel there (a test checks it).
- Icon: `python3 dev/make_reload_icon.py` redraws `icon.png` and `icon.dark.png`.
- Tests: `tests/reload/`.
