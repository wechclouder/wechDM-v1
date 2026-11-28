"""Notification service: persists notifications and emits for toasts."""
from __future__ import annotations

from sqlalchemy import select

from core.logging import get_logger
from models import Notification
from services.database import new_session

log = get_logger("notifications")


class NotificationService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def push(self, kind: str, title: str, message: str = "") -> Notification:
        with new_session() as s:
            n = Notification(kind=kind, title=title, message=message)
            s.add(n)
            s.commit()
            s.refresh(n)
            s.expunge(n)
        self.ctx.bus.emit("notification.new", n)
        return n

    def unread_count(self) -> int:
        with new_session() as s:
            from sqlalchemy import func, select as _sel

            return s.execute(
                _sel(func.count()).select_from(Notification).where(Notification.is_read == False)  # noqa: E712
            ).scalar_one()

    def query(self, only_unread: bool = False, limit: int = 200) -> list[Notification]:
        with new_session() as s:
            q = select(Notification).order_by(Notification.created_at.desc()).limit(limit)
            if only_unread:
                q = q.where(Notification.is_read == False)  # noqa: E712
            rows = s.execute(q).scalars().all()
            s.expunge_all()
            return list(rows)

    def mark_all_read(self) -> None:
        with new_session() as s:
            for n in s.execute(select(Notification).where(Notification.is_read == False)).scalars():  # noqa: E712
                n.is_read = True
            s.commit()

    def clear(self) -> None:
        with new_session() as s:
            for n in s.execute(select(Notification)).scalars():
                s.delete(n)
            s.commit()
