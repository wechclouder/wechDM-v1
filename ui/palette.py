"""Command Palette (Ctrl+K): navigation, search, quick actions."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from core import config


class CommandPalette(QDialog):
    navigated = Signal(str)

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setModal(True)
        self.setFixedWidth(560)
        self.setMinimumHeight(380)

        frame = QFrame(self)
        frame.setStyleSheet(
            "QFrame { background: rgba(18,20,25,0.97); border: 1px solid #2A2D34;"
            " border-radius: 12px; }"
        )
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(12, 12, 12, 12)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type a command or search…  (Ctrl+K)")
        self.search.textChanged.connect(self._rebuild)
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.itemActivated.connect(self._activate)
        self.list.itemClicked.connect(self._activate)
        lay.addWidget(self.list)
        hint = QLabel("Enter — run · Esc — close · ↑↓ — navigate")
        hint.setStyleSheet("color:#9A9DA6; font-size:11px; border:none;")
        lay.addWidget(hint)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        self._actions: list[tuple[str, str, object]] = []
        self._rebuild()
        self.search.setFocus()

    # ------------------------------------------------------------ data
    def _base_actions(self) -> list[tuple[str, str, object]]:
        actions: list[tuple[str, str, object]] = []
        for key, label in config.ALL_SECTIONS:
            actions.append((f"Go to {label}", "Navigation", lambda k=key: self.navigated.emit(k)))
        actions += [
            ("Add account", "Quick action", lambda: self.navigated.emit("accounts:add")),
            ("New template", "Quick action", lambda: self.navigated.emit("studio:new")),
            ("New campaign", "Quick action", lambda: self.navigated.emit("campaigns:new")),
            ("Backup database", "Quick action", lambda: self.navigated.emit("core:backup")),
            ("Toggle Ghost mode", "Quick action", lambda: self.navigated.emit("ghost:toggle")),
            ("Hotkeys: Ctrl+K palette, Ctrl+1..9 sections, Ctrl+L lock", "Help", None),        ]
        # accounts / chats / templates search
        for a in self.ctx.accounts.list()[:15]:
            actions.append((f"Account: {a.phone}", "Accounts", lambda i=a.id: self.navigated.emit(f"accounts:focus:{i}")))
        for c in self.ctx.chats.query(sort="title")[:20]:
            actions.append((f"Chat: {c.title or c.tg_chat_id}", "Chats", lambda i=c.id: self.navigated.emit(f"chats:focus:{i}")))
        for t in self.ctx.templates.query()[:20]:
            actions.append((f"Template: {t.title}", "Templates", lambda i=t.id: self.navigated.emit(f"studio:focus:{i}")))
        return actions

    def _rebuild(self) -> None:
        query = self.search.text().lower()
        self.list.clear()
        self._actions = [a for a in self._base_actions()
                         if not query or query in a[0].lower()]
        for title, group, fn in self._actions[:80]:
            item = QListWidgetItem(f"{title}    —  {group}")
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _activate(self, item) -> None:
        idx = self.list.row(item)
        if 0 <= idx < len(self._actions):
            _title, _group, fn = self._actions[idx]
            self.accept()
            if fn:
                fn()

    # ------------------------------------------------------------ keys
    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.list.currentItem()
            if item:
                self._activate(item)
            else:
                self.accept()
        elif key == Qt.Key.Key_Escape:
            self.reject()
        elif key == Qt.Key.Key_Down and self.list.count():
            self.list.setCurrentRow(min(self.list.currentRow() + 1, self.list.count() - 1))
        elif key == Qt.Key.Key_Up and self.list.count():
            self.list.setCurrentRow(max(0, self.list.currentRow() - 1))
        else:
            super().keyPressEvent(event)
