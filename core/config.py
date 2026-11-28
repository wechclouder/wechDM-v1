"""Application constants and default configuration."""
from __future__ import annotations

APP_NAME = "wech DM"
APP_VERSION = "1.0.1"
MAX_ACCOUNTS = 15

DEFAULT_API_ID = 0
DEFAULT_API_HASH = ""

# Telegram safety limits (public API guidance; never bypass FloodWait).
CAMPAIGN_DEFAULT_DELAY = 3.0          # seconds between outgoing messages
CAMPAIGN_MAX_PER_HOUR = 20
FLOOD_WAIT_HARD_LIMIT = 3600          # tasks pause; longer waits fail politely

TASK_PRIORITIES = {"Low": 0, "Normal": 5, "High": 10}

# Primary navigation. The parser uses the existing audience/contact workflow.
PRIMARY_SECTIONS = [
    ("dashboard", "Обзор"),
    ("accounts", "Аккаунты"),
    ("audience", "Парсер аккаунтов"),
    ("chats", "Чаты"),
    ("contacts", "Контакты"),
    ("campaigns", "Кампании"),
    ("settings", "Настройки"),
]

SIDEBAR_GROUPS = [
    ("РАБОЧЕЕ", ["dashboard", "chats", "contacts", "campaigns"]),
    ("АККАУНТЫ", ["accounts", "audience"]),
    ("НАСТРОЙКИ", ["settings"]),
]

# Every module; used for page construction, palette and the Settings module grid
ALL_SECTIONS = [
    ("dashboard", "Обзор"),
    ("accounts", "Аккаунты"),
    ("chats", "Чаты"),
    ("contacts", "Контакты"),
    ("studio", "Студия сообщений"),
    ("campaigns", "Кампании"),
    ("audience", "Аудитория"),
    ("invitations", "Приглашения"),
    ("tasks", "Очередь задач"),
    ("analytics", "Аналитика"),
    ("activity", "Журнал действий"),
    ("notifications", "Уведомления"),
    ("ghost", "Рабочее пространство"),
    ("themes", "Оформление"),
    ("core", "WCH CORE"),
    ("privacy", "Приватность"),
    ("vault", "Хранилище"),
    ("plugins", "Плагины"),
    ("settings", "Настройки"),
]

CONSENT_STATUSES = ["Unknown", "Opt-in", "Opt-out", "Blocked"]
TASK_STATUSES = ["Pending", "Running", "Completed", "Paused", "Failed", "Cancelled"]
ACCOUNT_STATUSES = ["Online", "Offline", "Connecting", "Authorization Required", "Error"]
