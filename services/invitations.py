"""Invitations service: invite link management."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from core.logging import get_logger
from models import Invitation
from services.database import new_session

log = get_logger("invitations")


class InvitationService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def create(self, chat_title: str, tg_chat_id: str, link: str,
               account_id: int | None = None,
               expires_days: int = 0, usage_limit: int = 0) -> Invitation:
        expires_at = None
        if expires_days > 0:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_days)
        with new_session() as s:
            inv = Invitation(account_id=account_id, chat_title=chat_title, tg_chat_id=tg_chat_id,
                             link=link, expires_at=expires_at, usage_limit=usage_limit)
            s.add(inv)
            s.commit()
            s.refresh(inv)
            s.expunge(inv)
        self.ctx.log_activity("invitation", f"Invite link saved for {chat_title}")
        self.ctx.bus.emit("invitations.changed")
        return inv

    def query(self) -> list[Invitation]:
        with new_session() as s:
            rows = s.execute(select(Invitation).order_by(Invitation.created_at.desc())).scalars().all()
            s.expunge_all()
        # refresh status from expiry
        now = datetime.now(timezone.utc)
        for r in rows:
            if r.status == "Active" and r.expires_at and r.expires_at < now:
                r.status = "Expired"
        return list(rows)

    def delete(self, invitation_id: int) -> bool:
        with new_session() as s:
            inv = s.get(Invitation, invitation_id)
            if inv is None:
                return False
            s.delete(inv)
            s.commit()
        self.ctx.bus.emit("invitations.changed")
        return True

    def set_status(self, invitation_id: int, status: str) -> None:
        with new_session() as s:
            inv = s.get(Invitation, invitation_id)
            if inv:
                inv.status = status
                s.commit()
        self.ctx.bus.emit("invitations.changed")
