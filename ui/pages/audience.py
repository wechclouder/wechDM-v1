"""Audience Manager: Opt-in audience for campaigns."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from ui.components import Badge, Card, SearchBox, make_button
from ui.pages.base import Page


class AudiencePage(Page):
    key = "audience"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Парсер аккаунтов", "Поиск и отбор аудитории из ваших Telegram-источников")
        self.search = SearchBox("Search audience…")
        self.search.textChanged.connect(lambda _: self.refresh())
        self.header.add_action(self.search)
        self.header.add_action(make_button("Opt-in selected", "Primary", self._opt_in))
        self.header.add_action(make_button("Opt-out selected", "Ghost", self._opt_out))
        self.list = QListWidget()
        self.add_content(self.list)
        summary = Card()
        sv = QVBoxLayout(summary)
        sv.setContentsMargins(14, 10, 14, 10)
        self.summary_label = QLabel("")
        self.summary_label.setStyleSheet("color:#9A9DA6;")
        sv.addWidget(self.summary_label)
        self.add_content(summary, 0)
        self.ctx.bus.subscribe("contacts.changed", lambda *_: self.refresh())
        self.refresh()

    def _selected_ids(self) -> list[int]:
        out = []
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                out.append(item.data(Qt.ItemDataRole.UserRole))
        return out

    def _opt_in(self) -> None:
        for cid in self._selected_ids():
            self.ctx.contacts.set_consent(cid, "Opt-in")
        self.refresh()

    def _opt_out(self) -> None:
        for cid in self._selected_ids():
            self.ctx.contacts.set_consent(cid, "Opt-out")
        self.refresh()

    def refresh(self) -> None:
        self.list.clear()
        rows = self.ctx.contacts.query(search=self.search.text(), sort="name")
        for c in rows:
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            name = QLabel(c.display_name)
            name.setStyleSheet("font-weight:600;")
            meta = QLabel(f"@{c.username or '—'} · ID {c.tg_id or '—'} · {c.category}")
            meta.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left = QVBoxLayout()
            left.setSpacing(1)
            left.addWidget(name)
            left.addWidget(meta)
            lay.addLayout(left, 1)
            lay.addWidget(Badge(c.consent_status))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, c.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if c.consent_status == "Opt-in" else Qt.CheckState.Unchecked)
        st = self.ctx.contacts.stats()
        self.summary_label.setText(
            f"Audience: {st['Opt-in']} opted-in of {st['total']} · "
            f"{st['Opt-out']} opted out · {st['Blocked']} blocked · {st['Unknown']} unknown"
        )
