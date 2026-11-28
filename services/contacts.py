"""Contacts service: CRUD, consent management, CSV import/export."""
from __future__ import annotations

import csv
import json

from sqlalchemy import select

from core import config
from core.logging import get_logger
from models import Contact
from services.database import new_session

log = get_logger("contacts")

CSV_COLUMNS = ["first_name", "last_name", "username", "tg_id", "phone", "consent_status", "category", "tags", "notes"]


class ContactService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def add(self, **fields) -> Contact:
        with new_session() as s:
            c = Contact(**{k: v for k, v in fields.items() if hasattr(Contact, k)})
            s.add(c)
            s.commit()
            s.refresh(c)
            s.expunge(c)
        self.ctx.bus.emit("contacts.changed")
        return c

    def update(self, contact_id: int, **fields) -> Contact | None:
        with new_session() as s:
            c = s.get(Contact, contact_id)
            if c is None:
                return None
            for k, v in fields.items():
                if hasattr(c, k):
                    setattr(c, k, v)
            s.commit()
            s.refresh(c)
            s.expunge(c)
        self.ctx.bus.emit("contacts.changed")
        return c

    def delete(self, contact_id: int) -> bool:
        with new_session() as s:
            c = s.get(Contact, contact_id)
            if c is None:
                return False
            s.delete(c)
            s.commit()
        self.ctx.bus.emit("contacts.changed")
        return True

    def get(self, contact_id: int) -> Contact | None:
        with new_session() as s:
            c = s.get(Contact, contact_id)
            if c:
                s.expunge(c)
            return c

    def query(self, search: str = "", status: str | None = None, category: str | None = None,
              sort: str = "created") -> list[Contact]:
        with new_session() as s:
            rows = s.execute(select(Contact)).scalars().all()
            s.expunge_all()
        if search:
            sl = search.lower()
            rows = [r for r in rows if sl in r.display_name.lower() or sl in (r.username or "").lower()
                    or sl in (r.tg_id or "").lower() or sl in (r.tags or "").lower()]
        if status and status != "All":
            rows = [r for r in rows if r.consent_status == status]
        if category and category != "All":
            rows = [r for r in rows if r.category == category]
        if sort == "name":
            rows.sort(key=lambda r: r.display_name.lower())
        elif sort == "consent":
            rows.sort(key=lambda r: r.consent_status)
        elif sort == "username":
            rows.sort(key=lambda r: (r.username or "").lower())
        else:
            rows.sort(key=lambda r: r.created_at or r.id, reverse=True)
        return list(rows)

    def set_consent(self, contact_id: int, status: str) -> None:
        if status not in config.CONSENT_STATUSES:
            raise ValueError(f"Unknown consent status: {status}")
        self.update(contact_id, consent_status=status)
        self.ctx.log_activity("contacts", f"Consent for contact #{contact_id} set to {status}")

    def opt_in_contacts(self) -> list[Contact]:
        """Contacts allowed to receive communications (campaign-safe)."""
        return [c for c in self.query() if c.consent_status == "Opt-in"]

    def categories(self) -> list[str]:
        with new_session() as s:
            rows = s.execute(select(Contact.category)).scalars().all()
        return sorted(set(rows))

    # -------------------------------------------------- CSV
    def export_csv(self, path: str) -> int:
        rows = self.query(sort="created")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            w.writeheader()
            for r in rows:
                w.writerow({k: getattr(r, k) or "" for k in CSV_COLUMNS})
        self.ctx.log_activity("contacts", f"Exported {len(rows)} contacts to {path}")
        return len(rows)

    def import_csv(self, path: str) -> tuple[int, int]:
        added = skipped = 0
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for raw in reader:
                raw = { (k or "").strip().lower(): (v or "").strip() for k, v in raw.items() }
                if not any(raw.get(c) for c in ("first_name", "last_name", "username", "tg_id", "phone")):
                    skipped += 1
                    continue
                consent = raw.get("consent_status", "Unknown")
                if consent not in config.CONSENT_STATUSES:
                    consent = "Unknown"
                self.add(
                    first_name=raw.get("first_name", ""),
                    last_name=raw.get("last_name", ""),
                    username=raw.get("username", "").lstrip("@"),
                    tg_id=raw.get("tg_id", ""),
                    phone=raw.get("phone", ""),
                    consent_status=consent,
                    category=raw.get("category", "General") or "General",
                    tags=raw.get("tags", ""),
                    notes=raw.get("notes", ""),
                )
                added += 1
        self.ctx.log_activity("contacts", f"CSV import: {added} added, {skipped} skipped ({path})")
        self.ctx.bus.emit("contacts.changed")
        return added, skipped

    def stats(self) -> dict[str, int]:
        rows = self.query()
        out = {"total": len(rows)}
        for st in config.CONSENT_STATUSES:
            out[st] = sum(1 for r in rows if r.consent_status == st)
        return out
