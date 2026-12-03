# -*- coding: utf-8 -*-
"""What the Update & Reload button shows about updates waiting on GitHub.
Pure Python, so pytest runs it.

The background check itself is in flylow_session.watcher (IronPython). It
fetches, counts how far the install folder is behind its GitHub branch,
and asks this module which icon and tooltip to show:

    behind > 0   update.png (the arrow with a dot) and a tooltip line
                 saying how many updates are waiting
    otherwise    icon.png and the tooltip from bundle.yaml

A failed check (offline, GitHub down) changes nothing: no dot appears
from a failure, and a dot already showing stays until a check succeeds.
"""
import os

FIRST_CHECK_SECONDS = 15        # after pyRevit loads, so Revit settles first
CHECK_EVERY_SECONDS = 30 * 60   # then every 30 minutes
STOP_WAIT_SECONDS = 10          # longest Update & Reload waits for a check

ICON_STEM = u"icon"
UPDATE_STEM = u"update"

# Marks the line this module adds to the tooltip, so it can be taken off
# again without touching the text from bundle.yaml.
STATUS_MARK = u"● "        # ●


def has_update(behind):
    """True when GitHub has commits the install folder doesn't."""
    try:
        return int(behind or 0) > 0
    except (TypeError, ValueError):
        return False


def status_line(behind):
    """The tooltip's first line while updates are waiting, else None."""
    if not has_update(behind):
        return None
    count = int(behind)
    noun = u"update" if count == 1 else u"updates"
    return (u"{0}{1} {2} waiting on GitHub. Click to get {3}."
            .format(STATUS_MARK, count, noun,
                    u"it" if count == 1 else u"them"))


def strip_status(tooltip):
    """The tooltip without a status line added earlier."""
    text = tooltip or u""
    if text.startswith(STATUS_MARK):
        _, _, rest = text.partition(u"\n\n")
        return rest
    return text


def tooltip(base, behind):
    """The full tooltip: status line (if any) above the bundle.yaml text."""
    base = strip_status(base)
    line = status_line(behind)
    if line is None:
        return base
    if not base:
        return line
    return line + u"\n\n" + base


def icon_path(bundle_dir, behind, theme_name):
    """icon.png or update.png, or their .dark versions on the dark ribbon.
    Falls back to the light file if a .dark one is missing."""
    stem = UPDATE_STEM if has_update(behind) else ICON_STEM
    if theme_name == "dark":
        dark = os.path.join(bundle_dir, stem + u".dark.png")
        if os.path.exists(dark):
            return dark
    return os.path.join(bundle_dir, stem + u".png")
