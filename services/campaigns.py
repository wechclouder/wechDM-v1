"""Campaign service: consent-safe communication campaigns."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from core.logging import get_logger
from models import Campaign, CampaignRecipient
from services.database import new_session

log = get_logger("campaigns")


class CampaignService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def create(self, name: str, description: str = "", template_id: int | None = None,
               account_id: int | None = None, contact_ids: list[int] | None = None,
               delay_seconds: float = 3.0) -> Campaign:
        if not name.strip():
            raise ValueError("Campaign name is required")
        with new_session() as s:
            c = Campaign(name=name.strip(), description=description, template_id=template_id,
                         account_id=account_id, delay_seconds=delay_seconds)
            s.add(c)
            s.flush()
            added = 0
            for cid in contact_ids or []:
                from models import Contact
                contact = s.get(Contact, cid)
                if contact is None:
                    continue
                if contact.consent_status != "Opt-in":
                    # Only explicit opt-in contacts may be added.
                    continue
                s.add(CampaignRecipient(campaign_id=c.id, contact_id=cid))
                added += 1
            s.commit()
            s.refresh(c)
            s.expunge(c)
        self.ctx.log_activity("campaign", f"Campaign created: {c.name} ({added} opted-in recipients)")
        self.ctx.bus.emit("campaigns.changed")
        return c

    def add_recipients(self, campaign_id: int, contact_ids: list[int]) -> int:
        """Add contacts, silently excluding anything that is not Opt-in."""
        added = 0
        with new_session() as s:
            from models import Contact
            for cid in contact_ids:
                contact = s.get(Contact, cid)
                if contact is None or contact.consent_status != "Opt-in":
                    continue
                exists = s.execute(select(CampaignRecipient).where(
                    CampaignRecipient.campaign_id == campaign_id,
                    CampaignRecipient.contact_id == cid)).scalar_one_or_none()
                if exists is None:
                    s.add(CampaignRecipient(campaign_id=campaign_id, contact_id=cid))
                    added += 1
            s.commit()
        self.ctx.bus.emit("campaigns.changed")
        return added

    def get(self, campaign_id: int) -> Campaign | None:
        with new_session() as s:
            c = s.get(Campaign, campaign_id)
            if c:
                s.expunge(c)
            return c

    def recipients(self, campaign_id: int) -> list[CampaignRecipient]:
        with new_session() as s:
            rows = s.execute(select(CampaignRecipient).where(
                CampaignRecipient.campaign_id == campaign_id)).scalars().all()
            s.expunge_all()
            return list(rows)

    def query(self) -> list[Campaign]:
        with new_session() as s:
            rows = s.execute(select(Campaign).order_by(Campaign.created_at.desc())).scalars().all()
            s.expunge_all()
            return list(rows)

    def set_status(self, campaign_id: int, status: str) -> None:
        with new_session() as s:
            c = s.get(Campaign, campaign_id)
            if c is None:
                return
            c.status = status
            if status == "Running" and c.started_at is None:
                c.started_at = datetime.now(timezone.utc)
            if status in ("Completed", "Stopped"):
                c.finished_at = datetime.now(timezone.utc)
            s.commit()
        self.ctx.log_activity("campaign", f"Campaign #{campaign_id} -> {status}")
        self.ctx.bus.emit("campaigns.changed")

    def mark_recipient(self, campaign_id: int, contact_id: int, status: str, detail: str = "") -> None:
        with new_session() as s:
            r = s.execute(select(CampaignRecipient).where(
                CampaignRecipient.campaign_id == campaign_id,
                CampaignRecipient.contact_id == contact_id)).scalar_one_or_none()
            if r:
                r.status = status
                r.detail = detail
                s.commit()
                if status == "Sent":
                    s2 = new_session()
                    camp = s2.get(Campaign, campaign_id)
                    if camp:
                        camp.sent_count = (camp.sent_count or 0) + 1
                        s2.commit()
                    s2.close()
                elif status == "Failed":
                    s2 = new_session()
                    camp = s2.get(Campaign, campaign_id)
                    if camp:
                        camp.failed_count = (camp.failed_count or 0) + 1
                        s2.commit()
                    s2.close()
        self.ctx.bus.emit("campaigns.changed")

    def delete(self, campaign_id: int) -> bool:
        with new_session() as s:
            c = s.get(Campaign, campaign_id)
            if c is None:
                return False
            s.delete(c)
            s.commit()
        self.ctx.bus.emit("campaigns.changed")
        return True

    def active_count(self) -> int:
        return sum(1 for c in self.query() if c.status == "Running")
