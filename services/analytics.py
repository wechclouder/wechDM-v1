"""Analytics service: aggregated statistics."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from models import Account, Campaign, Contact, MessageTemplate, Task
from services.database import new_session


class AnalyticsService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def overview(self) -> dict:
        with new_session() as s:
            accounts = s.execute(select(Account)).scalars().unique().all()
            contacts = s.execute(select(Contact)).scalars().all()
            templates = s.execute(select(MessageTemplate)).scalars().all()
            campaigns = s.execute(select(Campaign)).scalars().all()
            tasks = s.execute(select(Task)).scalars().all()
            return {
                "accounts_total": len(accounts),
                "accounts_connected": sum(1 for a in accounts if a.status == "Online"),
                "contacts_total": len(contacts),
                "contacts_optin": sum(1 for c in contacts if c.consent_status == "Opt-in"),
                "templates_total": len(templates),
                "campaigns_active": sum(1 for c in campaigns if c.status == "Running"),
                "campaigns_total": len(campaigns),
                "tasks_completed": sum(1 for t in tasks if t.status == "Completed"),
                "tasks_failed": sum(1 for t in tasks if t.status == "Failed"),
            }

    def task_history(self, days: int = 14, account_id: int | None = None) -> dict[str, dict[str, int]]:
        """Daily task completion counts for charts."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        with new_session() as s:
            q = select(Task).where(Task.created_at >= cutoff)
            rows = s.execute(q).scalars().all()
        out: dict[str, dict[str, int]] = {}
        d0 = datetime.now(timezone.utc).date() - timedelta(days=days)
        for i in range(days + 1):
            day = (d0 + timedelta(days=i)).isoformat()
            out[day] = {"completed": 0, "failed": 0, "total": 0}
        for t in rows:
            if t.created_at is None:
                continue
            day = t.created_at.date().isoformat()
            if day not in out:
                out[day] = {"completed": 0, "failed": 0, "total": 0}
            out[day]["total"] += 1
            if t.status == "Completed":
                out[day]["completed"] += 1
            elif t.status == "Failed":
                out[day]["failed"] += 1
        return dict(sorted(out.items()))

    def campaign_stats(self) -> dict:
        with new_session() as s:
            campaigns = s.execute(select(Campaign)).scalars().all()
        return {
            "total": len(campaigns),
            "running": sum(1 for c in campaigns if c.status == "Running"),
            "completed": sum(1 for c in campaigns if c.status == "Completed"),
            "sent_total": sum(c.sent_count or 0 for c in campaigns),
            "failed_total": sum(c.failed_count or 0 for c in campaigns),
        }
