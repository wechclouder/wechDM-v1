"""Sidebar navigation widget — minimal: 3 primary sections, plain names."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core import config


class Sidebar(QFrame):
    navigated = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(188)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 14, 0, 10)
        outer.setSpacing(3)

        brand = QWidget()
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(8)
        bl.addStretch(1)
        title = QLabel("wech DM")
        title.setObjectName("AppTitle")
        bl.addWidget(title)
        bl.addStretch(1)
        outer.addWidget(brand)
        subtitle = QLabel("TELEGRAM TOOLKIT")
        subtitle.setObjectName("AppSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(subtitle)
        outer.addSpacing(6)

        self._buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        labels = dict(config.PRIMARY_SECTIONS)
        for group_name, keys in config.SIDEBAR_GROUPS:
            group_label = QLabel(group_name)
            group_label.setObjectName("SidebarSectionLabel")
            outer.addWidget(group_label)
            for key in keys:
                label = labels[key]
                btn = QPushButton(label)
                btn.setProperty("class", "SidebarItem")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _=False, k=key: self.navigated.emit(k))
                self._group.addButton(btn)
                outer.addWidget(btn)
                self._buttons[key] = btn
        outer.addStretch(1)

        self.account_label = QLabel("Аккаунт не подключён")
        self.account_label.setObjectName("SidebarAccount")
        self.account_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(self.account_label)

        version = QLabel(f"v{config.APP_VERSION}")
        version.setObjectName("AppVersion")
        version.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(version)

    def set_active(self, key: str) -> None:
        for k, btn in self._buttons.items():
            btn.setChecked(k == key)

    def set_compact(self, compact: bool) -> None:
        self.setFixedWidth(56 if compact else 188)
        self.account_label.setVisible(not compact)
        for btn in self._buttons.values():
            btn.setText(btn.text() if not compact else btn.text()[:2])

    def set_account(self, name: str) -> None:
        self.account_label.setText(name or "Аккаунт не подключён")
