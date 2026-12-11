"""Shared constants, asset helpers and the pixel-art stylesheet."""

import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

if getattr(sys, "frozen", False):
    ASSETS = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "assets"
else:
    ASSETS = Path(__file__).resolve().parents[1] / "assets"

ORBS = ("poke_ball", "great_ball", "ultra_ball", "master_ball", "premier_ball", "luxury_ball")
BALL_NAMES = {"poke_ball": "Poké Ball", "great_ball": "Great Ball", "ultra_ball": "Ultra Ball",
              "master_ball": "Master Ball", "premier_ball": "Premier Ball", "luxury_ball": "Luxury Ball"}
POKEMON = ("pikachu", "charmander", "bulbasaur", "squirtle", "eevee", "jigglypuff")

PALETTES = {
    "dark": dict(BG="#121212", PANEL="#1e1e22", BORDER="#34343c", TEXT="#f2f2f2", MUTED="#9a9aa5",
                 ACCENT="#ffd56b", BTN="#f08a80", BTN_TEXT="#1a1a1a", ALT="#18181c", HOVER="#2b2b32",
                 HEADER="#2a2a30", SCROLL="#3d3d46", SCROLL_H="#55555f"),
    "light": dict(BG="#ffffff", PANEL="#f4f5f7", BORDER="#d8dce2", TEXT="#1f2430", MUTED="#6b7280",
                  ACCENT="#d6483c", BTN="#f08a80", BTN_TEXT="#1f2430", ALT="#fafbfc", HOVER="#e8eaef",
                  HEADER="#e6e9ee", SCROLL="#c4c9d2", SCROLL_H="#a8afbb"),
}
GOLD, GREEN, RED = "#ffd56b", "#6fd08c", "#ff7b7b"
FONT = "'Segoe UI', 'Segoe UI Variable', sans-serif"
MODE = "dark"
# current palette, available as theme.BG, theme.PANEL, ... (read at paint time)
BG = PANEL = BORDER = TEXT = MUTED = ACCENT = BTN = BTN_TEXT = ALT = HOVER = HEADER = SCROLL = SCROLL_H = ""


@lru_cache(maxsize=64)
def picture(name, size):
    pix = QPixmap(str(ASSETS / name))
    return pix.scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)


def orb_icon(key):
    return QIcon(picture(f"orb_{key}.png", 32))


def pokemon_icon(key):
    return QIcon(picture(f"pokemon_{key}.png", 32))


def app_icon():
    return QIcon(str(ASSETS / "app_icon.ico"))


def build_style(mode):
    """Switch the active palette and return the matching application stylesheet."""
    global MODE
    MODE = mode if mode in PALETTES else "dark"
    globals().update(PALETTES[MODE])
    BG, PANEL, BORDER, TEXT, MUTED, ACCENT, BTN, BTN_TEXT, ALT, HOVER, HEADER, SCROLL, SCROLL_H = (
        PALETTES[MODE][k] for k in ("BG", "PANEL", "BORDER", "TEXT", "MUTED", "ACCENT", "BTN", "BTN_TEXT",
                                    "ALT", "HOVER", "HEADER", "SCROLL", "SCROLL_H"))
    return f"""
QWidget {{ background:{BG}; color:{TEXT}; font: 13px {FONT}; }}
QMainWindow, QDialog {{ background:{BG}; }}
QLabel {{ background:transparent; }}
QLabel#heading {{ font:600 20px {FONT}; color:{ACCENT}; padding:6px 0; }}
QLabel#muted {{ color:{MUTED}; }}
QLabel#cardTerm {{ font:600 32px {FONT}; color:{ACCENT}; padding:18px; background:{PANEL}; border:2px solid {BORDER}; border-radius:16px; }}
QLabel#cardTerm[state="ok"] {{ border-color:{GREEN}; }}
QLabel#cardTerm[state="bad"] {{ border-color:{RED}; }}
QLabel#details {{ background:{PANEL}; border:2px solid {BORDER}; border-radius:14px; padding:14px; font-size:14px; }}
QLabel#statValue {{ font:600 26px {FONT}; color:{ACCENT}; }}
QLabel#statName {{ color:{MUTED}; font-size:11px; }}
QFrame#card {{ background:{PANEL}; border:2px solid {BORDER}; border-radius:14px; }}
QFrame#card QLabel {{ background:transparent; }}
QPushButton {{ background:{BTN}; color:{BTN_TEXT}; border:none; border-radius:12px; padding:10px 18px; font:600 13px {FONT}; }}
QPushButton:hover {{ background:{GOLD}; }}
QPushButton:pressed {{ background:#e0b94f; }}
QPushButton:disabled {{ background:#4a5a78; color:#8190aa; }}
QPushButton:focus {{ outline:none; border:2px solid {GOLD}; }}
QPushButton#ghost {{ background:{PANEL}; color:{TEXT}; border:1px solid {BORDER}; }}
QPushButton#ghost:hover {{ background:{HOVER}; }}
QPushButton#good {{ background:{GREEN}; }}
QPushButton#good:hover {{ background:#9bf0b3; }}
QPushButton#bad {{ background:{RED}; }}
QPushButton#bad:hover {{ background:#ff9a9a; }}
QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background:{PANEL}; color:{TEXT}; border:1px solid {BORDER}; border-radius:10px; padding:7px 10px; selection-background-color:{BTN}; selection-color:{BTN_TEXT}; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border:2px solid {GOLD}; }}
QComboBox::drop-down, QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ border:none; width:20px; background:transparent; }}
QComboBox QAbstractItemView {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:8px; selection-background-color:{BTN}; selection-color:{BTN_TEXT}; outline:none; }}
QTableWidget {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:12px; gridline-color:transparent;
    alternate-background-color:{ALT}; selection-background-color:{BTN}; selection-color:{BTN_TEXT}; }}
QTableWidget::item {{ padding:6px; border:none; }}
QTabWidget::pane {{ border:1px solid {BORDER}; border-radius:14px; padding:14px; top:-1px; }}
QTabBar::tab {{ background:{PANEL}; padding:10px 20px; border:1px solid {BORDER}; border-top-left-radius:12px; border-top-right-radius:12px; margin-right:4px; }}
QTabBar::tab:selected {{ background:{BTN}; color:{BTN_TEXT}; font-weight:600; }}
QTabBar::tab:hover:!selected {{ background:{HOVER}; }}
QHeaderView::section {{ background:{HEADER}; color:{TEXT}; padding:8px; border:none; font-weight:600; }}
QProgressBar {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:8px; height:16px; text-align:center; color:{TEXT}; }}
QProgressBar::chunk {{ background:{GOLD}; border-radius:7px; }}
QCheckBox {{ spacing:8px; }}
QCheckBox::indicator {{ width:16px; height:16px; border:1px solid {BORDER}; border-radius:5px; background:{PANEL}; }}
QCheckBox::indicator:checked {{ background:{GOLD}; }}
QScrollBar:vertical {{ background:transparent; width:12px; margin:2px; }}
QScrollBar::handle:vertical {{ background:{SCROLL}; min-height:28px; border-radius:5px; }}
QScrollBar::handle:vertical:hover {{ background:{SCROLL_H}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
QToolTip {{ background:{PANEL}; color:{TEXT}; border:1px solid {BORDER}; padding:5px; border-radius:6px; }}
QMenu {{ background:{PANEL}; color:{TEXT}; border:1px solid {BORDER}; border-radius:10px; padding:6px; }}
QMenu::item {{ padding:7px 24px; border-radius:7px; }}
QMenu::item:selected {{ background:{BTN}; color:{BTN_TEXT}; }}
QMessageBox QLabel {{ min-width:280px; }}
"""


build_style("dark")
