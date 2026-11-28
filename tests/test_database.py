"""Database, settings and accounts tests (no Telegram needed)."""
from __future__ import annotations

from services import database


def test_database_created(ctx):
    counts = database.counts_by_table()
    for table in ("accounts", "contacts", "message_templates", "campaigns",
                  "user_settings", "themes", "vault_entries", "tasks"):
        assert table in counts


def test_settings_roundtrip(ctx):
    ctx.settings.set("test.key", {"a": 1})
    assert ctx.settings.get("test.key") == {"a": 1}
    ctx.settings.set("test.key", 42)
    assert ctx.settings.get("test.key") == 42


def test_settings_defaults(ctx):
    assert ctx.settings.get("campaign.default_delay") is not None
    assert ctx.settings.get("nonexistent.key", "fallback") == "fallback"


def test_account_limit(ctx):
    from core import config

    made = 0
    for i in range(config.MAX_ACCOUNTS):
        ctx.accounts.add(f"+1555000{i:02d}", 1, "hash", f"Acc{i}")
        made += 1
    import pytest

    with pytest.raises(ValueError):
        ctx.accounts.add("+15559999", 1, "hash", "Extra")


def test_account_api_hash_encrypted(ctx):
    a = ctx.accounts.add("+15551234", 42, "topsecret", "X")
    assert "topsecret" not in a.api_hash_enc
    assert ctx.accounts.api_hash(a.id) == "topsecret"


def test_account_duplicate_phone(ctx):
    import pytest

    ctx.accounts.add("+15550001", 1, "h", "A")
    with pytest.raises(ValueError):
        ctx.accounts.add("+15550001", 1, "h", "B")
