"""Reusable UI components for wech DM."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.design_tokens import TOKENS

STATUS_COLORS = {
    "Online": "#4CC38A",
    "Offline": "#7A7E88",
    "Connecting": "#E0B34C",
    "Authorization Required": "#E0B34C",
    "Error": "#E26A62",
    "Completed": "#4CC38A",
    "Running": "#4C8DFF",
    "Pending": "#9A9DA6",
    "Paused": "#E0B34C",
    "Failed": "#E26A62",
    "Cancelled": "#7A7E88",
    "Opt-in": "#4CC38A",
    "Opt-out": "#E26A62",
    "Blocked": "#E26A62",
    "Unknown": "#9A9DA6",
    "Active": "#4CC38A",
    "Revoked": "#E26A62",
    "Expired": "#E0B34C",
    "Draft": "#9A9DA6",
    "Stopped": "#7A7E88",
}


class Card(QFrame):
    """Bordered panel card with a soft elevation shadow."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setProperty("class", "Card")
        # Cards stay deliberately flat. A subtle border gives hierarchy without
        # the heavy shadows common in generic dashboard templates.


def h_spacer() -> QWidget:
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    return w


def v_spacer() -> QWidget:
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
    return w


class MetricCard(Card):
    """Compact stat card: colored value and concise label, no decorative icon."""

    clicked = Signal()

    def __init__(self, label: str, value: str = "0", accent: str | None = None,
                 icon: str = "\u25cf", parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)

        col = QVBoxLayout()
        col.setSpacing(1)
        self.value_label = QLabel(str(value))
        self.value_label.setObjectName("MetricValue")
        accent = accent or "#8B83FF"
        self.value_label.setStyleSheet(f"color: {accent};")
        col.addWidget(self.value_label)
        self.title_label = QLabel(label.upper())
        self.title_label.setObjectName("MetricLabel")
        col.addWidget(self.title_label)
        lay.addLayout(col, 1)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_value(self, value: str | int) -> None:
        self.value_label.setText(str(value))


class Badge(QLabel):
    """Colored status pill."""

    def __init__(self, status: str, parent=None) -> None:
        super().__init__(status, parent)
        self.set_status(status)

    def set_status(self, status: str) -> None:
        color = STATUS_COLORS.get(status, "#9A9DA6")
        self.setText(status)
        self.setObjectName("Badge")
        self.setProperty("class", "Badge")
        self.setStyleSheet(
            f"QLabel.Badge {{ background: {color}18; color: {color};"
            f" border: 1px solid {color}55; border-radius: 8px; padding: 2px 9px;"
            f" font-size: 11px; font-weight: 600; }}"
        )
        self.setStyleSheet(self.styleSheet())


class SectionHeader(QWidget):
    """Page title + subtitle + trailing actions."""

    def __init__(self, title: str, subtitle: str = "", parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 5)
        lay.setSpacing(8)
        left = QVBoxLayout()
        left.setSpacing(1)
        left.setContentsMargins(0, 0, 0, 0)
        self.title = QLabel(title)
        self.title.setObjectName("PageTitle")
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("PageSubtitle")
        self.subtitle.setWordWrap(True)
        left.addWidget(self.title)
        left.addWidget(self.subtitle)
        lay.addLayout(left, 1)
        lay.addStretch(1)
        self.actions_widget = QWidget()
        self.actions = QHBoxLayout(self.actions_widget)
        self.actions.setContentsMargins(0, 0, 0, 0)
        self.actions.setSpacing(4)
        actions_scroll = QScrollArea()
        actions_scroll.setObjectName("HeaderActionsScroll")
        actions_scroll.setWidgetResizable(True)
        actions_scroll.setFrameShape(QFrame.Shape.NoFrame)
        actions_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        actions_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        actions_scroll.setFixedHeight(36)
        actions_scroll.setWidget(self.actions_widget)
        lay.addWidget(actions_scroll, 0)

    def add_action(self, widget: QWidget) -> None:
        self.actions.addWidget(widget)


class SearchBox(QLineEdit):
    """Quiet search input; no emoji glyphs or platform-dependent icons."""

    def __init__(self, placeholder: str = "Search…", parent=None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setClearButtonEnabled(True)


def make_button(text: str, kind: str = "default", on_click=None, parent=None) -> QPushButton:
    btn = QPushButton(text, parent)
    if kind in ("Primary", "Danger", "Ghost"):
        btn.setProperty("class", kind)
        btn.setStyleSheet(
            {"Primary": "QPushButton{font-weight:600;}", "Danger": "", "Ghost": ""}.get(kind, "")
        )
    if on_click:
        btn.clicked.connect(on_click)
    return btn


class AvatarLabel(QLabel):
    """Circle avatar with initials."""

    def __init__(self, name: str, color: str = "#4C8DFF", size: int = 40, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        initials = "".join(w[0] for w in name.split()[:2]).upper() or "?"
        self.setText(initials)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            f"background-color: {color}; color: #0B0C0E; border-radius: {size // 2}px;"
            f" font-weight: 700; font-size: {size // 3}px;"
        )

    def set_avatar_pixmap(self, pixmap) -> None:
        if pixmap and not pixmap.isNull():
            from PySide6.QtGui import QPixmap

            scaled = pixmap.scaled(
                self.width(), self.height(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            from PySide6.QtGui import QPainter, QRegion

            rounded = QPixmap(scaled.size())
            rounded.fill(Qt.GlobalColor.transparent)
            p = QPainter(rounded)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            region = QRegion(0, 0, scaled.width(), scaled.height())
            from PySide6.QtGui import QPainterPath

            path = QPainterPath()
            path.addEllipse(0, 0, scaled.width(), scaled.height())
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.setPixmap(rounded)
            self.setText("")
