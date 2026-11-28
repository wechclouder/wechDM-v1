"""Notifications page + toast popup component."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.components import Badge, make_button
from ui.pages.base import Page

TOAST_COLORS = {
    "success": "#4CC38A",
    "error": "#E26A62",
    "warning": "#E0B34C",
    "info": "#4C8DFF",
}


class Toast(QFrame):
    """Compact floating notification."""

    def __init__(self, kind: str, title: str, message: str, parent: QWidget) -> None:
        super().__init__(parent)
        color = TOAST_COLORS.get(kind, "#4C8DFF")
        self.setStyleSheet(
            f"QFrame {{ background: rgba(20,22,26,0.96); border: 1px solid {color};"
            f" border-radius: 10px; }}"
            f"QLabel {{ color: #ECEDEF; border: none; }}"
            f"QLabel#t {{ font-weight:600; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        bar = QLabel("●")
        bar.setStyleSheet(f"color:{color}; border:none;")
        lay.addWidget(bar)
        col = QVBoxLayout()
        t = QLabel(title)
        t.setObjectName("t")
        m = QLabel(message)
        m.setStyleSheet("color:#9A9DA6; font-size:11px; border:none;")
        col.addWidget(t)
        if message:
            col.addWidget(m)
        lay.addLayout(col, 1)
        self.setFixedWidth(320)
        self.adjustSize()

    def popup(self, host: QWidget) -> None:
        host_size = host.size()
        self.move(
            host_size.width() - self.width() - 24,
            host_size.height() - self.height() - 24,
        )
        self.show()
        self.raise_()
        QTimer.singleShot(4200, self.deleteLater)


class ToastHost:
    """Shows toasts on the main window and stores notifications."""

    def __init__(self, window) -> None:
        self.window = window
        self.ctx = window.ctx
        self.ctx.bus.subscribe("notification.new", self._on_new)

    def _on_new(self, notification) -> None:
        toast = Toast(notification.kind, notification.title, notification.message, self.window)
        toast.popup(self.window)


class NotificationsPage(Page):
    key = "notifications"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Notifications", "Connection, task and system alerts")
        self.unread_btn = QPushButton("Showing: All")
        self.unread_btn.clicked.connect(self._cycle)
        mark_btn = make_button("Mark all read", "Ghost", self._mark_read)
        clear_btn = make_button("Clear", "Danger", self._clear)
        self.header.add_action(self.unread_btn)
        self.header.add_action(mark_btn)
        self.header.add_action(clear_btn)
        self.list = QListWidget()
        self.add_content(self.list)
        self.ctx.bus.subscribe("notification.new", lambda *_: self.refresh())
        self.refresh()

    def _cycle(self) -> None:
        self.unread_btn.setText("Showing: Unread" if "All" in self.unread_btn.text() else "Showing: All")
        self.refresh()

    def _mark_read(self) -> None:
        self.ctx.notifications.mark_all_read()
        self.refresh()

    def _clear(self) -> None:
        self.ctx.notifications.clear()
        self.refresh()

    def refresh(self) -> None:
        only_unread = "Unread" in self.unread_btn.text()
        self.list.clear()
        for n in self.ctx.notifications.query(only_unread=only_unread):
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            col = QVBoxLayout()
            col.setSpacing(1)
            t = QLabel(n.title)
            t.setStyleSheet("font-weight:600;")
            m = QLabel(n.message)
            m.setStyleSheet("color:#9A9DA6; font-size:11px;")
            col.addWidget(t)
            if n.message:
                col.addWidget(m)
            time = QLabel(n.created_at.strftime("%m-%d %H:%M") if n.created_at else "")
            time.setStyleSheet("color:#9A9DA6; font-size:11px;")
            lay.addLayout(col, 1)
            lay.addWidget(time)
            lay.addWidget(Badge(n.kind))
            self.list.addItem(item)
