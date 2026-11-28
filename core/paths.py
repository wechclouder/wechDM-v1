"""Central path resolution for wech DM.

User data lives outside the install directory so the packaged .exe keeps
settings/database/sessions across upgrades.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "wech DM"


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def app_root() -> Path:
    """Directory of the running application (exe dir or project dir)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def user_data_dir() -> Path:
    base = os.environ.get("WECH_DM_DATA")
    if base:
        p = Path(base)
    elif is_frozen():
        base_dir = os.environ.get("LOCALAPPDATA") or str(app_root())
        p = Path(base_dir) / "wech_dm"
    else:
        # In development keep data inside the project for easy inspection.
        p = app_root() / "data"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sessions_dir() -> Path:
    p = user_data_dir() / "sessions"
    p.mkdir(parents=True, exist_ok=True)
    return p


def media_cache_dir() -> Path:
    p = user_data_dir() / "media_cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


def backups_dir() -> Path:
    p = user_data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = user_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def themes_dir() -> Path:
    p = user_data_dir() / "themes"
    p.mkdir(parents=True, exist_ok=True)
    return p


def plugins_dir() -> Path:
    p = app_root() / "plugins"
    p.mkdir(parents=True, exist_ok=True)
    return p


def assets_dir() -> Path:
    p = app_root() / "ui" / "assets"
    if is_frozen():
        cand = Path(getattr(sys, "_MEIPASS", app_root())) / "ui" / "assets"
        if cand.exists():
            return cand
    return p


def database_path() -> Path:
    return user_data_dir() / "wech_dm.db"


def vault_backup_path() -> Path:
    return backups_dir() / "vault_backup.json"
