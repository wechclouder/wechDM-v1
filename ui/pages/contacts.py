"""Contacts page: list, search/filter/sort, consent control, CSV I/O."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import config
from ui.components import Badge, Card, SearchBox, make_button
from ui.pages.base import Page


class ContactEditor(QMessageBox):
    pass


class ContactsPage(Page):
    key = "contacts"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Contacts", "Audience with consent control — Opt-out is never messaged")

        self.search = SearchBox("Search contacts…")
        self.search.textChanged.connect(lambda _: self.refresh())
        add_btn = make_button("+ Add contact", "Primary", self._add)
        import_btn = make_button("Import CSV", "Ghost", self._import_csv)
        export_btn = make_button("Export CSV", "Ghost", self._export_csv)
        self.header.add_action(self.search)
        self.header.add_action(add_btn)
        self.header.add_action(import_btn)
        self.header.add_action(export_btn)
        self.search.setFixedWidth(240)

        self.status_filter = QPushButton("Consent: All")
        self.status_filter.clicked.connect(self._cycle_status)
        self.cat_filter = QPushButton("Category: All")
        self.cat_filter.clicked.connect(self._cycle_category)
        self.sort_btn = QPushButton("Sort: Newest")
        self.sort_btn.clicked.connect(self._cycle_sort)
        self.header.add_action(self.status_filter)
        self.header.add_action(self.cat_filter)
        self.header.add_action(self.sort_btn)

        self.list = QListWidget()
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._context_menu)
        self.list.itemDoubleClicked.connect(self._edit)
        self.add_content(self.list)

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("color:#9A9DA6;")
        self._root.addWidget(self.stats_label)
        self.ctx.bus.subscribe("contacts.changed", lambda *_: self.refresh())
        self.refresh()

    def _cycle_status(self) -> None:
        opts = ["All"] + config.CONSENT_STATUSES
        cur = self.status_filter.text().replace("Consent: ", "")
        self.status_filter.setText("Consent: " + opts[(opts.index(cur) + 1) % len(opts)])
        self.refresh()

    def _cycle_category(self) -> None:
        opts = ["All"] + self.ctx.contacts.categories()
        cur = self.cat_filter.text().replace("Category: ", "")
        if cur not in opts:
            cur = "All"
        self.cat_filter.setText("Category: " + opts[(opts.index(cur) + 1) % len(opts)])
        self.refresh()

    def _cycle_sort(self) -> None:
        opts = ["Newest", "Name", "Consent", "Username"]
        cur = self.sort_btn.text().replace("Sort: ", "")
        self.sort_btn.setText("Sort: " + opts[(opts.index(cur) + 1) % len(opts)])
        self.refresh()

    def refresh(self) -> None:
        status = self.status_filter.text().replace("Consent: ", "")
        cat = self.cat_filter.text().replace("Category: ", "")
        sort_map = {"Newest": "created", "Name": "name", "Consent": "consent", "Username": "username"}
        rows = self.ctx.contacts.query(
            search=self.search.text(), status=status, category=cat,
            sort=sort_map.get(self.sort_btn.text().replace("Sort: ", ""), "created"),
        )
        self.list.clear()
        for c in rows:
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            name = QLabel(c.display_name)
            name.setStyleSheet("font-weight:600;")
            meta = QLabel(f"@{c.username or '—'} · ID {c.tg_id or '—'} · {c.category} · {c.tags or 'no tags'}")
            meta.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(name)
            left.addWidget(meta)
            lay.addLayout(left, 1)
            if c.notes:
                notes_label = QLabel("Notes")
                notes_label.setObjectName("MutedCaption")
                lay.addWidget(notes_label)
            lay.addWidget(Badge(c.consent_status))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, c.id)
        st = self.ctx.contacts.stats()
        self.stats_label.setText(
            f"Total: {st['total']} · Opt-in: {st['Opt-in']} · Opt-out: {st['Opt-out']} · "
            f"Blocked: {st['Blocked']} · Unknown: {st['Unknown']}"
        )

    def _context_menu(self, pos) -> None:
        item = self.list.itemAt(pos)
        if item is None:
            return
        cid = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        menu.addAction("Edit", lambda: self._edit(item))
        consent_menu = menu.addMenu("Consent")
        for st in config.CONSENT_STATUSES:
            consent_menu.addAction(st, lambda s=st: (self.ctx.contacts.set_consent(cid, s), self.refresh()))
        menu.addAction("Delete", lambda: (self.ctx.contacts.delete(cid), self.refresh()))
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def _add(self) -> None:
        self._editor(None)

    def _edit(self, item) -> None:
        cid = item.data(Qt.ItemDataRole.UserRole)
        self._editor(cid)

    def _editor(self, contact_id: int | None) -> None:
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLineEdit, QTextEdit

        row = self.ctx.contacts.get(contact_id) if contact_id else None
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit contact" if row else "Add contact")
        form = QFormLayout()
        first = QLineEdit(row.first_name if row else "")
        last = QLineEdit(row.last_name if row else "")
        username = QLineEdit(row.username if row else "")
        tg_id = QLineEdit(row.tg_id if row else "")
        phone = QLineEdit(row.phone if row else "")
        category = QLineEdit(row.category if row else "General")
        tags = QLineEdit(row.tags if row else "")
        notes = QTextEdit(row.notes if row else "")
        consent = QPushButton(row.consent_status if row else "Unknown")
        consent_options = config.CONSENT_STATUSES

        def cycle():
            consent.setText(consent_options[(consent_options.index(consent.text()) + 1) % len(consent_options)])

        consent.clicked.connect(cycle)
        for label, w in (("First name", first), ("Last name", last), ("Username", username),
                         ("Telegram ID", tg_id), ("Phone", phone), ("Category", category),
                         ("Tags", tags), ("Consent", consent), ("Notes", notes)):
            form.addRow(label, w)
        lay = QVBoxLayout(dlg)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        fields = dict(
            first_name=first.text(), last_name=last.text(), username=username.text().lstrip("@"),
            tg_id=tg_id.text(), phone=phone.text(), category=category.text() or "General",
            tags=tags.text(), notes=notes.toPlainText(), consent_status=consent.text(),
        )
        if row:
            self.ctx.contacts.update(row.id, **fields)
        else:
            self.ctx.contacts.add(**fields)
        self.refresh()

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import contacts CSV", "", "CSV (*.csv)")
        if not path:
            return
        added, skipped = self.ctx.contacts.import_csv(path)
        QMessageBox.information(self, "Import complete", f"Added: {added}\nSkipped: {skipped}")
        self.refresh()

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export contacts CSV", "contacts.csv", "CSV (*.csv)")
        if not path:
            return
        n = self.ctx.contacts.export_csv(path)
        QMessageBox.information(self, "Export complete", f"Exported {n} contacts.")
