# -*- coding: utf-8 -*-
"""NoMoreCopy1 toggle: click to turn rename-on-duplicate on or off.

The listener itself is started by the extension's startup.py; this button
only flips the saved state and tells the running listener.
"""
import os

from pyrevit import script
from pyrevit.coreutils.ribbon import ICON_LARGE

from flylow_nomorecopy import APP_NAME, toggle
from flylow_ui import theme


def __selfinit__(script_cmp, ui_button_cmp, __rvt__):
    """Show the saved on/off state on the ribbon at startup."""
    try:
        ui_button_cmp.set_icon(
            toggle.icon_path(script_cmp.directory, toggle.is_enabled(),
                             theme.revit_theme()),
            icon_size=ICON_LARGE)
    except Exception:
        pass
    return True


def _toggle():
    logger = script.get_logger()
    state = not toggle.is_enabled()
    toggle.save_enabled(state)
    set_enabled = toggle.published_set_enabled()
    if set_enabled is not None:
        set_enabled.Invoke(state)
    else:
        # startup.py didn't run or failed: start the listener from here.
        from flylow_nomorecopy import listener
        listener.start(__revit__, logger)  # noqa: F821 - from pyRevit
    folder = os.path.dirname(os.path.abspath(__file__))
    ribbon = theme.revit_theme()
    try:
        script.toggle_icon(state,
                           on_icon_path=toggle.icon_path(folder, True, ribbon),
                           off_icon_path=toggle.icon_path(folder, False,
                                                          ribbon))
    except TypeError:
        # Older pyRevit without icon paths: uses on.png / off.png.
        script.toggle_icon(state)
    logger.debug(u"{0} {1}".format(APP_NAME, u"on" if state else u"off"))


if __name__ == "__main__":
    _toggle()
