"""Campaign Manager page: create, run via Task Queue, preview, stats."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.components import Badge, Card, make_button
from ui.pages.base import Page


class CampaignWizard(QDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("New campaign")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.desc_edit = QLineEdit()
        self.template_box = QComboBox()
        self.account_box = QComboBox()
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0.5, 60.0)
        self.delay_spin.setValue(float(self.ctx.settings.get("campaign.default_delay", 3.0)))
        form.addRow("Name*", self.name_edit)
        form.addRow("Description", self.desc_edit)
        form.addRow("Template", self.template_box)
        form.addRow("Account", self.account_box)
        form.addRow("Delay (s)", self.delay_spin)
        lay.addLayout(form)
        lay.addWidget(QLabel("Recipients — only Opt-in contacts are selectable:"))
        self.contacts_list = QListWidget()
        self.contacts_list.setMinimumHeight(200)
        for c in self.ctx.contacts.query(sort="name"):
            item = QListWidgetItem(f"{c.display_name}  ·  @{c.username or c.tg_id or 'no id'}  ·  {c.consent_status}")
            item.setData(Qt.ItemDataRole.UserRole, c.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if c.consent_status == "Opt-in" else Qt.CheckState.Unchecked)
            if c.consent_status != "Opt-in":
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            self.contacts_list.addItem(item)
        lay.addWidget(self.contacts_list)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._validate)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for t in self.ctx.templates.query():
            self.template_box.addItem(t.title, t.id)
        self.account_box.addItem("— (choose at launch)", None)
        for a in self.ctx.accounts.list():
            self.account_box.addItem(f"{a.name or a.phone}", a.id)

    def _validate(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "wech DM", "Name is required")
            return
        self.selected = [
            self.contacts_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.contacts_list.count())
            if self.contacts_list.item(i).checkState() == Qt.CheckState.Checked
        ]
        if not self.selected:
            QMessageBox.warning(self, "wech DM", "Select at least one Opt-in recipient")
            return
        self.accept()


from PySide6.QtWidgets import QComboBox, QLineEdit  # noqa: E402  (used above)


class CampaignsPage(Page):
    key = "campaigns"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Campaign Manager", "Consent-only messaging — Opt-out contacts are always excluded")
        self.new_btn = make_button("+ New campaign", "Primary", self._new)
        self.header.add_action(self.new_btn)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._show_details)
        self.add_content(self.list, 1)
        self.controls = QWidget()
        cl = QHBoxLayout(self.controls)
        cl.setContentsMargins(0, 0, 0, 0)
        self.run_btn = make_button("Run", "Primary", lambda: self._status("Running"))
        self.pause_btn = make_button("Pause", "Ghost", lambda: self._status("Paused"))
        self.stop_btn = make_button("Stop", "Ghost", lambda: self._status("Stopped"))
        self.del_btn = make_button("Delete", "Danger", self._delete)
        for b in (self.run_btn, self.pause_btn, self.stop_btn, self.del_btn):
            cl.addWidget(b)
        cl.addStretch(1)
        self.add_content(self.controls, 0)
        self.ctx.bus.subscribe("campaigns.changed", lambda *_: self.refresh())
        self.refresh()

    def _current(self):
        item = self.list.currentItem()
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _new(self) -> None:
        if not self.ctx.templates.query():
            QMessageBox.warning(self, "wech DM", "Create a message template first in Message Studio.")
            return
        dlg = CampaignWizard(self.ctx, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        camp = self.ctx.campaigns.create(
            dlg.name_edit.text(), dlg.desc_edit.text(),
            dlg.template_box.currentData(), dlg.account_box.currentData(),
            dlg.selected, dlg.delay_spin.value(),
        )
        self.ctx.notify("success", "Campaign created", camp.name)
        self.refresh()

    def _status(self, status: str) -> None:
        cid = self._current()
        if cid is None:
            return
        camp = self.ctx.campaigns.get(cid)
        if camp is None:
            return
        if status == "Running":
            if camp.status in ("Running",):
                return
            if camp.template_id is None:
                QMessageBox.warning(self, "wech DM", "This campaign has no template.")
                return
            recipients = [r for r in self.ctx.campaigns.recipients(cid) if r.status in ("Pending",)]
            if not recipients:
                QMessageBox.information(self, "wech DM", "No pending recipients (all sent or opted out).")
                return
            confirm = QMessageBox.question(
                self, "Confirm launch",
                f"Send \"{camp.name}\" to {len(recipients)} opted-in recipients with {camp.delay_seconds}s delay?",
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
            self.ctx.task_queue.submit(
                "campaign", f"Campaign: {camp.name}",
                {"campaign_id": cid}, "High", total=len(recipients),
            )
            self.ctx.campaigns.set_status(cid, "Running")
        else:
            self.ctx.campaigns.set_status(cid, status)
            for t in self.ctx.task_queue.query():
                if t.kind == "campaign" and t.status == "Running" and f"#{cid}" in t.title:
                    pass
        self.refresh()

    def _delete(self) -> None:
        cid = self._current()
        if cid and QMessageBox.question(self, "Delete", "Delete this campaign?") == QMessageBox.StandardButton.Yes:
            self.ctx.campaigns.delete(cid)
            self.refresh()

    def _show_details(self, item) -> None:
        cid = item.data(Qt.ItemDataRole.UserRole)
        camp = self.ctx.campaigns.get(cid)
        if camp is None:
            return
        recipients = self.ctx.campaigns.recipients(cid)
        sent = sum(1 for r in recipients if r.status == "Sent")
        failed = sum(1 for r in recipients if r.status == "Failed")
        pending = sum(1 for r in recipients if r.status == "Pending")
        tmpl = self.ctx.templates.get(camp.template_id) if camp.template_id else None
        QMessageBox.information(
            self, camp.name,
            f"Status: {camp.status}\nTemplate: {tmpl.title if tmpl else '—'}\n"
            f"Recipients: {len(recipients)} (sent {sent}, failed {failed}, pending {pending})\n"
            f"Delay: {camp.delay_seconds}s\nStarted: {camp.started_at or '—'}\nFinished: {camp.finished_at or '—'}\n\n"
            + (self.ctx.templates.render(tmpl.body) if tmpl else "No template body"),
        )

    def refresh(self) -> None:
        self.list.clear()
        for c in self.ctx.campaigns.query():
            recipients = self.ctx.campaigns.recipients(c.id)
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(6, 4, 10, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            name = QLabel(c.name)
            name.setStyleSheet("font-weight:600;")
            sub = QLabel(f"{len(recipients)} recipients · sent {c.sent_count} · failed {c.failed_count} · delay {c.delay_seconds}s")
            sub.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(name)
            left.addWidget(sub)
            lay.addLayout(left, 1)
            lay.addWidget(Badge(c.status))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, c.id)
