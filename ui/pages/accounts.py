"""Accounts page: account cards, auth flow, connection controls."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core import config
from ui.components import AvatarLabel, Badge, Card, make_button
from ui.pages.base import Page


class AuthDialog(QDialog):
    """Phone → code → 2FA authorization flow for one account."""

    def __init__(self, ctx, account_id: int, client, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.account_id = account_id
        self.client = client
        self.setWindowTitle(f"Authorize {client.phone}")
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.phone_label = QLabel(client.phone)
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("12345")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Only if 2FA is enabled")
        self.status_label = QLabel("Step 1: request confirmation code")
        form.addRow("Phone", self.phone_label)
        form.addRow("Code", self.code_edit)
        form.addRow("2FA password", self.password_edit)
        lay.addLayout(form)
        lay.addWidget(self.status_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._next_step)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self._step = "start"

    async def _next_step(self) -> None:
        import qasync  # local import; GUI loop is running
        if self._step == "start":
            self.status_label.setText("Requesting code…")
            try:
                await self.client.send_code()
                self._step = "code"
                self.status_label.setText("Code sent via Telegram. Enter the code.")
            except Exception as exc:
                self.status_label.setText(f"Error: {exc}")
            return
        if self._step == "code":
            try:
                ok = await self.client.sign_code(self.code_edit.text().strip())
                if ok:
                    await self._finish()
                else:
                    self._step = "2fa"
                    self.status_label.setText("2FA enabled: enter your password.")
            except Exception as exc:
                self.status_label.setText(f"Error: {exc}")
            return
        if self._step == "2fa":
            try:
                await self.client.sign_2fa(self.password_edit.text())
                await self._finish()
            except Exception as exc:
                self.status_label.setText(f"Error: {exc}")

    async def _finish(self) -> None:
        self.ctx.accounts.set_status(self.account_id, "Online")
        self.ctx.accounts.update(self.account_id, is_authorized=True)
        self.ctx.log_activity("auth", f"Authorized: {self.client.phone}")
        self.ctx.notify("success", "Authorized", self.client.phone)
        self.accept()


class AccountCard(Card):
    clicked = Signal(int)
    action = Signal(int, str)  # account_id, action name

    def __init__(self, account_row, parent=None) -> None:
        super().__init__(parent)
        self.account_id = account_row.id
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)
        self.avatar = AvatarLabel(account_row.name or account_row.phone, account_row.avatar_color, 44)
        lay.addWidget(self.avatar)

        info = QVBoxLayout()
        info.setSpacing(2)
        self.name_label = QLabel(account_row.name or account_row.phone)
        self.name_label.setStyleSheet("font-weight:600;")
        self.meta_label = QLabel(f"{account_row.phone}  ·  @{account_row.username or '—'}  ·  ID {account_row.tg_id or '—'}")
        self.meta_label.setStyleSheet("color:#9A9DA6; font-size:11px;")
        info.addWidget(self.name_label)
        info.addWidget(self.meta_label)
        lay.addLayout(info, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        self.badge = Badge(account_row.status)
        btns = QHBoxLayout()
        btns.setSpacing(6)
        self.auth_btn = make_button("Connect", "Ghost", lambda: self.action.emit(self.account_id, "connect"))
        self.more_btn = make_button("…", "Ghost", lambda: self.action.emit(self.account_id, "menu"))
        self.more_btn.setFixedWidth(36)
        btns.addWidget(self.auth_btn)
        btns.addWidget(self.more_btn)
        right.addWidget(self.badge)
        right.addLayout(btns)
        lay.addLayout(right)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mousePressEvent = lambda e: self.clicked.emit(self.account_id)

    def update_from(self, account_row) -> None:
        self.name_label.setText(account_row.name or account_row.phone)
        self.meta_label.setText(
            f"{account_row.phone}  ·  @{account_row.username or '—'}  ·  ID {account_row.tg_id or '—'}"
        )
        self.badge.set_status(account_row.status)
        self.auth_btn.setText("Connect" if account_row.status != "Online" else "Disconnect")


class AccountsPage(Page):
    key = "accounts"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header(
            "Accounts",
            f"Independent Telegram sessions (max {config.MAX_ACCOUNTS})",
        )
        add_btn = make_button("+ Add account", "Primary", self._add_account)
        self.header.add_action(add_btn)
        reconnect_btn = make_button("Reconnect all", "Ghost", self._reconnect_all)
        self.header.add_action(reconnect_btn)

        self.grid_holder = QWidget()
        self.grid = QGridLayout(self.grid_holder)
        self.grid.setSpacing(10)
        self.add_content(self.grid_holder)
        self.refresh()

    def _add_account(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Add Telegram account")
        form = QFormLayout()
        phone = QLineEdit()
        phone.setPlaceholderText("+1234567890")
        name = QLineEdit()
        api_id = QLineEdit()
        api_id.setPlaceholderText(str(self.ctx.settings.get("telegram.api_id", 0) or 0))
        api_hash = QLineEdit()
        api_hash.setPlaceholderText("from my.telegram.org (stored encrypted)")
        form.addRow("Phone*", phone)
        form.addRow("Display name", name)
        form.addRow("API ID", api_id)
        form.addRow("API hash", api_hash)
        lay = QVBoxLayout(dlg)
        lay.addLayout(form)
        info = QLabel("API credentials can also be set in Settings and reused for all accounts.")
        info.setWordWrap(True)
        info.setStyleSheet("color:#9A9DA6;")
        lay.addWidget(info)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted or not phone.text().strip():
            return
        try:
            row = self.ctx.accounts.add(
                phone.text().strip(),
                int(api_id.text() or 0) or int(self.ctx.settings.get("telegram.api_id", 0) or 0),
                api_hash.text().strip(),
                name.text().strip(),
            )
            self.ctx.notify("success", "Account added", row.phone)
            self.refresh()
        except ValueError as exc:
            QMessageBox.warning(self, "wech DM", str(exc))

    def _reconnect_all(self) -> None:
        if self.ctx.telegram:
            _run_coro(self.ctx.telegram.reconnect_all())
        self.refresh()

    # actions -----------------------------------------------------------
    def _on_action(self, account_id: int, action: str) -> None:
        if action == "connect":
            row = self.ctx.accounts.get(account_id)
            if row is None:
                return
            if row.status == "Online":
                _run_coro(self._disconnect(account_id))
            else:
                self._connect(account_id)
        elif action == "menu":
            self._open_menu(account_id)
        self.refresh()

    async def _disconnect(self, account_id: int) -> None:
        if self.ctx.telegram:
            await self.ctx.telegram.disconnect_account(account_id)

    def _connect(self, account_id: int) -> None:
        if self.ctx.telegram is None:
            QMessageBox.warning(self, "wech DM", "Telegram loop is not running yet.")
            return
        row = self.ctx.accounts.get(account_id)
        if row is None:
            return
        client = self.ctx.telegram.clients.get(account_id) or self.ctx.telegram._make_client(row)
        self.ctx.telegram.clients[account_id] = client

        async def _job():
            try:
                await self.ctx.telegram.connect_account(account_id)
                if client.status == "Authorization Required":
                    dlg = AuthDialog(self.ctx, account_id, client, self)
                    dlg.exec()
                    try:
                        me = await client.me()
                        self.ctx.accounts.update(account_id, name=me["name"], username=me["username"], tg_id=me["id"])
                    except Exception:
                        pass
            except Exception as exc:
                self.ctx.notify("error", "Connect failed", str(exc))

        _run_coro(_job())

    def _open_menu(self, account_id: int) -> None:
        from PySide6.QtWidgets import QMenu

        row = self.ctx.accounts.get(account_id)
        if row is None:
            return
        menu = QMenu(self)

        def reconnect():
            async def job():
                if self.ctx.telegram:
                    await self.ctx.telegram.connect_account(account_id)
            _run_coro(job())

        menu.addAction("Reconnect", reconnect)
        menu.addAction("Disconnect", lambda: self._action_async(self._disconnect(account_id)))
        menu.addSeparator()
        menu.addAction("Remove session & delete", lambda: self._remove(account_id))
        menu.exec(self.cursor().pos())

    def _action_async(self, coro_or_none) -> None:
        if coro_or_none is None:
            return
        if hasattr(coro_or_none, "__await__"):
            _run_coro(coro_or_none)
        self.refresh()

    def _remove(self, account_id: int) -> None:
        row = self.ctx.accounts.get(account_id)
        if row is None:
            return
        if QMessageBox.question(self, "Remove account", f"Delete account {row.phone} and its session?") != QMessageBox.StandardButton.Yes:
            return

        async def job():
            if self.ctx.telegram:
                await self.ctx.telegram.remove_account(account_id)
        _run_coro(job())
        self.ctx.accounts.remove(account_id)
        self.refresh()

    def refresh(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        rows = self.ctx.accounts.list()
        for i, r in enumerate(rows):
            card = AccountCard(r)
            card.clicked.connect(self._on_card)
            card.action.connect(self._on_action)
            self.grid.addWidget(card, i // 2, i % 2)
        hint = QLabel(f"{len(rows)} / {config.MAX_ACCOUNTS} accounts")
        hint.setStyleSheet("color:#9A9DA6;")
        self.grid.addWidget(hint, (len(rows) + 1) // 2, 0, 1, 2)

    def _on_card(self, account_id: int) -> None:
        row = self.ctx.accounts.get(account_id)
        if row is None:
            return
        QMessageBox.information(
            self,
            row.name or row.phone,
            f"Phone: {row.phone}\nUsername: @{row.username or '—'}\nTelegram ID: {row.tg_id or '—'}\n"
            f"Status: {row.status}\nAuthorized: {row.is_authorized}\nLast connected: {row.last_connected_at or '—'}",
        )


def _run_coro(coro):
    """Schedule a coroutine on the GUI-thread event loop (qasync), never blocking."""
    import asyncio

    try:
        asyncio.get_running_loop()
        return asyncio.ensure_future(coro)
    except RuntimeError:
        return asyncio.ensure_future(coro)
