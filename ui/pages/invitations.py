"""Invitations page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QMenu,
)

from ui.components import Badge, make_button
from ui.pages.base import Page


class InvitationWizard(QDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Create invitation link")
        form = QFormLayout()
        self.chat_edit = QLineEdit()
        self.chat_id_edit = QLineEdit()
        self.link_edit = QLineEdit()
        self.link_edit.setPlaceholderText("https://t.me/... (generated via account or pasted)")
        self.account_box = QComboBox()
        self.account_box.addItem("—", None)
        for a in ctx.accounts.list():
            self.account_box.addItem(a.name or a.phone, a.id)
        self.expires = QSpinBox()
        self.expires.setRange(0, 365)
        self.expires.setSuffix(" days (0 = never)")
        self.usage = QSpinBox()
        self.usage.setRange(0, 10000)
        self.usage.setSuffix(" (0 = unlimited)")
        gen_btn = make_button("Generate via account", "Ghost", self._generate)
        form.addRow("Chat title", self.chat_edit)
        form.addRow("Chat ID", self.chat_id_edit)
        form.addRow("Account", self.account_box)
        form.addRow("", gen_btn)
        form.addRow("Link*", self.link_edit)
        form.addRow("Expires", self.expires)
        form.addRow("Usage limit", self.usage)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _generate(self) -> None:
        aid = self.account_box.currentData()
        if aid is None:
            QMessageBox.warning(self, "wech DM", "Select an account to generate the link.")
            return
        chat_id = self.chat_id_edit.text().strip()
        if not chat_id:
            QMessageBox.warning(self, "wech DM", "Enter a chat ID first.")
            return
        client = self.ctx.telegram.client_for(int(aid)) if self.ctx.telegram else None
        if client is None or client.status != "Online":
            QMessageBox.warning(self, "wech DM", "That account is not online. Connect it in Accounts.")
            return
        import asyncio

        async def job():
            try:
                link = await client.export_invite_link(chat_id)
                self.link_edit.setText(link)
            except Exception as exc:
                self.ctx.notify("error", "Invite link failed", str(exc))

        asyncio.ensure_future(job())

    def _ok(self) -> None:
        if not self.link_edit.text().strip():
            QMessageBox.warning(self, "wech DM", "Link is required.")
            return
        self.accept()


class InvitationsPage(Page):
    key = "invitations"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Invitations", "Manual invite links — no auto-adding people without consent")
        self.header.add_action(make_button("+ New invitation", "Primary", self._new))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._copy)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.add_content(self.list)
        self.refresh()

    def _new(self) -> None:
        dlg = InvitationWizard(self.ctx, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.ctx.invitations.create(
            dlg.chat_edit.text(), dlg.chat_id_edit.text(), dlg.link_edit.text().strip(),
            dlg.account_box.currentData(), dlg.expires.value(), dlg.usage.value(),
        )
        self.refresh()

    def _copy(self, item) -> None:
        QApplication.clipboard().setText(item.data(Qt.ItemDataRole.UserRole + 1) or "")
        self.ctx.notify("success", "Copied", "Invite link copied to clipboard")

    def refresh(self) -> None:
        self.list.clear()
        for inv in self.ctx.invitations.query():
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            title = QLabel(inv.chat_title or inv.link[:60])
            title.setStyleSheet("font-weight:600;")
            meta = QLabel(
                f"created {inv.created_at:%Y-%m-%d %H:%M}" if inv.created_at else "" +
                (f" · expires {inv.expires_at:%Y-%m-%d}" if inv.expires_at else " · never expires") +
                f" · uses {inv.used_count}" + (f"/{inv.usage_limit}" if inv.usage_limit else "")
            )
            meta.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(title)
            left.addWidget(meta)
            lay.addLayout(left, 1)
            lay.addWidget(Badge(inv.status))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, inv.id)
            item.setData(Qt.ItemDataRole.UserRole + 1, inv.link)

    def _menu(self, pos):
        item = self.list.itemAt(pos)
        if item is None:
            return
        iid = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        menu.addAction("Copy link", lambda: self._copy(item))
        revoke = menu.addAction("Revoke")
        revoke.setEnabled(bool(iid))
        revoke.triggered.connect(lambda: (self.ctx.invitations.set_status(iid, "Revoked"), self.refresh()))
        delete = menu.addAction("Delete")
        delete.triggered.connect(lambda: (self.ctx.invitations.delete(iid), self.refresh()))
        menu.exec(self.list.viewport().mapToGlobal(pos))
