"""Task Queue page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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

STATUS_ORDER = ["All", "Pending", "Running", "Completed", "Paused", "Failed", "Cancelled"]


class TasksPage(Page):
    key = "tasks"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Task Queue", "Async task execution with FloodWait-aware pausing")
        self.filter_btn = QPushButton("Status: All")
        self.filter_btn.clicked.connect(self._cycle_filter)
        self.retry_btn = make_button("Retry", "Ghost", self._retry)
        self.pause_btn = make_button("Pause", "Ghost", lambda: self._ctrl("pause"))
        self.resume_btn = make_button("Resume", "Ghost", lambda: self._ctrl("resume"))
        self.cancel_btn = make_button("Cancel", "Danger", lambda: self._ctrl("cancel"))
        for w in (self.filter_btn, self.retry_btn, self.pause_btn, self.resume_btn, self.cancel_btn):
            self.header.add_action(w)
        self.list = QListWidget()
        self.add_content(self.list)
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color:#9A9DA6;")
        self._root.addWidget(self.info_label)
        self.ctx.bus.subscribe("tasks.changed", lambda *_: self.refresh())
        self.ctx.bus.subscribe("activity.new", lambda *a: None)
        self.refresh()

    def _cycle_filter(self) -> None:
        cur = self.filter_btn.text().replace("Status: ", "")
        self.filter_btn.setText("Status: " + STATUS_ORDER[(STATUS_ORDER.index(cur) + 1) % len(STATUS_ORDER)])
        self.refresh()

    def _current_id(self) -> int | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _ctrl(self, action: str) -> None:
        tid = self._current_id()
        if tid is None:
            return
        getattr(self.ctx.task_queue, action)(tid)
        self.refresh()

    def _retry(self) -> None:
        tid = self._current_id()
        if tid:
            self.ctx.task_queue.retry(tid)

    def refresh(self) -> None:
        status = self.filter_btn.text().replace("Status: ", "")
        self.list.clear()
        for t in self.ctx.task_queue.query(status):
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            title = QLabel(f"#{t.id} {t.title or t.kind}")
            title.setStyleSheet("font-weight:600;")
            meta = QLabel(
                f"{t.kind} · priority {t.priority} · progress {int(t.progress)}/{t.total or '?'}"
                + (f" · error: {t.error[:60]}" if t.error else "")
                + (f" · starts {t.started_at:%H:%M:%S}" if t.started_at and t.status == 'Running' else "")
                + (f" · done {t.finished_at:%H:%M:%S}" if t.finished_at else "")
            )
            meta.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(title)
            left.addWidget(meta)
            lay.addLayout(left, 1)
            lay.addWidget(Badge(t.status))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, t.id)
        counts: dict[str, int] = {}
        for t in self.ctx.task_queue.query("All"):
            counts[t.status] = counts.get(t.status, 0) + 1
        self.info_label.setText(" · ".join(f"{k}: {v}" for k, v in counts.items()) or "Queue is empty")
