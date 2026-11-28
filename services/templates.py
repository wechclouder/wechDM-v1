"""Message Studio service: templates, variants, history, import/export."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import select

from core.logging import get_logger
from models import MessageTemplate, MessageVariant
from services.database import new_session

log = get_logger("templates")

VARIABLES = ["{name}", "{username}", "{chat_name}", "{date}", "{time}"]


class TemplateService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    # -------------------------------------------------- CRUD
    def create(self, title: str, body: str = "", category: str = "General", tags: str = "") -> MessageTemplate:
        with new_session() as s:
            t = MessageTemplate(title=title, body=body, category=category, tags=tags)
            t.history_json = json.dumps([{"ts": datetime.now(timezone.utc).isoformat(), "body": body}], ensure_ascii=False)
            s.add(t)
            s.commit()
            s.refresh(t)
            s.expunge(t)
        self.ctx.log_activity("template", f"Template created: {title}")
        self.ctx.bus.emit("templates.changed")
        return t

    def update(self, template_id: int, **fields) -> MessageTemplate | None:
        with new_session() as s:
            t = s.get(MessageTemplate, template_id)
            if t is None:
                return None
            history = json.loads(t.history_json or "[]")
            if "body" in fields and fields["body"] != t.body:
                history.append({"ts": datetime.now(timezone.utc).isoformat(), "body": fields["body"]})
                t.history_json = json.dumps(history[-50:], ensure_ascii=False)
            for k, v in fields.items():
                if hasattr(t, k):
                    setattr(t, k, v)
            s.commit()
            s.refresh(t)
            s.expunge(t)
        self.ctx.log_activity("template", f"Template updated: {t.title}")
        self.ctx.bus.emit("templates.changed")
        return t

    def delete(self, template_id: int) -> bool:
        with new_session() as s:
            t = s.get(MessageTemplate, template_id)
            if t is None:
                return False
            title = t.title
            s.delete(t)
            s.commit()
        self.ctx.log_activity("template", f"Template deleted: {title}")
        self.ctx.bus.emit("templates.changed")
        return True

    def duplicate(self, template_id: int) -> MessageTemplate | None:
        with new_session() as s:
            t = s.get(MessageTemplate, template_id)
            if t is None:
                return None
            variants = [(v.label, v.body) for v in t.variants]
            copy = MessageTemplate(
                title=f"{t.title} (copy)",
                body=t.body,
                category=t.category,
                tags=t.tags,
                attachment_path=t.attachment_path,
                attachment_kind=t.attachment_kind,
                history_json="[]",
            )
            s.add(copy)
            s.flush()
            for label, body in variants:
                s.add(MessageVariant(template_id=copy.id, label=label, body=body))
            s.commit()
            s.refresh(copy)
            s.expunge(copy)
        self.ctx.bus.emit("templates.changed")
        return copy

    def get(self, template_id: int) -> MessageTemplate | None:
        with new_session() as s:
            t = s.get(MessageTemplate, template_id)
            if t:
                variants = list(t.variants)
                s.expunge(t)
                t.variants = variants  # eager-carry detached variants
            return t

    def query(self, search: str = "", category: str | None = None) -> list[MessageTemplate]:
        with new_session() as s:
            q = select(MessageTemplate).order_by(MessageTemplate.updated_at.desc())
            rows = s.execute(q).scalars().all()
            s.expunge_all()
        if search:
            sl = search.lower()
            rows = [r for r in rows if sl in r.title.lower() or sl in r.body.lower() or sl in r.tags.lower()]
        if category and category != "All":
            rows = [r for r in rows if r.category == category]
        return list(rows)

    def categories(self) -> list[str]:
        with new_session() as s:
            rows = s.execute(select(MessageTemplate.category)).scalars().all()
        return sorted(set(rows))

    # -------------------------------------------------- variants
    def add_variant(self, template_id: int, label: str, body: str) -> MessageVariant:
        with new_session() as s:
            v = MessageVariant(template_id=template_id, label=label, body=body)
            s.add(v)
            s.commit()
            s.refresh(v)
            s.expunge(v)
        return v

    def delete_variant(self, variant_id: int) -> None:
        with new_session() as s:
            v = s.get(MessageVariant, variant_id)
            if v:
                s.delete(v)
                s.commit()

    # -------------------------------------------------- render
    @staticmethod
    def render(body: str, name: str = "", username: str = "", chat_name: str = "") -> str:
        now = datetime.now()
        return (
            body.replace("{name}", name or "Friend")
                .replace("{username}", username or "user")
                .replace("{chat_name}", chat_name or "this chat")
                .replace("{date}", now.strftime("%Y-%m-%d"))
                .replace("{time}", now.strftime("%H:%M"))
        )

    # -------------------------------------------------- import / export
    def export_json(self, path: str) -> int:
        with new_session() as s:
            templates = s.execute(select(MessageTemplate).order_by(MessageTemplate.updated_at.desc())).scalars().all()
            payload = []
            for t in templates:
                payload.append(
                    {
                        "title": t.title,
                        "body": t.body,
                        "category": t.category,
                        "tags": t.tags,
                        "variants": [{"label": v.label, "body": v.body} for v in t.variants],
                    }
                )
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        self.ctx.log_activity("template", f"Exported {len(payload)} templates to {path}")
        return len(payload)

    def import_json(self, path: str) -> int:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        count = 0
        for item in payload:
            t = self.create(item.get("title", "Imported"), item.get("body", ""), item.get("category", "General"), item.get("tags", ""))
            for v in item.get("variants", []):
                self.add_variant(t.id, v.get("label", "Variant"), v.get("body", ""))
            count += 1
        return count
