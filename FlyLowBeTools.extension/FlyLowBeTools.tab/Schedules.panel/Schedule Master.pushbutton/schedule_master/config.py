"""Every threshold, name and colour in one place. Pure Python."""

APP_NAME = "Schedule Master"

# pyRevit config option that remembers the Sync toggle.
SYNC_OPTION = "sync_active_view"
# Prefix of every transaction the tool creates. doc_watch ignores commits
# that start with it, so the tool's own saves don't raise the stale banner.
TRANSACTION_PREFIX = "Schedule Master"

# Worksharing: suggest Synchronize with Central after a save that borrows
# more than this many elements.
SYNC_NUDGE_THRESHOLD = 25

# Warn before loading schedules with more rows than this.
LARGE_SCHEDULE_ROWS = 5000

# Review flags a length that changes by more than this factor.
LENGTH_CHANGE_FACTOR = 10.0

# Relative tolerance when comparing doubles (internal units).
DOUBLE_TOLERANCE = 1e-9

# Undo history depth (operations, not cells).
UNDO_DEPTH = 200

# Grid column width limits in px.
COLUMN_MIN_WIDTH = 70
COLUMN_MAX_WIDTH = 260
COLUMN_CHAR_WIDTH = 7.5

# Delay before parsing typed lengths through Revit, in ms.
PARSE_DELAY_MS = 150

# Theme palettes. Keys match the brush resources in ui/styles.xaml.
PALETTES = {
    "dark": {
        "Bg": "#2B2D31", "Panel": "#1F2023", "Fg": "#E6E6E6",
        "FgMuted": "#A0A4AA", "FgLocked": "#C2C5CA", "Border": "#45484E",
        "Header": "#33363B", "GridLine": "#3A3D42", "AltRow": "#25272B",
        "Accent": "#4C8DD6",
        "AccentFg": "#FFFFFF", "ButtonBg": "#3A3D43",
        "ButtonHover": "#464A51", "ButtonPressed": "#2F6FB5",
        "Selection": "#2F5E8F", "ScrollThumb": "#5A5E66",
        "BannerInfo": "#24384F", "BannerWarn": "#4A3A1C",
        "StateEdited": "#203A57", "StateLocked": "#2D2E32",
        "StateOwned": "#3A2F45", "StateInvalid": "#5A2326",
        "StateConflict": "#55441B", "StatePending": "#26364A",
        "StateSkipped": "#4A2F1C", "StateLeft": "#333333",
        "StateDeleted": "#3D2A30",
        "InvalidBorder": "#E5534B",
    },
    "light": {
        "Bg": "#F5F6F7", "Panel": "#FFFFFF", "Fg": "#1E1E1E",
        "FgMuted": "#5A5F66", "FgLocked": "#3F444A", "Border": "#C9CDD2",
        "Header": "#ECEEF0", "GridLine": "#E1E4E8", "AltRow": "#F8F9FA",
        "Accent": "#2F6FB5",
        "AccentFg": "#FFFFFF", "ButtonBg": "#FFFFFF",
        "ButtonHover": "#E9EDF2", "ButtonPressed": "#D5E3F3",
        "Selection": "#CFE3FA", "ScrollThumb": "#B5BAC1",
        "BannerInfo": "#E3EEFA", "BannerWarn": "#FCF0D8",
        "StateEdited": "#DCEBFB", "StateLocked": "#F0F1F2",
        "StateOwned": "#EFE6F7", "StateInvalid": "#FBE0E0",
        "StateConflict": "#FBEFCF", "StatePending": "#E8F0FA",
        "StateSkipped": "#FBE6D6", "StateLeft": "#EEEEEE",
        "StateDeleted": "#F4E3E8",
        "InvalidBorder": "#D1242F",
    },
}

# Cell state -> brush key in PALETTES.
STATE_BRUSHES = {
    "edited": "StateEdited",
    "locked": "StateLocked",
    "owned": "StateOwned",
    "invalid": "StateInvalid",
    "conflict": "StateConflict",
    "pending": "StatePending",
    "skipped": "StateSkipped",
    "left": "StateLeft",
    "deleted": "StateDeleted",
}
