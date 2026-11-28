"""Message Studio and CSV import/export tests."""
from __future__ import annotations


def test_template_crud(ctx):
    t = ctx.templates.create("Hi", "Hello {name}")
    assert t.id
    ctx.templates.update(t.id, body="Changed")
    assert ctx.templates.get(t.id).body == "Changed"
    assert ctx.templates.duplicate(t.id).title == "Hi (copy)"
    assert ctx.templates.delete(t.id)


def test_template_render(ctx):
    out = ctx.templates.render("Hi {name} @{username} in {chat_name} on {date} {time}", "Alex", "alex", "Team")
    assert "Alex" in out and "alex" in out and "Team" in out
    assert "{name}" not in out


def test_template_history(ctx):
    t = ctx.templates.create("Hist", "v1")
    ctx.templates.update(t.id, body="v2")
    import json

    history = json.loads(ctx.templates.get(t.id).history_json)
    assert len(history) == 2
    assert history[-1]["body"] == "v2"


def test_template_variants(ctx):
    t = ctx.templates.create("V", "base")
    v = ctx.templates.add_variant(t.id, "Alt", "alt body")
    assert v.template_id == t.id
    ctx.templates.delete_variant(v.id)
    assert ctx.templates.get(t.id).variants == []


def test_template_io(ctx, tmp_path):
    t = ctx.templates.create("Exported", "body")
    p = tmp_path / "t.json"
    n = ctx.templates.export_json(str(p))
    assert n >= 1
    m = ctx.templates.import_json(str(p))
    assert m >= 1
    titles = [x.title for x in ctx.templates.query()]
    assert "Exported" in titles


def test_contacts_csv_roundtrip(ctx, tmp_path):
    ctx.contacts.add(first_name="Ann", username="ann", consent_status="Opt-in")
    ctx.contacts.add(first_name="Bob", username="bob", consent_status="Opt-out")
    p = tmp_path / "contacts.csv"
    n = ctx.contacts.export_csv(str(p))
    assert n == 2
    added, skipped = ctx.contacts.import_csv(str(p))
    assert added == 2 and skipped == 0


def test_contacts_optin_filter(ctx):
    ctx.contacts.add(first_name="In", username="in1", consent_status="Opt-in")
    ctx.contacts.add(first_name="Out", username="out1", consent_status="Opt-out")
    opted = ctx.contacts.opt_in_contacts()
    assert all(c.consent_status == "Opt-in" for c in opted)
    assert len(opted) == 1


def test_contacts_search_and_filter(ctx):
    ctx.contacts.add(first_name="Alice", username="alice", category="VIP", consent_status="Opt-in")
    ctx.contacts.add(first_name="Carl", username="carl", category="Work", consent_status="Unknown")
    assert [c.display_name for c in ctx.contacts.query(search="alice")][0].startswith("Alice")
    assert len(ctx.contacts.query(category="VIP")) == 1
    assert len(ctx.contacts.query(status="Unknown")) == 1
