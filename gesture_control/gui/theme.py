"""Central application palettes and the application-wide style sheet."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette

_DARK = {
    "BG": "#14171a",
    "SIDEBAR": "#0f1214",
    "CARD": "#1c2024",
    "CARD_HOVER": "#23282d",
    "BORDER": "#2b3137",
    "TEXT": "#eef1f3",
    "MUTED": "#98a2ab",
    "ACCENT": "#3cd7c8",
    "ACCENT_DARK": "#10312e",
    "ON_ACCENT": "#06201d",
    "ACCENT_HOVER": "#5ae3d6",
    "AMBER": "#f5af3c",
    "RED": "#ef5350",
    "RED_HOVER": "#f26f6d",
    "DISABLED": "#5f6972",
    "PREVIEW": "#0b0d0f",
    "WHITE": "#ffffff",
    "HAND": "#dde6e8",
}
_LIGHT = {
    "BG": "#f3f6f7",
    "SIDEBAR": "#e8eef0",
    "CARD": "#ffffff",
    "CARD_HOVER": "#edf2f3",
    "BORDER": "#d3dfe1",
    "TEXT": "#17252b",
    "MUTED": "#53656d",
    "ACCENT": "#087b72",
    "ACCENT_DARK": "#d8efec",
    "ON_ACCENT": "#ffffff",
    "ACCENT_HOVER": "#06675f",
    "AMBER": "#855100",
    "RED": "#b4232a",
    "RED_HOVER": "#951b22",
    "DISABLED": "#87969a",
    "PREVIEW": "#e6edef",
    "WHITE": "#ffffff",
    "HAND": "#bdcbd0",
}

BG = _DARK["BG"]
SIDEBAR = _DARK["SIDEBAR"]
CARD = _DARK["CARD"]
CARD_HOVER = _DARK["CARD_HOVER"]
BORDER = _DARK["BORDER"]
TEXT = _DARK["TEXT"]
MUTED = _DARK["MUTED"]
ACCENT = _DARK["ACCENT"]
ACCENT_DARK = _DARK["ACCENT_DARK"]
ON_ACCENT = _DARK["ON_ACCENT"]
ACCENT_HOVER = _DARK["ACCENT_HOVER"]
AMBER = _DARK["AMBER"]
RED = _DARK["RED"]
RED_HOVER = _DARK["RED_HOVER"]
DISABLED = _DARK["DISABLED"]
PREVIEW = _DARK["PREVIEW"]
WHITE = _DARK["WHITE"]
HAND = _DARK["HAND"]

_MODE = "dark"
_APP = None
_CONNECTED_HINTS = None


def _activate_palette(colors: dict[str, str]) -> None:
    global BG, SIDEBAR, CARD, CARD_HOVER, BORDER, TEXT, MUTED, ACCENT
    global ACCENT_DARK, ON_ACCENT, ACCENT_HOVER, AMBER, RED, RED_HOVER
    global DISABLED, PREVIEW, WHITE, HAND
    BG = colors["BG"]
    SIDEBAR = colors["SIDEBAR"]
    CARD = colors["CARD"]
    CARD_HOVER = colors["CARD_HOVER"]
    BORDER = colors["BORDER"]
    TEXT = colors["TEXT"]
    MUTED = colors["MUTED"]
    ACCENT = colors["ACCENT"]
    ACCENT_DARK = colors["ACCENT_DARK"]
    ON_ACCENT = colors["ON_ACCENT"]
    ACCENT_HOVER = colors["ACCENT_HOVER"]
    AMBER = colors["AMBER"]
    RED = colors["RED"]
    RED_HOVER = colors["RED_HOVER"]
    DISABLED = colors["DISABLED"]
    PREVIEW = colors["PREVIEW"]
    WHITE = colors["WHITE"]
    HAND = colors["HAND"]


def _stylesheet() -> str:
    return f"""
* {{ font-family: "Segoe UI"; font-size: 13px; color: {TEXT}; }}
QMainWindow, QDialog, QStackedWidget, QScrollArea, #page {{ background: {BG}; }}
QScrollArea {{ border: none; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}

#sidebar {{ background: {SIDEBAR}; }}
#brand {{ font-size: 15px; font-weight: 600; padding: 0 16px; }}
#navButton {{
    background: transparent; border: none; border-radius: 8px;
    padding: 10px 14px; text-align: left; color: {MUTED}; font-size: 14px;
}}
#navButton:hover {{ background: {CARD}; color: {TEXT}; }}
#navButton:checked {{ background: {ACCENT_DARK}; color: {ACCENT}; font-weight: 600; }}
#sidebarStatus {{ color: {MUTED}; padding: 0 16px; font-size: 12px; }}

#title {{ font-size: 22px; font-weight: 600; }}
#subtitle, #muted {{ color: {MUTED}; }}
#section {{ font-size: 14px; font-weight: 600; }}
#accentText {{ color: {ACCENT}; }}
#warning {{ color: {AMBER}; }}
#error {{ color: {RED}; }}
#rowTitle {{ font-size: 14px; font-weight: 600; }}

#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
#poseCard {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
#poseCard:hover {{ border-color: {MUTED}; }}
#poseCard[selected="true"] {{ border: 2px solid {ACCENT}; background: {ACCENT_DARK}; }}
#tileValue {{ font-size: 24px; font-weight: 600; }}
#tileLabel {{ color: {MUTED}; font-size: 12px; }}
#preview {{ background: {PREVIEW}; border-radius: 8px; color: {MUTED}; }}
#miniView {{ background: {BG}; border: 1px solid {BORDER}; }}
#miniPicture {{ background: {PREVIEW}; color: {MUTED}; }}
#miniTitle {{ font-size: 15px; font-weight: 600; }}
#miniTitle[tone="active"] {{ color: {ACCENT}; }}
#miniTitle[tone="paused"] {{ color: {AMBER}; }}
#miniDetail {{ color: {MUTED}; font-size: 12px; }}

QPushButton {{
    background: {CARD_HOVER}; border: 1px solid {BORDER}; border-radius: 7px;
    padding: 7px 14px; min-height: 18px;
}}
QPushButton:hover {{ border-color: {MUTED}; background: {CARD}; }}
QPushButton:disabled {{ color: {DISABLED}; border-color: {BORDER}; }}
QPushButton#primary {{ background: {ACCENT}; color: {ON_ACCENT}; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: {CARD_HOVER}; color: {DISABLED}; }}
QPushButton#startButton {{
    background: {ACCENT}; color: {ON_ACCENT}; border: none; font-weight: 700;
    font-size: 15px; padding: 10px 34px; border-radius: 9px;
}}
QPushButton#startButton:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#startButton[running="true"] {{ background: {RED}; color: {WHITE}; }}
QPushButton#startButton[running="true"]:hover {{ background: {RED_HOVER}; }}
QPushButton#startButton:disabled {{ background: {CARD_HOVER}; color: {DISABLED}; }}
QPushButton#danger {{ color: {RED}; }}
QPushButton#danger:hover {{ border-color: {RED}; }}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 6px;
    padding: 5px 8px; min-height: 18px; selection-background-color: {ACCENT_DARK};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background: {CARD}; border: 1px solid {BORDER}; selection-background-color: {ACCENT_DARK};
}}
QMenu {{ background: {CARD}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 20px; border-radius: 4px; }}
QMenu::item:selected {{ background: {ACCENT_DARK}; }}
QMenu::item:disabled {{ color: {MUTED}; }}
QRadioButton {{ spacing: 8px; }}
QListWidget {{ background: transparent; border: none; color: {MUTED}; font-size: 12px; }}
QListWidget::item {{ padding: 3px 0; border: none; }}
QSlider::groove:horizontal {{ background: {BORDER}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 14px; margin: -5px 0; border-radius: 7px; }}
QProgressBar {{ background: {BORDER}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


def _effective_mode(mode: str, app, system_scheme=None) -> str:
    if mode != "system":
        return mode
    scheme = system_scheme if system_scheme is not None else app.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Light:
        return "light"
    if scheme == Qt.ColorScheme.Dark:
        return "dark"
    return "dark" if app.palette().color(QPalette.ColorRole.Window).lightness() < 128 else "light"


def apply(app, mode: str, system_scheme=None) -> None:
    """Apply a saved mode and follow system appearance changes when requested."""
    global _MODE, _APP, _CONNECTED_HINTS, STYLE
    if mode not in {"dark", "light", "system"}:
        raise ValueError("Theme must be 'dark', 'light', or 'system'.")
    _MODE = mode
    _APP = app
    _activate_palette(_DARK if _effective_mode(mode, app, system_scheme) == "dark" else _LIGHT)
    STYLE = _stylesheet()
    app.setStyleSheet(STYLE)
    hints = app.styleHints()
    if hints is not _CONNECTED_HINTS:
        hints.colorSchemeChanged.connect(_system_color_scheme_changed)
        _CONNECTED_HINTS = hints


def _system_color_scheme_changed(_scheme) -> None:
    if _APP is not None and _MODE == "system":
        apply(_APP, _MODE, _scheme)


_activate_palette(_DARK)
STYLE = _stylesheet()
