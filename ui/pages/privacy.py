"""Privacy Shield page."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core import security
from ui.components import Card, make_button
from ui.pages.base import Page


class PasswordDialog(QDialog):
    def __init__(self, title: str = "Set app password", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        form = QFormLayout()
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw2 = QLineEdit()
        self.pw2.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Password", self.pw1)
        form.addRow("Repeat", self.pw2)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _ok(self) -> None:
        if self.pw1.text() and self.pw1.text() == self.pw2.text():
            self.accept()
        else:
            QMessageBox.warning(self, "wech DM", "Passwords must match and not be empty.")


class UnlockDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("wech DM locked")
        form = QFormLayout()
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Password", self.pw)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class PrivacyPage(Page):
    key = "privacy"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Privacy Shield", "Password lock, masking and local data hygiene")
        card = Card()
        form = QFormLayout(card)
        form.setContentsMargins(16, 16, 16, 16)
        self.lock_btn = make_button("Set / change password", "Primary", self._set_password)
        self.remove_btn = make_button("Remove password", "Ghost", self._remove_password)
        self.auto_lock = QSpinBox()
        self.auto_lock.setRange(0, 240)
        self.auto_lock.setSuffix(" min (0 = off)")
        self.auto_lock.valueChanged.connect(self._save_auto_lock)
        self.mask_cb = QCheckBox("Mask sensitive data (IDs, usernames) in lists")
        self.mask_cb.toggled.connect(self._save_mask)
        pw_status, ok = QLabel("Password: not set"), None
        self.pw_status = pw_status
        form.addRow("App lock", self.lock_btn)
        form.addRow("", self.remove_btn)
        form.addRow("Auto-lock", self.auto_lock)
        form.addRow("Masking", self.mask_cb)
        form.addRow("Status", self.pw_status)
        self.add_content(card, 0)

        cleanup = Card()
        cv = QVBoxLayout(cleanup)
        cv.setContentsMargins(16, 16, 16, 16)
        cv.addWidget(QLabel("Local data"))
        clear_btn = make_button("Delete all local data", "Danger", self._wipe)
        tmp_btn = make_button("Clean temporary files", "Ghost", self._clean_tmp)
        hr = QWidget()
        hl = QHBoxLayout(hr)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(clear_btn)
        hl.addWidget(tmp_btn)
        hl.addStretch(1)
        cv.addWidget(hr)
        note = QLabel(
            "API hashes are encrypted with Windows DPAPI; sessions live in the user data folder.\n"
            "The vault uses the same protection."
        )
        note.setStyleSheet("color:#9A9DA6;")
        cv.addWidget(note)
        self.add_content(cleanup, 0)
        self._root.addStretch(1)
        self._load()

    def _load(self) -> None:
        self.pw_status.setText("Password: set" if self.ctx.settings.get("privacy.password_hash") else "Password: not set")
        self.auto_lock.setValue(int(self.ctx.settings.get("privacy.auto_lock_minutes", 0) or 0))
        self.mask_cb.setChecked(bool(self.ctx.settings.get("privacy.mask_data", False)))

    def _set_password(self) -> None:
        dlg = PasswordDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.ctx.settings.set("privacy.password_hash", security.password_hash(dlg.pw1.text()))
            self.ctx.log_activity("settings", "App password set")
            self._load()

    def _remove_password(self) -> None:
        self.ctx.settings.set("privacy.password_hash", "")
        self._load()

    def _save_auto_lock(self, v: int) -> None:
        self.ctx.settings.set("privacy.auto_lock_minutes", v)

    def _save_mask(self, checked: bool) -> None:
        self.ctx.settings.set("privacy.mask_data", checked)
        self.ctx.bus.emit("privacy.mask_changed", checked)

    def _wipe(self) -> None:
        if QMessageBox.question(
            self, "Delete all data",
            "This removes accounts, chats, contacts, templates and settings. Continue?"
        ) == QMessageBox.StandardButton.Yes:
            from services import database

            database.wipe_all_data()
            self.ctx.notify("success", "Data deleted", "All local data removed")

    def _clean_tmp(self) -> None:
        import shutil

        from core import paths

        removed = 0
        cache = paths.media_cache_dir()
        for f in cache.iterdir():
            try:
                f.unlink()
                removed += 1
            except OSError:
                pass
        self.ctx.notify("success", "Cleanup done", f"Removed {removed} temp files")
