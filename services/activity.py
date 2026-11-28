"""Activity Center service: centralized journal."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from core.logging import get_logger
from models import ActivityLog
from services.database import new_session

log = get_logger("activity")


class ActivityService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def log(self, category: str, message: str, level: str = "info", account_id: int | None = None) -> None:
        with new_session() as s:
            s.add(ActivityLog(category=category, message=message, level=level, account_id=account_id))
            s.commit()
        self.ctx.bus.emit("activity.new", category, message, level)

    def query(
        self,
        search: str = "",
        category: str | None = None,
        level: str | None = None,
        since_days: int | None = None,
        limit: int = 500,
    ) -> list[ActivityLog]:
        with new_session() as s:
            q = select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(limit)
            if category:
                q = q.where(ActivityLog.category == category)
            if level:
                q = q.where(ActivityLog.level == level)
            if since_days:
                cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)
                q = q.where(ActivityLog.created_at >= cutoff)
            rows = s.execute(q).scalars().all()
            s.expunge_all()
            rows = [r for r in rows if search.lower() in r.message.lower()] if search else list(rows)
            return rows

    def export_csv(self, path: str, rows: list[ActivityLog]) -> int:
        import csv

        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["created_at", "category", "level", "message"])
            for r in rows:
                w.writerow([r.created_at.isoformat() if r.created_at else "", r.category, r.level, r.message])
        return len(rows)

    def clear(self) -> None:
        with new_session() as s:
            for r in s.execute(select(ActivityLog)).scalars():
                s.delete(r)
            s.commit()
