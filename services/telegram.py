"""Telegram core: independent Telethon clients per account (max 15).

Runs under qasync, so all awaits happen on the Qt loop without blocking the GUI.
"""
from __future__ import annotations

import asyncio
from typing import Any

from telethon import TelegramClient, functions
from telethon.errors import (
    FloodWaitError,
    PhoneCodeInvalidError,
    PasswordHashInvalidError,
    SessionPasswordNeededError,
    PhoneNumberInvalidError,
)
from telethon.sessions import StringSession

from core import paths
from core.logging import get_logger
from services import task_queue
from services.accounts import AccountsService

log = get_logger("telegram")


def _flood_seconds(exc: BaseException) -> int | None:
    if isinstance(exc, FloodWaitError):
        return int(getattr(exc, "seconds", 0) or 0)
    return None


class AccountClient:
    """One independent Telegram client per account."""

    def __init__(self, account_id: int, phone: str, api_id: int, api_hash: str) -> None:
        self.account_id = account_id
        self.phone = phone
        self.api_id = api_id
        self.api_hash = api_hash
        self.status = "Offline"
        self.client: TelegramClient | None = None
        self._phone_code_hash: str | None = None

    @property
    def session_path(self) -> str:
        return str(paths.sessions_dir() / f"{self.phone.replace('+', '')}.session")

    async def connect(self) -> bool:
        self.status = "Connecting"
        try:
            if self.client is None:
                self.client = TelegramClient(
                    self.session_path, self.api_id or 1, self.api_hash or "x",
                    device_model="wech DM", system_version="Windows",
                    app_version="wech DM 1.0",
                )
            await self.client.connect()
            if await self.client.is_user_authorized():
                self.status = "Online"
                return True
            self.status = "Authorization Required"
            return False
        except Exception as exc:
            log.exception("connect failed for %s", self.phone)
            self.status = "Error"
            seconds = _flood_seconds(exc)
            if seconds:
                raise task_queue.FloodWait(seconds) from exc
            raise

    async def disconnect(self) -> None:
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:
                log.exception("disconnect failed")
        self.status = "Offline"

    async def send_code(self) -> None:
        if self.client is None:
            await self.connect()
        assert self.client is not None
        result = await self.client.send_code_request(self.phone)
        self._phone_code_hash = getattr(result, "phone_code_hash", None)
        self.status = "Authorization Required"

    async def sign_code(self, code: str) -> bool:
        assert self.client is not None
        try:
            await self.client.sign_in(phone=self.phone, code=code, phone_code_hash=self._phone_code_hash)
        except SessionPasswordNeededError:
            self.status = "Authorization Required"
            return False
        except (PhoneCodeInvalidError, PhoneNumberInvalidError):
            raise
        self.status = "Online"
        return True

    async def sign_2fa(self, password: str) -> bool:
        assert self.client is not None
        await self.client.sign_in(password=password)
        self.status = "Online"
        return True

    async def me(self) -> dict:
        assert self.client is not None
        u = await self.client.get_me()
        return {
            "id": str(u.id),
            "username": u.username or "",
            "name": " ".join(filter(None, [u.first_name, u.last_name])) or self.phone,
            "phone": u.phone or self.phone,
        }

    async def fetch_dialogs(self, limit: int = 200) -> list[dict]:
        assert self.client is not None
        out = []
        async for d in self.client.iter_dialogs(limit=limit):
            ent = d.entity
            kind = "channel" if getattr(ent, "broadcast", False) else (
                "group" if getattr(ent, "megagroup", False) or getattr(ent, "is_group", False) else "private"
            )
            msg = d.message
            out.append({
                "tg_chat_id": str(d.id),
                "title": d.name or "",
                "username": getattr(ent, "username", "") or "",
                "chat_type": kind,
                "members_count": getattr(ent, "participants_count", 0) or 0,
                "last_message_text": (msg.message[:160] if msg and msg.message else ""),
                "last_message_at": getattr(msg, "date", None),
            })
        return out

    async def send_message(self, tg_chat_id: str, text: str, file_path: str | None = None) -> bool:
        assert self.client is not None
        try:
            entity = int(tg_chat_id) if tg_chat_id.lstrip("-").isdigit() else tg_chat_id
            if file_path:
                await self.client.send_file(entity, file_path, caption=text or None)
            else:
                await self.client.send_message(entity, text)
            return True
        except FloodWaitError as exc:
            raise task_queue.FloodWait(int(exc.seconds)) from exc

    async def export_invite_link(self, tg_chat_id: str) -> str:
        assert self.client is not None
        entity = int(tg_chat_id) if tg_chat_id.lstrip("-").isdigit() else tg_chat_id
        result = await self.client(functions.channels.ExportChatInviteRequest(
            entity, limit=None, title=None,
        ))
        return str(result.link)

    async def avatar_bytes(self) -> bytes | None:
        assert self.client is not None
        try:
            u = await self.client.get_me()
            data = await self.client.download_profile_photo(u, file=bytes)
            return data if isinstance(data, bytes) else None
        except Exception:
            return None


class TelegramService:
    """Manages the pool of AccountClients."""

    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self.accounts_svc: AccountsService = ctx.accounts
        self.clients: dict[int, AccountClient] = {}

    def client_for(self, account_id: int) -> AccountClient | None:
        return self.clients.get(account_id)

    def _make_client(self, account_row) -> AccountClient:
        api_hash = self.accounts_svc.api_hash(account_row.id)
        api_id = account_row.api_id or int(self.ctx.settings.get("telegram.api_id", 0) or 0)
        return AccountClient(account_row.id, account_row.phone, api_id, api_hash)

    async def connect_account(self, account_id: int) -> AccountClient:
        row = self.accounts_svc.get(account_id)
        if row is None:
            raise ValueError("Account not found")
        client = self.clients.get(account_id) or self._make_client(row)
        self.clients[account_id] = client
        self.accounts_svc.set_status(account_id, "Connecting")
        try:
            await client.connect()
        except task_queue.FloodWait as fw:
            self.accounts_svc.set_status(account_id, "Error")
            self.ctx.notify("warning", "FloodWait", f"{row.phone}: wait {fw.seconds}s")
            raise
        except Exception as exc:
            self.accounts_svc.set_status(account_id, "Error")
            self.ctx.notify("error", "Connection failed", f"{row.phone}: {exc}")
            self.ctx.log_activity("account", f"Connection failed: {row.phone}", "error")
            raise
        self.accounts_svc.update(account_id, status=client.status,
                                 is_authorized=(client.status == "Online"))
        if client.status == "Online":
            self.accounts_svc.update(account_id, last_connected_at=__import__("datetime", fromlist=["datetime"]).datetime.now(__import__("datetime").timezone.utc))
            try:
                me = await client.me()
                self.accounts_svc.update(account_id, name=me["name"], username=me["username"], tg_id=me["id"])
            except Exception:
                pass
            self.ctx.notify("success", "Account connected", row.phone)
            self.ctx.log_activity("auth", f"Account connected: {row.phone}")
        elif client.status == "Authorization Required":
            self.ctx.notify("info", "Authorization required", row.phone)
        return client

    async def disconnect_account(self, account_id: int) -> None:
        client = self.clients.get(account_id)
        if client:
            await client.disconnect()
        self.accounts_svc.set_status(account_id, "Offline")
        self.ctx.log_activity("auth", f"Account disconnected: #{account_id}")

    async def remove_account(self, account_id: int) -> None:
        await self.disconnect_account(account_id)
        self.clients.pop(account_id, None)

    async def reconnect_all(self) -> None:
        for row in self.accounts_svc.list():
            if row.is_authorized:
                try:
                    await self.connect_account(row.id)
                except Exception:
                    log.exception("reconnect failed for #%s", row.id)
                    await asyncio.sleep(1)

    def online_ids(self) -> list[int]:
        return [aid for aid, c in self.clients.items() if c.status == "Online"]

    def primary_online(self) -> AccountClient | None:
        for aid in self.online_ids():
            return self.clients[aid]
        return None
