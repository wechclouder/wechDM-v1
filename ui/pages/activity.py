"""Activity Center page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.components import Badge, SearchBox, make_button
from ui.pages.base import Page


class ActivityPage(Page):
    key = "activity"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Activity Center", "Centralized journal of everything that happens")
        self.search = SearchBox("Search events…")
        self.search.textChanged.connect(lambda _: self.refresh())
        self.cat_btn = QPushButton("Category: All")
        self.cat_btn.clicked.connect(self._cycle_cat)
        self.level_btn = QPushButton("Level: All")
        self.level_btn.clicked.connect(self._cycle_level)
        export_btn = make_button("Export CSV", "Ghost", self._export)
        clear_btn = make_button("Clear journal", "Danger", self._clear)
        for w in (self.search, self.cat_btn, self.level_btn, export_btn, clear_btn):
            self.header.add_action(w)
        self.search.setFixedWidth(220)
        self.list = QListWidget()
        self.add_content(self.list)
        self.refresh()

    def _cycle_cat(self) -> None:
        opts = ["All", "auth", "account", "template", "contacts", "campaign", "task", "settings", "system", "error"]
        cur = self.cat_btn.text().replace("Category: ", "")
        self.cat_btn.setText("Category: " + opts[(opts.index(cur) + 1) % len(opts)])
        self.refresh()

    def _cycle_level(self) -> None:
        opts = ["All", "info", "warning", "error"]
        cur = self.level_btn.text().replace("Level: ", "")
        self.level_btn.setText("Level: " + opts[(opts.index(cur) + 1) % len(opts)])
        self.refresh()

    def refresh(self) -> None:
        cat = self.cat_btn.text().replace("Category: ", "")
        level = self.level_btn.text().replace("Level: ", "")
        rows = self.ctx.activity.query(
            search=self.search.text(),
            category=None if cat == "All" else cat,
            level=None if level == "All" else level,
        )
        self.list.clear()
        for e in rows:
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 2, 10, 2)
            time_label = QLabel(e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else "")
            time_label.setStyleSheet("color:#9A9DA6; font-size:11px;")
            time_label.setFixedWidth(140)
            msg = QLabel(e.message)
            msg.setWordWrap(False)
            lay.addWidget(time_label)
            lay.addWidget(msg, 1)
            lay.addWidget(Badge(e.level if e.level != "info" else e.category))
            self.list.addItem(item)

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export activity", "activity.csv", "CSV (*.csv)")
        if path:
            n = self.ctx.activity.export_csv(path, self.ctx.activity.query(limit=100000))
            QMessageBox.information(self, "Export", f"Exported {n} events.")

    def _clear(self) -> None:
        if QMessageBox.question(self, "Clear", "Clear the whole journal?") == QMessageBox.StandardButton.Yes:
            self.ctx.activity.clear()
            self.refresh()
