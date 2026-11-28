"""wech DM design system: QSS generation from theme data.

Premium dark minimalism: layered surfaces, soft gradients, thin luminous
borders, one accent hue, generous spacing, refined typography scale.
"""
from __future__ import annotations


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def rgba_from_hex(hex_color: str, opacity: float) -> str:
    hex_color = (hex_color or "#000000").lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    try:
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    except (ValueError, IndexError):
        r, g, b = 16, 16, 16
    a = int(round(clamp(opacity, 0.05, 1.0) * 255))
    return f"rgba({r},{g},{b},{a})"


def lighten(hex_color: str, amount: float = 0.12) -> str:
    hex_color = (hex_color or "#000000").lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    try:
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    except (ValueError, IndexError):
        r, g, b = 16, 16, 16
    r = int(min(255, r + (255 - r) * amount))
    g = int(min(255, g + (255 - g) * amount))
    b = int(min(255, b + (255 - b) * amount))
    return f"#{r:02X}{g:02X}{b:02X}"


def darken(hex_color: str, amount: float = 0.15) -> str:
    hex_color = (hex_color or "#000000").lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    try:
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    except (ValueError, IndexError):
        r, g, b = 16, 16, 16
    r = int(max(0, r * (1 - amount)))
    g = int(max(0, g * (1 - amount)))
    b = int(max(0, b * (1 - amount)))
    return f"#{r:02X}{g:02X}{b:02X}"


def build_qss(t: dict) -> str:
    """Generate the full application stylesheet from a theme dict."""
    accent = t.get("accent", "#4C7DFF")
    accent_soft = lighten(accent, 0.18)
    accent_deep = darken(accent, 0.28)
    mode = t.get("mode", "dark")
    dark = mode != "light"

    bg_window = t.get("bg_window", "#0B0C0F")
    bg_panel = t.get("bg_panel", "#13161B")
    bg_card = t.get("bg_card", "#181C22")
    border = t.get("border", "#252A32")
    text = t.get("text", "#F1F3F5")
    dim = t.get("text_dim", "#9299A5")

    # Keep a readable minimum over custom photos. Transparency is still
    # adjustable, but panels must never become indistinguishable from the
    # wallpaper or make controls appear to vanish.
    p_op = clamp(float(t.get("panel_opacity", 0.92)), 0.76, 1.0)
    s_op = clamp(float(t.get("sidebar_opacity", 0.96)), 0.90, 1.0)
    c_op = clamp(float(t.get("card_opacity", 0.94)), 0.78, 1.0)
    x_op = clamp(float(t.get("popup_opacity", 0.97)), 0.90, 1.0)

    panel = rgba_from_hex(bg_panel, p_op)
    sidebar = rgba_from_hex(bg_panel, s_op)
    card = rgba_from_hex(bg_card, c_op)
    popup = rgba_from_hex(bg_panel, x_op)

    hover_card = lighten(bg_card, 0.06 if dark else -0.05)
    input_bg = darken(bg_window, 0.05 if dark else 0.03)
    input_bg = rgba_from_hex(input_bg, 0.85)
    border_soft = rgba_from_hex(border, 0.85)
    border_strong = lighten(border, 0.10)
    on_accent = "#FFFFFF"
    sel = rgba_from_hex(accent, 0.20)
    sel_strong = rgba_from_hex(accent, 0.32)
    glow = rgba_from_hex(accent, 0.55)

    font = "'Segoe UI','Inter',sans-serif"
    heading = "'Segoe UI Semibold','Segoe UI','Inter',sans-serif"

    return f"""
* {{
    font-family: {font};
    font-size: 12px;
    color: {text};
    selection-background-color: {sel_strong};
    selection-color: {text};
    outline: none;
}}
QMainWindow, QDialog {{ background-color: transparent; }}
#AppShell, #ContentShell, QStackedWidget#PageStack, QWidget#PageRoot {{ background: transparent; }}

QToolTip {{
    background-color: {bg_card}; color: {text};
    border: 1px solid {border_strong}; border-radius: 6px;
    padding: 6px 10px; font-size: 12px;
}}

/* ================= Application header ================= */
#AppHeader {{
    background: {rgba_from_hex(bg_panel, 0.97)};
    border-bottom: 1px solid {border_soft};
}}
#HeaderTitle {{ font-size: 14px; font-weight: 600; color: {text}; }}
#HeaderSearch, #HeaderAction {{
    background: transparent; border: 1px solid {border_soft};
    color: {dim}; border-radius: 7px; padding: 5px 10px;
    min-height: 14px; font-size: 11px;
}}
#HeaderActionsScroll {{ background: transparent; border: none; }}
#HeaderSearch:hover, #HeaderAction:hover {{ color: {text}; border-color: {rgba_from_hex(accent, 0.45)}; }}

/* ================= Sidebar ================= */
#Sidebar {{
    background-color: {rgba_from_hex("#0E1118", 0.98)};
    border-right: 1px solid {border_soft};
}}
#Sidebar QLabel#AppTitle {{
    font-family: {heading};
    font-size: 15px; font-weight: 650; letter-spacing: 0.2px; color: {text};
}}
#Sidebar QLabel#AppSubtitle {{
    font-size: 8px; color: {dim}; letter-spacing: 1.6px; font-weight: 600;
}}
#Sidebar QLabel#SidebarSectionLabel {{
    color: {dim}; font-size: 8px; font-weight: 600;
    letter-spacing: 1.1px; padding: 10px 12px 3px 12px;
}}
QLabel.SidebarSection {{
    color: {dim}; font-size: 10px; font-weight: 700; letter-spacing: 2.2px;
    margin: 14px 18px 4px 18px;
}}
QPushButton.SidebarItem {{
    text-align: left; border: none; border-radius: 3px;
    padding: 7px 10px; margin: 1px 6px; color: {dim};
    background-color: transparent; font-size: 12px; font-weight: 500;
}}
QPushButton.SidebarItem:hover {{
    background-color: {rgba_from_hex(bg_card, 0.78)}; color: {text};
}}
QPushButton.SidebarItem:checked {{
    background-color: {rgba_from_hex(accent, 0.13)};
    color: {text}; font-weight: 600;
    border-left: 2px solid {accent};
    padding-left: 10px;
}}
#Sidebar QLabel#AppVersion {{
    color: {dim}; font-size: 10px; letter-spacing: 1px;
}}
#Sidebar QLabel#SidebarAccount {{
    color: {dim}; font-size: 11px; padding: 8px 10px;
    border-top: 1px solid {border_soft};
}}
#MutedCaption {{ color: {dim}; font-size: 11px; }}

/* ================= Page headers ================= */
QLabel.PageTitle {{
    font-family: {heading};
    font-size: 18px; font-weight: 650; color: {text}; letter-spacing: 0.1px;
}}
QLabel.PageSubtitle {{ font-size: 11px; color: {dim}; }}
QLabel.CardTitle {{ font-size: 13px; font-weight: 650; color: {text}; }}
QLabel.MetricValue {{
    font-family: {heading};
    font-size: 22px; font-weight: 700; color: {text}; letter-spacing: 0.2px;
    background: transparent; border: none; padding: 0;
}}
QLabel.MetricLabel {{ font-size: 11px; color: {dim}; font-weight: 600; letter-spacing: 0.4px; background: transparent; border: none; padding: 0; }}

/* ================= Cards ================= */
QFrame.Card {{
    background-color: {card};
    border: 1px solid {border_soft};
    border-radius: 5px;
}}
QFrame.Card:hover {{ border-color: {border_strong}; }}

/* ================= Inputs ================= */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit {{
    background-color: {input_bg};
    border: 1px solid {border_soft};
    border-radius: 9px;
    padding: 5px 9px;
    min-height: 16px;
    color: {text};
    font-size: 13px;
}}
QComboBox {{
    background-color: {input_bg};
    border: 1px solid {border_soft};
    border-radius: 9px;
    padding: 5px 9px;
    min-height: 16px;
    color: {text};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus {{
    border: 1px solid {glow};
    background-color: {rgba_from_hex(bg_window, 0.95)};
}}
QLineEdit:disabled, QComboBox:disabled {{ color: {dim}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{
    image: none; border-left: 5px solid transparent; border-right: 5px solid transparent;
    border-top: 5px solid {dim}; margin-right: 6px;
}}
QComboBox QAbstractItemView {{
    background-color: {popup}; border: 1px solid {border_strong};
    border-radius: 10px; color: {text}; outline: none;
    padding: 4px;
}}
QComboBox QAbstractItemView::item {{ padding: 7px 12px; border-radius: 6px; margin: 1px 2px; }}
QComboBox QAbstractItemView::item:selected {{ background-color: {sel}; }}

/* ================= Buttons ================= */
QPushButton {{
    background-color: {rgba_from_hex(bg_card, 0.97)};
    border: 1px solid {border_soft};
    border-radius: 9px;
    padding: 5px 10px;
    min-height: 14px;
    color: {text};
    font-weight: 500;
}}
QPushButton:!hover {{ background-color: {rgba_from_hex(bg_card, 0.96)}; }}
QPushButton:hover {{
    background-color: {hover_card};
    border-color: {rgba_from_hex(accent, 0.55)};
}}
QPushButton:pressed {{ background-color: {rgba_from_hex(accent, 0.20)}; }}
QPushButton:disabled {{ color: {dim}; border-color: {border_soft}; background-color: transparent; }}
QPushButton.Primary {{
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {accent_soft}, stop:1 {accent});
    border: 1px solid {accent_deep};
    color: {on_accent}; font-weight: 650;
    padding: 6px 12px;
}}
QPushButton.Primary:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {lighten(accent, 0.28)}, stop:1 {accent_soft});
    border: 1px solid {accent};
}}
QPushButton.Primary:pressed {{ background-color: {accent_deep}; }}
QPushButton.Primary:disabled {{
    background-color: {rgba_from_hex(accent, 0.30)}; color: {rgba_from_hex('#FFFFFF', 0.7)};
    border: none;
}}
QPushButton.Danger {{
    border: 1px solid {rgba_from_hex('#E26A62', 0.55)};
    color: #F09B95;
}}
QPushButton.Danger:hover {{ background-color: {rgba_from_hex('#E26A62', 0.18)}; }}
QPushButton.Ghost {{ background-color: transparent; border: 1px solid {border_soft}; color: {dim}; }}
QPushButton.Ghost:hover {{ color: {text}; border-color: {rgba_from_hex(accent, 0.55)}; }}
QToolButton {{
    background: transparent; border: none; border-radius: 8px;
    padding: 5px; color: {dim};
}}
QToolButton:hover {{ background-color: {rgba_from_hex(bg_card, 0.9)}; color: {text}; }}

/* ================= Lists & tables ================= */
QListView, QTableView, QTreeView, QListWidget, QTableWidget, QTreeWidget {{
    background-color: {rgba_from_hex(bg_panel, 0.93)};
    border: 1px solid {border_soft};
    border-radius: 12px;
    outline: none;
    padding: 4px;
}}
QListWidget QWidget, QTableWidget QWidget {{ background-color: transparent; }}
QListWidget::item, QListView::item {{
    padding: 6px 9px; border-radius: 6px; margin: 1px 2px;
}}
QListWidget::item:hover {{ background-color: {rgba_from_hex(bg_card, 0.9)}; }}
QListWidget::item:selected, QListView::item:selected {{
    background-color: {sel}; color: {text};
    border: 1px solid {rgba_from_hex(accent, 0.40)};
}}
QListWidget::item:last, QListView::item:last {{ margin-bottom: 6px; }}
QHeaderView::section {{
    background-color: transparent; color: {dim};
    border: none; border-bottom: 1px solid {border_soft};
    padding: 8px 12px; font-weight: 650; font-size: 11px; letter-spacing: 0.6px;
}}
QTableWidget::item, QTableView::item {{
    padding: 7px; border-bottom: 1px solid {rgba_from_hex(border, 0.5)};
}}
QTableWidget::item:selected, QTableView::item:selected {{ background-color: {sel}; }}
QTableCornerButton::section {{ background: transparent; border: none; }}

/* ================= Scrollbars ================= */
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{
    background-color: {rgba_from_hex(dim, 0.30)}; border-radius: 4px; min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background-color: {rgba_from_hex(accent, 0.65)}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px 4px; }}
QScrollBar::handle:horizontal {{
    background-color: {rgba_from_hex(dim, 0.30)}; border-radius: 4px; min-width: 32px;
}}
QScrollBar::handle:horizontal:hover {{ background-color: {rgba_from_hex(accent, 0.65)}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

/* ================= Tabs ================= */
QTabWidget::pane {{
    border: 1px solid {border_soft}; border-radius: 12px; top: -1px;
}}
QTabBar::tab {{
    background: transparent; color: {dim};
    padding: 9px 18px; border: none;
    border-bottom: 2px solid transparent;
    font-weight: 600;
    border-top-left-radius: 8px; border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{ color: {text}; border-bottom: 2px solid {accent}; }}
QTabBar::tab:hover {{ color: {text}; }}

/* ================= Progress ================= */
QProgressBar {{
    background-color: {input_bg};
    border: 1px solid {border_soft}; border-radius: 7px;
    text-align: center; color: {text}; height: 15px; font-size: 10px;
}}
QProgressBar::chunk {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {accent_deep}, stop:1 {accent});
    border-radius: 6px;
}}

/* ================= Checkboxes & radio ================= */
QCheckBox, QRadioButton {{ spacing: 9px; color: {text}; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 17px; height: 17px; border: 1px solid {border_strong}; border-radius: 5px;
    background-color: {input_bg};
}}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {glow}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background-color: {accent}; border-color: {accent};
}}

/* ================= Sliders ================= */
QSlider::groove:horizontal {{
    height: 5px; background-color: {rgba_from_hex(dim, 0.25)}; border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 15px; height: 15px; margin: -6px 0; border-radius: 8px;
    background-color: {accent}; border: 2px solid {bg_panel};
}}
QSlider::handle:horizontal:hover {{ background-color: {accent_soft}; }}
QSlider::sub-page:horizontal {{
    background-color: {rgba_from_hex(accent, 0.55)}; border-radius: 2px;
}}

/* ================= Group box ================= */
QGroupBox {{
    border: 1px solid {border_soft}; border-radius: 12px;
    margin-top: 14px; padding: 12px; font-weight: 650; color: {dim};
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 6px; }}

/* ================= Menu / status ================= */
QSplitter::handle {{ background-color: transparent; }}
QMenu {{
    background-color: {popup}; border: 1px solid {border_strong};
    border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 7px 20px; border-radius: 6px; margin: 1px 2px; }}
QMenu::item:selected {{ background-color: {sel}; }}
QMenu::separator {{ height: 1px; background: {border_soft}; margin: 4px 8px; }}
QStatusBar {{ background: transparent; color: {dim}; border-top: 1px solid {border_soft}; }}

/* ================= Badge ================= */
QLabel.Badge {{
    border-radius: 10px; padding: 3px 11px; font-size: 11px; font-weight: 650;
    letter-spacing: 0.4px;
    background-color: {rgba_from_hex(bg_window, 0.65)}; color: {dim};
    border: 1px solid {border_soft};
}}
"""
