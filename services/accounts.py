"""Accounts service: up to 15 accounts, CRUD + secure api_hash storage."""
from __future__ import annotations

import json

from sqlalchemy import select

from core import config
from core import security
from core.logging import get_logger
from models import Account, TelegramSession
from services.database import new_session

log = get_logger("accounts")


class AccountsService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def count(self) -> int:
        with new_session() as s:
            return s.execute(select(Account)).scalars().unique().all().__len__()

    def list(self) -> list[Account]:
        with new_session() as s:
            rows = s.execute(select(Account).order_by(Account.id)).scalars().unique().all()
            s.expunge_all()
            return list(rows)

    def get(self, account_id: int) -> Account | None:
        with new_session() as s:
            a = s.get(Account, account_id)
            if a:
                s.expunge(a)
            return a

    def add(self, phone: str, api_id: int = 0, api_hash: str = "", name: str = "") -> Account:
        phone = phone.strip()
        if not phone:
            raise ValueError("Phone number is required")
        with new_session() as s:
            existing = s.execute(select(Account).where(Account.phone == phone)).scalar_one_or_none()
            if existing is not None:
                raise ValueError(f"Account with phone {phone} already exists")
            total = len(s.execute(select(Account)).scalars().unique().all())
            if total >= config.MAX_ACCOUNTS:
                raise ValueError(f"Maximum of {config.MAX_ACCOUNTS} accounts reached")
            palette = ["#8B83FF", "#6C9CFF", "#36B37E", "#E5AE55", "#E15B64", "#6C9CFF",
                       "#B08AFF", "#FFC15C", "#6CD9C3", "#FF6C9E", "#7AA0FF", "#C8A0FF",
                       "#7AFFC1", "#FFA07A", "#A0C8FF"]
            a = Account(
                phone=phone,
                name=name or phone,
                api_id=api_id,
                api_hash_enc=security.encrypt_str(api_hash) if api_hash else "",
                status="Offline",
                avatar_color=palette[total % len(palette)],
            )
            s.add(a)
            s.flush()
            s.add(TelegramSession(account_id=a.id, session_file=f"{phone.replace('+', '')}.session"))
            s.commit()
            s.refresh(a)
            s.expunge(a)
        self.ctx.log_activity("account", f"Account added: {phone}")
        self.ctx.bus.emit("accounts.changed")
        return a

    def update(self, account_id: int, **fields) -> Account | None:
        with new_session() as s:
            a = s.get(Account, account_id)
            if a is None:
                return None
            if "api_hash" in fields and fields["api_hash"]:
                fields["api_hash_enc"] = security.encrypt_str(fields.pop("api_hash"))
            for k, v in fields.items():
                if hasattr(a, k):
                    setattr(a, k, v)
            s.commit()
            s.refresh(a)
            s.expunge(a)
        self.ctx.bus.emit("accounts.changed")
        return a

    def set_status(self, account_id: int, status: str) -> None:
        if status not in config.ACCOUNT_STATUSES:
            raise ValueError(f"Unknown account status: {status}")
        self.update(account_id, status=status)

    def remove(self, account_id: int) -> bool:
        with new_session() as s:
            a = s.get(Account, account_id)
            if a is None:
                return False
            phone = a.phone
            s.delete(a)
            s.commit()
        # remove session file
        from core import paths
        sess = paths.sessions_dir() / f"{phone.replace('+', '')}.session"
        try:
            sess.unlink(missing_ok=True)
        except OSError:
            pass
        self.ctx.log_activity("account", f"Account removed: {phone}")
        self.ctx.bus.emit("accounts.changed")
        return True

    def api_hash(self, account_id: int) -> str:
        a = self.get(account_id)
        if a and a.api_hash_enc:
            return security.decrypt_str(a.api_hash_enc)
        return self.ctx.settings.get("telegram.api_hash_enc", "") or ""
