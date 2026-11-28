"""Theme Studio, vault, security, activity and plugin tests."""
from __future__ import annotations

import json


def test_theme_presets_seeded(ctx):
    names = [t.name for t in ctx.themes.list()]
    for preset in ("Pure Black", "Dark Graphite", "Midnight", "Deep Shadow", "Soft Blur"):
        assert preset in names


def test_theme_activate_and_save(ctx):
    t = ctx.themes.save_custom("My Theme", {"accent": "#FF0000", "mode": "dark"}, activate=True)
    active, data = ctx.themes.active()
    assert active.id == t.id
    assert data["accent"] == "#FF0000"


def test_theme_custom_image_fields(ctx):
    t = ctx.themes.save_custom("Img", {
        "bg_kind": "image", "bg_path": "x.png",
        "brightness": 130, "darkness": 40, "blur": 12, "bg_opacity": 80,
        "saturation": 90, "contrast": 110, "scale": 120, "pos_x": 30, "pos_y": 70,
        "panel_opacity": 0.5, "sidebar_opacity": 0.6, "card_opacity": 0.7, "popup_opacity": 0.9,
    }, activate=True)
    _, data = ctx.themes.active()
    assert data["bg_kind"] == "image"
    assert data["blur"] == 12
    assert data["panel_opacity"] == 0.5


def test_theme_import_export(ctx, tmp_path):
    t = ctx.themes.save_custom("Exportable", {"accent": "#123456"})
    p = tmp_path / "theme.json"
    assert ctx.themes.export_theme(t.id, str(p))
    imported = ctx.themes.import_theme(str(p))
    assert ctx.themes.data(imported)["accent"] == "#123456"


def test_theme_builtin_protected(ctx):
    builtin = next(t for t in ctx.themes.list() if t.is_builtin)
    assert ctx.themes.delete(builtin.id) is False


def test_qss_generation(ctx):
    from ui.styles import build_qss

    _, data = ctx.themes.active()
    qss = build_qss(data)
    assert "QPushButton" in qss and data["accent"] in qss
    assert "rgba(" in qss  # panel transparency


def test_vault_roundtrip(ctx):
    e = ctx.vault.add("note1", "secret content")
    assert ctx.vault.read(e.id) == "secret content"
    assert "secret" not in e.value_enc
    ctx.vault.update(e.id, value="updated")
    assert ctx.vault.read(e.id) == "updated"


def test_vault_io(ctx, tmp_path):
    ctx.vault.add("a", "1")
    ctx.vault.add("b", "2")
    p = tmp_path / "vault.json"
    ctx.vault.export_json(str(p), include_values=False)
    n = ctx.vault.import_json(str(p))
    assert n == 2


def test_security_masking():
    from core import security

    assert security.mask_secret("abcdefgh") == "abc•••••"
    assert security.mask_secret("") == ""


def test_password_hash():
    from core import security

    h = security.password_hash("pass123")
    assert security.verify_password("pass123", h)
    assert not security.verify_password("wrong", h)


def test_activity_journal(ctx):
    ctx.activity.log("system", "test event")
    ctx.activity.log("auth", "login attempt", "error")
    rows = ctx.activity.query(search="test event")
    assert any("test event" in r.message for r in rows)
    rows_err = ctx.activity.query(level="error")
    assert any(r.level == "error" for r in rows_err)


def test_activity_export(ctx, tmp_path):
    ctx.activity.log("system", "export me")
    p = tmp_path / "a.csv"
    n = ctx.activity.export_csv(str(p), ctx.activity.query())
    assert n >= 1


def test_plugin_discovery(ctx, tmp_path):
    from core import paths

    sample = paths.plugins_dir() / "testplug.py"
    sample.write_text(
        'PLUGIN_NAME = "testplug"\nPLUGIN_VERSION = "1.0"\n'
        'PLUGIN_DESCRIPTION = "test"\nPLUGIN_MIN_VERSION = "0.0.1"\n', encoding="utf-8"
    )
    n = ctx.plugins.scan()
    assert n >= 1
    names = [p.name for p in ctx.plugins.list()]
    assert "testplug" in names
    sample.unlink(missing_ok=True)


def test_notifications(ctx):
    n = ctx.notifications.push("success", "Hello", "world")
    assert n.kind == "success"
    assert ctx.notifications.unread_count() >= 1
    ctx.notifications.mark_all_read()
    assert ctx.notifications.unread_count() == 0


def test_chats_cache(ctx):
    rows = [
        {"tg_chat_id": "-100", "title": "Group A", "chat_type": "group", "members_count": 5},
        {"tg_chat_id": "1", "title": "DM", "chat_type": "private"},
    ]
    ctx.accounts.add("+15550007", 1, "h", "A")
    aid = ctx.accounts.list()[0].id
    n = ctx.chats.bulk_replace(aid, rows)
    assert n == 2
    groups = ctx.chats.query(account_id=aid, chat_type="group")
    assert len(groups) == 1 and groups[0].title == "Group A"
    ctx.chats.set_favorite(groups[0].id, True)
    assert all(c.is_favorite for c in ctx.chats.query(favorites_only=True))


def test_analytics_overview(ctx):
    ctx.contacts.add(first_name="X", username="x", consent_status="Opt-in")
    ctx.templates.create("T", "b")
    ov = ctx.analytics.overview()
    assert ov["contacts_optin"] >= 1 and ov["templates_total"] >= 1
    hist = ctx.analytics.task_history(days=3)
    assert len(hist) == 4
