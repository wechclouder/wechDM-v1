"""Application-wide compact header."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from core import config


class AppHeader(QWidget):
    navigation_requested = Signal(str)
    palette_requested = Signal()

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("AppHeader")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 7, 16, 7)
        layout.setSpacing(8)

        self.crumb = QLabel("Обзор")
        self.crumb.setObjectName("HeaderTitle")
        layout.addWidget(self.crumb)
        layout.addStretch(1)

        palette = QPushButton("Поиск  ·  Ctrl+K")
        palette.setObjectName("HeaderSearch")
        palette.setToolTip("Open Command Palette (Ctrl+K)")
        palette.clicked.connect(self.palette_requested)
        layout.addWidget(palette)

        self.notifications = QPushButton("Уведомления")
        self.notifications.setObjectName("HeaderAction")
        self.notifications.clicked.connect(lambda: self.navigation_requested.emit("notifications"))
        layout.addWidget(self.notifications)

        settings = QPushButton("Настройки")
        settings.setObjectName("HeaderAction")
        settings.clicked.connect(lambda: self.navigation_requested.emit("settings"))
        layout.addWidget(settings)

    def set_section(self, key: str) -> None:
        labels = dict(config.ALL_SECTIONS)
        self.crumb.setText(labels.get(key, key.replace("_", " ").title()))
        unread = self.ctx.notifications.unread_count()
        self.notifications.setText(f"Уведомления  {unread}" if unread else "Уведомления")
