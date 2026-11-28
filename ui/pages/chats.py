"""Chats Manager page: dialogs list with search, filters, favorites, info."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.components import Badge, Card, SearchBox, make_button
from ui.pages.base import Page


class ChatsPage(Page):
    key = "chats"

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.make_header("Chats Manager", "Dialogs cached from your connected accounts")
        self.current_account = None

        self.search = SearchBox("Search chats…")
        self.search.textChanged.connect(lambda _: self.refresh())
        self.type_filter = QPushButton("All")
        self._type_cycle = ["All", "private", "group", "channel"]
        self.type_filter.clicked.connect(self._cycle_type)
        self.sort_btn = QPushButton("Sort: Recent")
        self._sort_cycle = ["recent", "title", "members"]
        self.sort_btn.clicked.connect(self._cycle_sort)
        self.fav_btn = make_button("★ Favorites", "Ghost", self._toggle_fav)
        self.fav_btn.setCheckable(True)
        self.refresh_btn = make_button("Refresh", "Primary", self._refresh_from_telegram)
        self.account_selector = QPushButton("Account: All")
        self._cycle_accounts = ["All"]
        self.account_selector.clicked.connect(self._cycle_account)

        self.header.add_action(self.account_selector)
        self.header.add_action(self.search)
        self.header.add_action(self.type_filter)
        self.header.add_action(self.sort_btn)
        self.header.add_action(self.fav_btn)
        self.header.add_action(self.refresh_btn)
        self.search.setFixedWidth(220)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._show_info)
        self.add_content(self.list)
        self.ctx.bus.subscribe("chats.changed", lambda *_: self.refresh())
        self.refresh()

    def _cycle_type(self) -> None:
        idx = (self._type_cycle.index(self.type_filter.text()) + 1) % len(self._type_cycle)
        label = {"All": "All", "private": "Private", "group": "Groups", "channel": "Channels"}[self._type_cycle[idx]]
        self.type_filter.setText(label)
        self._type = self._type_cycle[idx]
        self.refresh()

    def _cycle_sort(self) -> None:
        idx = (self._sort_cycle.index("recent" if "Recent" in self.sort_btn.text() else self.sort_btn.text().split(": ")[1].lower()) + 1) % len(self._sort_cycle)
        cur = self.sort_btn.text().replace("Sort: ", "").lower()
        idx = (self._sort_cycle.index(cur) + 1) % len(self._sort_cycle)
        self.sort_btn.setText(f"Sort: {self._sort_cycle[idx].capitalize()}")
        self.refresh()

    def _toggle_fav(self) -> None:
        self.refresh()

    def _cycle_account(self) -> None:
        ids = [f"Account {r.id}" for r in self.ctx.accounts.list()]
        self._cycle_accounts = ["All"] + ids
        try:
            idx = (self._cycle_accounts.index(self.account_selector.text()) + 1) % len(self._cycle_accounts)
        except ValueError:
            idx = 0
        self.account_selector.setText(self._cycle_accounts[idx])
        self.refresh()

    def _refresh_from_telegram(self) -> None:
        """Pull dialogs from connected accounts into the local cache."""
        if not self.ctx.telegram or not self.ctx.telegram.clients:
            self.ctx.notify("warning", "No connected accounts", "Connect an account first in Accounts.")
            return
        import asyncio

        async def job():
            for aid, client in list(self.ctx.telegram.clients.items()):
                if client.status != "Online":
                    continue
                try:
                    dialogs = await client.fetch_dialogs()
                    self.ctx.chats.bulk_replace(aid, dialogs)
                    self.ctx.notify("success", "Chats updated", f"{len(dialogs)} dialogs")
                except Exception as exc:
                    self.ctx.notify("error", "Sync failed", str(exc))

        asyncio.ensure_future(job())

    def refresh(self) -> None:
        self._type = getattr(self, "_type", "All")
        sort = getattr(self, "_sort_cycle", ["recent"])
        cur_sort = self.sort_btn.text().replace("Sort: ", "").lower() if hasattr(self, "sort_btn") else "recent"
        search = self.search.text() if hasattr(self, "search") else ""
        account_id = None
        if hasattr(self, "account_selector") and "Account" in self.account_selector.text():
            try:
                account_id = int(self.account_selector.text().split()[-1])
            except ValueError:
                account_id = None
        favs_only = getattr(self, "fav_btn", None) and self.fav_btn.isChecked()
        rows = self.ctx.chats.query(
            account_id=account_id,
            chat_type=getattr(self, "_type", "All"),
            search=search,
            favorites_only=bool(favs_only),
            sort=cur_sort if cur_sort in ("recent", "title", "members") else "recent",
        )
        self.list.clear()
        type_badges = {"group": "Group", "channel": "Channel", "private": "DM"}
        for c in rows:
            item = QListWidgetItem()
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(4, 4, 8, 4)
            left = QVBoxLayout()
            left.setSpacing(1)
            title = QLabel(("★ " if c.is_favorite else "") + (c.title or c.tg_chat_id))
            title.setStyleSheet("font-weight:600;")
            sub = QLabel(c.last_message_text[:80] or f"@{c.username}" if c.username else "")
            sub.setStyleSheet("color:#9A9DA6; font-size:11px;")
            left.addWidget(title)
            left.addWidget(sub)
            lay.addLayout(left, 1)
            lay.addWidget(Badge(type_badges.get(c.chat_type, c.chat_type)))
            lay.addWidget(QLabel(str(c.members_count or "")))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            item.setData(Qt.ItemDataRole.UserRole, c.id)

    def _show_info(self, item: QListWidgetItem) -> None:
        chat = None
        from services.database import new_session
        from models import Chat

        with new_session() as s:
            chat = s.get(Chat, item.data(Qt.ItemDataRole.UserRole))
            if chat:
                s.expunge(chat)
        if chat is None:
            return
        acc = self.ctx.accounts.get(chat.account_id)
        QMessageBox.information(
            self,
            chat.title or "Chat",
            f"ID: {chat.tg_chat_id}\nType: {chat.chat_type}\nUsername: @{chat.username or '—'}\n"
            f"Members: {chat.members_count}\nAccount: {acc.phone if acc else '—'}\n"
            f"Last message: {chat.last_message_text[:200] or '—'}\n"
            f"Favorite: {'Yes' if chat.is_favorite else 'No'}",
        )
