"""Vault page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core import security
from ui.components import Card, SearchBox, make_button
from ui.pages.base import Page

KINDS = ["All", "note", "setting", "template", "backup"]


class VaultEntryDialog(QDialog):
    def __init__(self, parent=None, name: str = "", value: str = "", kind: str = "note", tags: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Vault entry")
        form = QFormLayout()
        self.name_edit = QLineEdit(name)
        self.kind_btn = QPushButton(kind)
        self.tags_edit = QLineEdit(tags)
        self.value_edit = QTextEdit(value)
        self.kind_btn.clicked.connect(
            lambda: self.kind_btn.setText(
                KINDS[(KINDS.index(self.kind_btn.text()) + 1) % len(KINDS)]
                if self.kind_btn.text() in KINDS and self.kind_btn.text() != "All" else "note"
            )
        )
        form.addRow("Name*", self.name_edit)
        form.addRow("Kind", self.kind_btn)
        form.addRow("Tags", self.tags_edit)
        form.addRow("Value (stored encrypted)", self.value_edit)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _ok(self) -> None:
        if self.name_edit.text().strip():
            self.accept()


class VaultPage(Page):
    key = "vault"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Vault", "Encrypted local storage — notes, secrets, backups")
        self.search = SearchBox("Search vault…")
        self.search.textChanged.connect(lambda _: self.refresh())
        add_btn = make_button("+ Add entry", "Primary", self._add)
        exp_btn = make_button("Export", "Ghost", self._export)
        imp_btn = make_button("Import", "Ghost", self._import)
        backup_btn = make_button("Backup DB", "Ghost", self._backup)
        for w in (self.search, add_btn, exp_btn, imp_btn, backup_btn):
            self.header.add_action(w)
        self.search.setFixedWidth(200)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._edit)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.add_content(self.list)
        self.refresh()

    def _menu(self, pos) -> None:
        item = self.list.itemAt(pos)
        if item is None:
            return
        eid = item.data(Qt.ItemDataRole.UserRole)
        from PySide6.QtWidgets import QMenu

        m = QMenu(self)
        m.addAction("Edit", lambda: self._edit(item))
        m.addAction("Copy value", lambda: self._copy(eid))
        m.addAction("Delete", lambda: (self.ctx.vault.delete(eid), self.refresh()))
        m.exec(self.list.viewport().mapToGlobal(pos))

    def _copy(self, eid: int) -> None:
        from PySide6.QtWidgets import QApplication

        value = self.ctx.vault.read(eid)
        if value:
            QApplication.clipboard().setText(value)
            self.ctx.notify("success", "Copied", "Value copied")

    def _add(self) -> None:
        dlg = VaultEntryDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.ctx.vault.add(dlg.name_edit.text(), dlg.value_edit.toPlainText(), dlg.kind_btn.text(), dlg.tags_edit.text())
            self.refresh()

    def _edit(self, item) -> None:
        eid = item.data(Qt.ItemDataRole.UserRole)
        for e in self.ctx.vault.list():
            if e.id == eid:
                dlg = VaultEntryDialog(self, e.name, self.ctx.vault.read(eid) or "", e.kind, e.tags)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    self.ctx.vault.update(eid, name=dlg.name_edit.text(), value=dlg.value_edit.toPlainText(),
                                          kind=dlg.kind_btn.text(), tags=dlg.tags_edit.text())
                self.refresh()
                return

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export vault", "vault.json", "JSON (*.json)")
        if path:
            n = self.ctx.vault.export_json(path, include_values=False)
            QMessageBox.information(self, "Export", f"Exported {n} entries (values omitted for safety).")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import vault", "", "JSON (*.json)")
        if path:
            n = self.ctx.vault.import_json(path)
            QMessageBox.information(self, "Import", f"Imported {n} entries.")
            self.refresh()

    def _backup(self) -> None:
        from services import database

        try:
            p = database.backup_database()
            self.ctx.vault.add(f"DB backup {p.name}", str(p), "backup")
            self.refresh()
        except Exception as exc:
            self.ctx.notify("error", "Backup failed", str(exc))

    def refresh(self) -> None:
        self.list.clear()
        kind_filter = "All"
        for e in self.ctx.vault.list(kind=kind_filter, search=self.search.text()):
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            name = QLabel(e.name)
            name.setStyleSheet("font-weight:600;")
            meta = QLabel(f"{e.kind} · {e.tags or 'no tags'} · value: {security.mask_secret(self.ctx.vault.read(e.id) or '', 2)}")
            meta.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(name)
            left.addWidget(meta)
            lay.addLayout(left, 1)
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, e.id)
