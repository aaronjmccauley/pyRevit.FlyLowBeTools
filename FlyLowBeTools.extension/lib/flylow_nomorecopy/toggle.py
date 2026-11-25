# -*- coding: utf-8 -*-
"""On/off state for NoMoreCopy1. IronPython (Revit) only.

The state lives in pyRevit's user config (section "NoMoreCopy1", key
"enabled"), so it survives Revit restarts. The ribbon button and the
listener started by startup.py run in different pyRevit script engines,
so they talk through plain .NET delegates kept in the AppDomain: calling
a delegate runs the listener's own Python code in its own engine.
"""
import os

from System import AppDomain

from flylow_nomorecopy import CONFIG_KEY, CONFIG_SECTION, DEFAULT_ENABLED

# AppDomain slots (names are global to the Revit session).
SET_ENABLED_SLOT = "FlyLowBeTools.NoMoreCopy1.set_enabled"
STOP_SLOT = "FlyLowBeTools.NoMoreCopy1.stop"


def _config():
    from pyrevit import script
    return script.get_config(CONFIG_SECTION)


def is_enabled():
    try:
        value = _config().get_option(CONFIG_KEY, DEFAULT_ENABLED)
    except Exception:
        return DEFAULT_ENABLED
    if isinstance(value, basestring):  # noqa: F821 - IronPython 2.7
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def save_enabled(state):
    from pyrevit import script
    cfg = _config()
    setattr(cfg, CONFIG_KEY, bool(state))
    script.save_config()


def publish(set_enabled, stop):
    domain = AppDomain.CurrentDomain
    domain.SetData(SET_ENABLED_SLOT, set_enabled)
    domain.SetData(STOP_SLOT, stop)


def published_set_enabled():
    """The running listener's System.Action[bool], or None."""
    return AppDomain.CurrentDomain.GetData(SET_ENABLED_SLOT)


def stop_previous():
    """Stop a listener left by an earlier pyRevit load (Reload re-runs
    startup.py; without this every reload would add another one)."""
    domain = AppDomain.CurrentDomain
    stop = domain.GetData(STOP_SLOT)
    domain.SetData(STOP_SLOT, None)
    domain.SetData(SET_ENABLED_SLOT, None)
    if stop is not None:
        try:
            stop.Invoke()
        except Exception:
            pass


def icon_path(bundle_dir, state, theme_name):
    """on.png / off.png, or their .dark versions on the dark ribbon."""
    stem = u"on" if state else u"off"
    if theme_name == "dark":
        dark = os.path.join(bundle_dir, stem + u".dark.png")
        if os.path.exists(dark):
            return dark
    return os.path.join(bundle_dir, stem + u".png")
