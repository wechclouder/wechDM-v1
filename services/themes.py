"""Theme service: theme CRUD, presets, persistence."""
from __future__ import annotations

import json

from sqlalchemy import select

from core import paths
from core.logging import get_logger
from models import Theme
from services.database import new_session

log = get_logger("themes")

DEFAULT_PRESETS: dict[str, dict] = {
    "Pure Black": {
        "mode": "dark", "accent": "#4F8BFF",
        "bg_window": "#000000", "bg_panel": "#0A0B0D", "bg_card": "#121316",
        "border": "#202226", "text": "#F3F4F6", "text_dim": "#83868D",
        "panel_opacity": 0.92, "sidebar_opacity": 0.92, "card_opacity": 0.95,
        "popup_opacity": 0.97, "blur_behind": 0,
        "bg_kind": "color", "bg_path": "",
        "brightness": 100, "darkness": 35, "blur": 0, "bg_opacity": 100,
        "saturation": 100, "contrast": 100, "scale": 100, "pos_x": 50, "pos_y": 50,
        "video": {"playing": True, "loop": True, "muted": True, "speed": 1.0, "start": 0, "quality": "Auto"},
    },
    "Dark Graphite": {
        "mode": "dark", "accent": "#8B83FF",
        "bg_window": "#0B0C0F", "bg_panel": "#13161B", "bg_card": "#181C22",
        "border": "#252A32", "text": "#F1F3F5", "text_dim": "#9299A5",
        "panel_opacity": 0.94, "sidebar_opacity": 0.94, "card_opacity": 0.97,
        "popup_opacity": 0.97, "blur_behind": 0,
        "bg_kind": "color", "bg_path": "",
        "brightness": 100, "darkness": 30, "blur": 0, "bg_opacity": 100,
        "saturation": 100, "contrast": 100, "scale": 100, "pos_x": 50, "pos_y": 50,
        "video": {"playing": True, "loop": True, "muted": True, "speed": 1.0, "start": 0, "quality": "Auto"},
    },
    "Midnight": {
        "mode": "dark", "accent": "#7AA0FF",
        "bg_window": "#0A0E1C", "bg_panel": "#101628", "bg_card": "#151C33",
        "border": "#20283F", "text": "#E8ECF7", "text_dim": "#8A93AD",
        "panel_opacity": 0.92, "sidebar_opacity": 0.92, "card_opacity": 0.95,
        "popup_opacity": 0.96, "blur_behind": 12,
        "bg_kind": "color", "bg_path": "",
        "brightness": 100, "darkness": 25, "blur": 8, "bg_opacity": 100,
        "saturation": 100, "contrast": 100, "scale": 100, "pos_x": 50, "pos_y": 50,
        "video": {"playing": True, "loop": True, "muted": True, "speed": 1.0, "start": 0, "quality": "Auto"},
    },
    "Deep Shadow": {
        "mode": "dark", "accent": "#8A6CFF",
        "bg_window": "#07080A", "bg_panel": "#0E1013", "bg_card": "#14161A",
        "border": "#1F2228", "text": "#E6E8EC", "text_dim": "#858992",
        "panel_opacity": 0.90, "sidebar_opacity": 0.90, "card_opacity": 0.94,
        "popup_opacity": 0.95, "blur_behind": 18,
        "bg_kind": "color", "bg_path": "",
        "brightness": 95, "darkness": 45, "blur": 12, "bg_opacity": 100,
        "saturation": 95, "contrast": 105, "scale": 100, "pos_x": 50, "pos_y": 50,
        "video": {"playing": True, "loop": True, "muted": True, "speed": 1.0, "start": 0, "quality": "Auto"},
    },
    "Soft Blur": {
        "mode": "dark", "accent": "#4CC38A",
        "bg_window": "#0F1317", "bg_panel": "#151A20", "bg_card": "#1B222A",
        "border": "#252E38", "text": "#EAEEF3", "text_dim": "#929AA5",
        "panel_opacity": 0.82, "sidebar_opacity": 0.80, "card_opacity": 0.88,
        "popup_opacity": 0.92, "blur_behind": 24,
        "bg_kind": "color", "bg_path": "",
        "brightness": 110, "darkness": 28, "blur": 22, "bg_opacity": 100,
        "saturation": 105, "contrast": 98, "scale": 105, "pos_x": 50, "pos_y": 50,
        "video": {"playing": True, "loop": True, "muted": True, "speed": 1.0, "start": 0, "quality": "Auto"},
    },
    "Light Glass": {
        "mode": "light", "accent": "#2F6BFF",
        "bg_window": "#F2F3F6", "bg_panel": "#FFFFFF", "bg_card": "#F9FAFB",
        "border": "#E1E4E9", "text": "#191C22", "text_dim": "#676C76",
        "panel_opacity": 0.95, "sidebar_opacity": 0.95, "card_opacity": 0.97,
        "popup_opacity": 0.98, "blur_behind": 10,
        "bg_kind": "color", "bg_path": "",
        "brightness": 100, "darkness": 10, "blur": 6, "bg_opacity": 100,
        "saturation": 100, "contrast": 100, "scale": 100, "pos_x": 50, "pos_y": 50,
        "video": {"playing": True, "loop": True, "muted": True, "speed": 1.0, "start": 0, "quality": "Auto"},
    },
}


class ThemeService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self._seed_presets()

    def _seed_presets(self) -> None:
        with new_session() as s:
            existing = s.execute(select(Theme).where(Theme.is_builtin == True)).scalars().all()  # noqa: E712
            have: dict[str, Theme] = {t.name: t for t in existing}
            for name, data in DEFAULT_PRESETS.items():
                if name not in have:
                    s.add(Theme(name=name, is_builtin=True, data_json=json.dumps(data)))
                else:
                    # built-in presets always carry the latest design values
                    have[name].data_json = json.dumps(data)
            active = s.execute(select(Theme).where(Theme.is_active == True)).scalars().first()  # noqa: E712
            if active is None:
                row = s.execute(select(Theme).where(Theme.name == "Dark Graphite")).scalar_one()
                row.is_active = True
            s.commit()

    def list(self) -> list[Theme]:
        with new_session() as s:
            rows = s.execute(select(Theme).order_by(Theme.is_builtin.desc(), Theme.name)).scalars().all()
            s.expunge_all()
            return list(rows)

    def data(self, theme: Theme) -> dict:
        try:
            return json.loads(theme.data_json)
        except (json.JSONDecodeError, TypeError):
            return {}

    def active(self) -> tuple[Theme, dict]:
        with new_session() as s:
            t = s.execute(select(Theme).where(Theme.is_active == True)).scalars().first()  # noqa: E712
            if t is None:
                t = s.execute(select(Theme).where(Theme.name == "Dark Graphite")).scalar_one()
                t.is_active = True
                s.commit()
            s.expunge(t)
        return t, self.data(t)

    def activate(self, theme_id: int) -> None:
        with new_session() as s:
            for t in s.execute(select(Theme)).scalars():
                t.is_active = (t.id == theme_id)
            s.commit()
        self.ctx.bus.emit("theme.changed")

    def save_custom(self, name: str, data: dict, activate: bool = False) -> Theme:
        with new_session() as s:
            existing = s.execute(select(Theme).where(Theme.name == name, Theme.is_builtin == False)).scalar_one_or_none()  # noqa: E712
            if existing:
                existing.data_json = json.dumps(data, ensure_ascii=False)
                if activate:
                    self._deactivate_all(s)
                    existing.is_active = True
                row = existing
            else:
                row = Theme(name=name, is_builtin=False, data_json=json.dumps(data, ensure_ascii=False),
                            is_active=activate)
                if activate:
                    self._deactivate_all(s)
                s.add(row)
            s.commit()
            s.refresh(row)
            s.expunge(row)
        self.ctx.log_activity("settings", f"Theme saved: {name}")
        self.ctx.bus.emit("theme.changed")
        return row

    @staticmethod
    def _deactivate_all(s) -> None:
        for t in s.execute(select(Theme)).scalars():
            t.is_active = False

    def delete(self, theme_id: int) -> bool:
        with new_session() as s:
            t = s.get(Theme, theme_id)
            if t is None or t.is_builtin:
                return False
            s.delete(t)
            s.commit()
        self.ctx.bus.emit("theme.changed")
        return True

    def apply_preset_over(self, base: dict, preset_name: str) -> dict:
        preset = DEFAULT_PRESETS.get(preset_name)
        if preset is None:
            return base
        out = dict(base)
        out.update(preset)
        return out

    # import / export
    def export_theme(self, theme_id: int, path: str) -> bool:
        with new_session() as s:
            t = s.get(Theme, theme_id)
            if t is None:
                return False
            payload = {"name": t.name, "data": self.data(t)}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return True

    def import_theme(self, path: str) -> Theme:
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        name = payload.get("name", "Imported Theme")
        return self.save_custom(name, payload.get("data", {}))
