"""Plugin system: discovery in /plugins, enable/disable, limited API."""
from __future__ import annotations

import importlib.util
import inspect
import sys
from pathlib import Path

from sqlalchemy import select

from core import config, paths
from core.logging import get_logger
from models import Plugin
from services.database import new_session

log = get_logger("plugins")

PLUGIN_API = {"version": config.APP_VERSION}


class PluginAPI:
    """Minimal API surface handed to plugins; no direct DB or client access."""

    def __init__(self, ctx) -> None:
        self._ctx = ctx
        self.version = config.APP_VERSION

    def notify(self, kind: str, title: str, message: str = "") -> None:
        self._ctx.notify(kind, title, message)

    def log_activity(self, category: str, message: str, level: str = "info") -> None:
        self._ctx.log_activity(category, message, level)

    def settings(self):
        return self._ctx.settings

    def on_section_change(self, key: str) -> None:
        self._ctx.bus.emit("plugin.navigate", key)


class PluginService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self._loaded: dict[str, object] = {}

    def scan(self) -> int:
        """Discover plugin files in /plugins and register them."""
        discovered = 0
        for f in sorted(paths.plugins_dir().glob("*.py")):
            if f.name.startswith("_"):
                continue
            name = f.stem
            with new_session() as s:
                exists = s.execute(select(Plugin).where(Plugin.name == name)).scalar_one_or_none()
                if exists is None:
                    meta = self._read_meta(f)
                    s.add(Plugin(
                        name=name,
                        version=str(meta.get("version", "0.1.0")),
                        description=str(meta.get("description", "")),
                        module_path=str(f),
                        compatible=bool(str(meta.get("min_version", "0")) <= config.APP_VERSION),
                    ))
                    discovered += 1
                    s.commit()
        if discovered:
            self.ctx.log_activity("system", f"Plugin scan: {discovered} new plugin(s)")
        return discovered

    @staticmethod
    def _read_meta(path: Path) -> dict:
        try:
            spec = importlib.util.spec_from_file_location(f"wech_plugin_meta_{path.stem}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # type: ignore[union-attr]
        except Exception:
            return {}
        meta = {}
        for attr in ("PLUGIN_NAME", "PLUGIN_VERSION", "PLUGIN_DESCRIPTION", "PLUGIN_MIN_VERSION"):
            if hasattr(mod, attr):
                key = attr.replace("PLUGIN_", "").lower()
                meta["version" if key == "version" else key] = getattr(mod, attr)
        return meta

    def load_enabled(self) -> int:
        self.scan()
        loaded = 0
        with new_session() as s:
            rows = s.execute(select(Plugin).where(Plugin.enabled == True, Plugin.compatible == True)).scalars().all()  # noqa: E712
            for row in rows:
                s.expunge(row)
        for row in rows:
            try:
                self._load_one(row)
                loaded += 1
            except Exception as exc:
                self._record_error(row.id, str(exc))
                log.exception("plugin %s failed to load", row.name)
        if loaded:
            self.ctx.log_activity("system", f"Plugins loaded: {loaded}")
        return loaded

    def _load_one(self, row: Plugin) -> None:
        path = Path(row.module_path)
        spec = importlib.util.spec_from_file_location(f"wech_plugin_{row.name}", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[f"wech_plugin_{row.name}"] = mod
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        hook = getattr(mod, "on_load", None)
        if callable(hook):
            hook(PluginAPI(self.ctx))
        self._loaded[row.name] = mod

    def _record_error(self, plugin_id: int, error: str) -> None:
        with new_session() as s:
            p = s.get(Plugin, plugin_id)
            if p:
                p.last_error = error[:2000]
                s.commit()

    def set_enabled(self, plugin_id: int, enabled: bool) -> None:
        with new_session() as s:
            p = s.get(Plugin, plugin_id)
            if p is None:
                return
            p.enabled = enabled
            name = p.name
            s.commit()
        if not enabled and name in self._loaded:
            mod = self._loaded.pop(name)
            hook = getattr(mod, "on_unload", None)
            if callable(hook):
                try:
                    hook()
                except Exception:
                    log.exception("plugin %s on_unload failed", name)
        self.ctx.log_activity("system", f"Plugin {name} {'enabled' if enabled else 'disabled'}")
        self.ctx.bus.emit("plugins.changed")

    def delete(self, plugin_id: int) -> bool:
        with new_session() as s:
            p = s.get(Plugin, plugin_id)
            if p is None:
                return False
            path = Path(p.module_path)
            name = p.name
            s.delete(p)
            s.commit()
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        self._loaded.pop(name, None)
        self.ctx.bus.emit("plugins.changed")
        return True

    def list(self) -> list[Plugin]:
        with new_session() as s:
            rows = s.execute(select(Plugin).order_by(Plugin.name)).scalars().all()
            s.expunge_all()
            return list(rows)
