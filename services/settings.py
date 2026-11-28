"""Typed settings service backed by the user_settings table."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from core import config
from core.logging import get_logger
from models import UserSetting
from services.database import new_session

log = get_logger("settings")

DEFAULTS: dict[str, Any] = {
    "ui.section": "dashboard",
    "ui.sidebar_visible": True,
    "ui.compact_mode": False,
    "theme.active": "Dark Graphite",
    "theme.custom_json": "{}",
    "ghost.enabled": False,
    "ghost.hide_secondary": True,
    "privacy.password_hash": "",
    "privacy.auto_lock_minutes": 0,
    "privacy.mask_data": False,
    "telegram.api_id": 0,
    "telegram.api_hash_enc": "",
    "campaign.default_delay": config.CAMPAIGN_DEFAULT_DELAY,
    "first_run_done": False,
}


class SettingsService:
    def __init__(self) -> None:
        self._cache: dict[str, Any] = {}

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._cache:
            return self._cache[key]
        with new_session() as s:
            row = s.execute(select(UserSetting).where(UserSetting.key == key)).scalar_one_or_none()
        if row is None:
            value = DEFAULTS.get(key, default)
        else:
            try:
                value = json.loads(row.value_json)
            except (json.JSONDecodeError, TypeError):
                value = default
        self._cache[key] = value
        return value

    def set(self, key: str, value: Any) -> None:
        payload = json.dumps(value, ensure_ascii=False, default=str)
        with new_session() as s:
            row = s.execute(select(UserSetting).where(UserSetting.key == key)).scalar_one_or_none()
            if row is None:
                s.add(UserSetting(key=key, value_json=payload))
            else:
                row.value_json = payload
                row.updated_at = __import__("models.base", fromlist=["utcnow"]).utcnow()
            s.commit()
        self._cache[key] = value

    def all_settings(self) -> dict[str, Any]:
        out = dict(DEFAULTS)
        with new_session() as s:
            for row in s.execute(select(UserSetting)).scalars():
                try:
                    out[row.key] = json.loads(row.value_json)
                except (json.JSONDecodeError, TypeError):
                    pass
        self._cache = dict(out)
        return out

    def reset_to_defaults(self) -> None:
        with new_session() as s:
            for row in s.execute(select(UserSetting)).scalars():
                s.delete(row)
            s.commit()
        self._cache.clear()
