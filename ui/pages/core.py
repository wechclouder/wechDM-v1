"""WCH CORE page: module status, diagnostics, background services."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import config
from ui.components import Badge, Card, make_button
from ui.pages.base import Page


class CorePage(Page):
    key = "core"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("WCH CORE", "Application state and diagnostics")
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(make_button("Refresh diagnostics", "Primary", self.refresh))
        rl.addWidget(make_button("Backup database", "Ghost", self._backup))
        rl.addWidget(make_button("Open log folder", "Ghost", self._open_logs))
        rl.addStretch(1)
        self.header.add_action(row)

        self.modules_list = QListWidget()
        self.add_content(self.modules_list, 2)
        self.diag_label = QLabel("")
        self.diag_label.setWordWrap(True)
        self.diag_label.setStyleSheet("color:#9A9DA6;")
        diag_card = Card()
        dv = QVBoxLayout(diag_card)
        dv.setContentsMargins(14, 12, 14, 12)
        dv.addWidget(QLabel("Diagnostics"))
        dv.addWidget(self.diag_label)
        self.add_content(diag_card, 0)
        self.refresh()

    def refresh(self) -> None:
        from services import database

        self.modules_list.clear()
        modules = [
            ("Database", "SQLite + SQLAlchemy", "OK"),
            ("Task Queue", "asyncio workers", "Running" if self.ctx.task_queue._loop else "Waiting for loop"),
            ("Telegram pool", f"{len(self.ctx.telegram.clients) if self.ctx.telegram else 0} client(s)", "Active" if self.ctx.telegram else "Idle"),
            ("Theme engine", "live QSS renderer", "OK"),
            ("Vault", "DPAPI encrypted entries", "OK"),
            ("Plugins", f"{len(self.ctx.plugins.list())} registered", "OK"),
            ("Notifications", "toast + persisted", "OK"),
        ]
        for name, desc, status in modules:
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(8, 4, 10, 4)
            left = QVBoxLayout()
            t = QLabel(name)
            t.setStyleSheet("font-weight:600;")
            d = QLabel(desc)
            d.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(t)
            left.addWidget(d)
            lay.addLayout(left, 1)
            lay.addWidget(Badge(status))
            self.modules_list.addItem(item)

        try:
            counts = database.counts_by_table()
            rows = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
            self.diag_label.setText(
                f"Version {config.APP_VERSION}\nDB tables: {rows or 'empty'}\n"
                f"Log: {self.ctx.settings.get('ui.section', '-')}"
            )
        except Exception as exc:
            self.diag_label.setText(f"Diagnostics error: {exc}")

    def _backup(self) -> None:
        from services.database import backup_database

        try:
            path = backup_database()
            self.ctx.notify("success", "Backup created", str(path))
        except Exception as exc:
            self.ctx.notify("error", "Backup failed", str(exc))

    def _open_logs(self) -> None:
        import os
        import subprocess

        from core import paths

        os.startfile(str(paths.logs_dir())) if hasattr(os, "startfile") else subprocess.Popen(["xdg-open", str(paths.logs_dir())])
