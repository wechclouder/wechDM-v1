"""Chats service: cached dialogs per account, favorites, filters."""
from __future__ import annotations

from sqlalchemy import select

from core.logging import get_logger
from models import Chat
from services.database import new_session

log = get_logger("chats")

CHAT_TYPES = ["private", "group", "channel"]


class ChatsService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx

    def upsert(self, account_id: int, tg_chat_id: str, title: str, username: str,
               chat_type: str, members_count: int = 0,
               last_message_text: str = "", last_message_at=None) -> Chat:
        with new_session() as s:
            row = s.execute(
                select(Chat).where(Chat.account_id == account_id, Chat.tg_chat_id == tg_chat_id)
            ).scalar_one_or_none()
            if row is None:
                row = Chat(account_id=account_id, tg_chat_id=tg_chat_id)
                s.add(row)
            row.title = title
            row.username = username
            row.chat_type = chat_type if chat_type in CHAT_TYPES else "private"
            row.members_count = members_count
            if last_message_text:
                row.last_message_text = last_message_text
            if last_message_at:
                row.last_message_at = last_message_at
            s.commit()
            s.refresh(row)
            s.expunge(row)
        return row

    def bulk_replace(self, account_id: int, chats: list[dict]) -> int:
        """Replace cached dialogs for an account (full refresh)."""
        with new_session() as s:
            for row in s.execute(select(Chat).where(Chat.account_id == account_id)).scalars():
                s.delete(row)
            favorites = {}
            for c in chats:
                if c.get("is_favorite"):
                    favorites[c["tg_chat_id"]] = True
            # preserve favorites by re-checking before wipe
            for row in s.execute(select(Chat).where(Chat.account_id == account_id)).scalars():
                if row.is_favorite:
                    favorites[row.tg_chat_id] = True
            for c in chats:
                s.add(Chat(
                    account_id=account_id,
                    tg_chat_id=c["tg_chat_id"],
                    title=c.get("title", ""),
                    username=c.get("username", ""),
                    chat_type=c.get("chat_type", "private"),
                    members_count=c.get("members_count", 0),
                    last_message_text=c.get("last_message_text", ""),
                    last_message_at=c.get("last_message_at"),
                    is_favorite=bool(favorites.get(c["tg_chat_id"])),
                ))
            s.commit()
        self.ctx.bus.emit("chats.changed", account_id)
        return len(chats)

    def query(self, account_id: int | None = None, chat_type: str = "All",
              search: str = "", favorites_only: bool = False,
              sort: str = "recent") -> list[Chat]:
        with new_session() as s:
            q = select(Chat)
            if account_id is not None:
                q = q.where(Chat.account_id == account_id)
            rows = s.execute(q).scalars().all()
            s.expunge_all()
        if chat_type in CHAT_TYPES:
            rows = [r for r in rows if r.chat_type == chat_type]
        if favorites_only:
            rows = [r for r in rows if r.is_favorite]
        if search:
            sl = search.lower()
            rows = [r for r in rows if sl in r.title.lower() or sl in (r.username or "").lower()]
        if sort == "title":
            rows.sort(key=lambda r: r.title.lower())
        elif sort == "members":
            rows.sort(key=lambda r: r.members_count, reverse=True)
        else:
            rows.sort(key=lambda r: (r.last_message_at or r.created_at or r.id), reverse=True)
        return list(rows)

    def set_favorite(self, chat_id: int, favorite: bool) -> None:
        with new_session() as s:
            c = s.get(Chat, chat_id)
            if c:
                c.is_favorite = favorite
                s.commit()
        self.ctx.bus.emit("chats.changed")

    def count(self) -> int:
        with new_session() as s:
            return len(s.execute(select(Chat)).scalars().all())
