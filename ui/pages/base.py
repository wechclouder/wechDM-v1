"""Page scaffolding shared by all module pages."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ui.components import SectionHeader


RU_TITLES = {
    "Dashboard": "Обзор",
    "Accounts": "Аккаунты",
    "Chats": "Чаты",
    "Contacts": "Контакты",
    "Message Studio": "Студия сообщений",
    "Campaign Manager": "Кампании",
    "Audience Manager": "Аудитория",
    "Invitations": "Приглашения",
    "Task Queue": "Очередь задач",
    "Analytics": "Аналитика",
    "Activity Center": "Журнал действий",
    "Notifications": "Уведомления",
    "Ghost Workspace": "Рабочее пространство",
    "Theme Studio": "Оформление",
    "Privacy Shield": "Приватность",
    "Vault": "Хранилище",
    "Plugin System": "Плагины",
    "Settings": "Настройки",
}


class Page(QWidget):
    """Base page: header + scrollable content area."""

    key = "base"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("PageRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(16, 14, 16, 14)
        self._root.setSpacing(8)
        self.header: SectionHeader | None = None

    def make_header(self, title: str, subtitle: str = "") -> SectionHeader:
        self.header = SectionHeader(RU_TITLES.get(title, title), subtitle)
        self._root.addWidget(self.header)
        return self.header

    def add_content(self, widget: QWidget, stretch: int = 1) -> None:
        self._root.addWidget(widget, stretch)

    def refresh(self) -> None:
        """Override to reload data."""


class ScrollPage(Page):
    """Page whose body is a scrollable column of cards."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 6, 0)
        self.body_lay.setSpacing(12)
        self.scroll.setWidget(self.body)
        self.add_content(self.scroll)

    def add_card(self, widget: QWidget) -> None:
        self.body_lay.addWidget(widget)

    def add_stretch(self) -> None:
        self.body_lay.addStretch(1)


def row(*widgets, spacing: int = 8) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for x in widgets:
        lay.addWidget(x)
    return w
