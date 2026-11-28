"""Vault service: encrypted local storage entries."""
from __future__ import annotations

import json

from sqlalchemy import select

from core import security
from core.logging import get_logger
from models import VaultEntry
from services.database import new_session

log = get_logger("vault")


class VaultService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def add(self, name: str, value: str, kind: str = "note", tags: str = "") -> VaultEntry:
        with new_session() as s:
            e = VaultEntry(name=name, kind=kind, tags=tags, value_enc=security.encrypt_str(value))
            s.add(e)
            s.commit()
            s.refresh(e)
            s.expunge(e)
        self.ctx.log_activity("system", f"Vault entry added: {name}")
        self.ctx.bus.emit("vault.changed")
        return e

    def read(self, entry_id: int) -> str | None:
        with new_session() as s:
            e = s.get(VaultEntry, entry_id)
            if e is None:
                return None
            return security.decrypt_str(e.value_enc)

    def update(self, entry_id: int, **fields) -> None:
        with new_session() as s:
            e = s.get(VaultEntry, entry_id)
            if e is None:
                return
            if "value" in fields:
                e.value_enc = security.encrypt_str(fields.pop("value"))
            for k, v in fields.items():
                if hasattr(e, k):
                    setattr(e, k, v)
            s.commit()
        self.ctx.bus.emit("vault.changed")

    def delete(self, entry_id: int) -> bool:
        with new_session() as s:
            e = s.get(VaultEntry, entry_id)
            if e is None:
                return False
            s.delete(e)
            s.commit()
        self.ctx.bus.emit("vault.changed")
        return True

    def list(self, kind: str | None = None, search: str = "") -> list[VaultEntry]:
        with new_session() as s:
            q = select(VaultEntry).order_by(VaultEntry.created_at.desc())
            if kind and kind != "All":
                q = q.where(VaultEntry.kind == kind)
            rows = s.execute(q).scalars().all()
            s.expunge_all()
        if search:
            sl = search.lower()
            rows = [r for r in rows if sl in r.name.lower() or sl in (r.tags or "").lower()]
        return list(rows)

    def export_json(self, path: str, include_values: bool = True) -> int:
        rows = self.list()
        payload = []
        for r in rows:
            payload.append({
                "name": r.name,
                "kind": r.kind,
                "tags": r.tags,
                "value": self.read(r.id) if include_values else "",
            })
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        self.ctx.log_activity("system", f"Vault exported: {len(payload)} entries")
        return len(payload)

    def import_json(self, path: str) -> int:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        n = 0
        for item in payload:
            self.add(item.get("name", "Entry"), item.get("value", ""), item.get("kind", "note"), item.get("tags", ""))
            n += 1
        return n
