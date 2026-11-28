"""Central application context wiring services together."""
from __future__ import annotations

import threading
from typing import TYPE_CHECKING

from core import config
from core.eventbus import EventBus
from core.logging import get_logger
from services import database
from services.activity import ActivityService
from services.notifications import NotificationService
from services.settings import SettingsService
from services.templates import TemplateService
from services.contacts import ContactService
from services.accounts import AccountsService
from services.chats import ChatsService
from services.campaigns import CampaignService
from services.invitations import InvitationService
from services.analytics import AnalyticsService
from services.themes import ThemeService
from services.vault import VaultService
from services.plugins import PluginService
from services.task_queue import TaskQueueService

if TYPE_CHECKING:
    from services.telegram import TelegramService

log = get_logger("context")


class AppContext:
    """Dependency container; a single instance is shared app-wide."""

    def __init__(self) -> None:
        self.bus = EventBus()
        self.settings = SettingsService()
        database.run_migrations()
        self.activity = ActivityService(self)
        self.notifications = NotificationService(self)
        self.templates = TemplateService(self)
        self.contacts = ContactService(self)
        self.accounts = AccountsService(self)
        self.chats = ChatsService(self)
        self.campaigns = CampaignService(self)
        self.invitations = InvitationService(self)
        self.analytics = AnalyticsService(self)
        self.themes = ThemeService(self)
        self.vault = VaultService(self)
        self.plugins = PluginService(self)
        self.task_queue = TaskQueueService(self)
        self.telegram: TelegramService | None = None  # attached in main loop
        self.demo_mode = False

    # -------------------------------------------------- helpers
    def log_activity(self, category: str, message: str, level: str = "info") -> None:
        self.activity.log(category, message, level)

    def notify(self, kind: str, title: str, message: str = "") -> None:
        self.notifications.push(kind, title, message)

    @property
    def version(self) -> str:
        return config.APP_VERSION

    _lock = threading.Lock()
