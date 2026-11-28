"""Task queue tests with asyncio (mock handlers, FloodWait path)."""
from __future__ import annotations

import asyncio

import pytest

from services.task_queue import FloodWait, TaskQueueService


@pytest.mark.asyncio
async def test_task_completion(ctx):
    q = TaskQueueService(ctx)
    loop = asyncio.get_running_loop()
    q.attach_loop(loop)

    async def handler(payload, progress):
        progress.progress(1, 1)

    q.register_handler("mock", handler)
    t = q.submit("mock", "Mock task", {}, total=1)
    for _ in range(100):
        await asyncio.sleep(0.05)
        if q.get(t.id).status == "Completed":
            break
    assert q.get(t.id).status == "Completed"


@pytest.mark.asyncio
async def test_task_floodwait_pause_then_complete(ctx):
    q = TaskQueueService(ctx)
    loop = asyncio.get_running_loop()
    q.attach_loop(loop)
    calls = {"n": 0}

    async def handler(payload, progress):
        calls["n"] += 1
        if calls["n"] == 1:
            raise FloodWait(1)  # 1 second pause (short for tests)
        progress.progress(1, 1)

    q.register_handler("flood", handler)
    t = q.submit("flood", "Flood task", {}, total=1)
    for _ in range(200):
        await asyncio.sleep(0.05)
        if q.get(t.id).status == "Completed":
            break
    assert q.get(t.id).status == "Completed"
    assert calls["n"] == 2


@pytest.mark.asyncio
async def test_task_floodwait_long_fails(ctx):
    q = TaskQueueService(ctx)
    q.attach_loop(asyncio.get_running_loop())

    async def handler(payload, progress):
        raise FloodWait(99999)

    q.register_handler("flood2", handler)
    t = q.submit("flood2", "Long flood", {}, total=1)
    for _ in range(100):
        await asyncio.sleep(0.05)
        if q.get(t.id).status in ("Failed", "Completed"):
            break
    assert q.get(t.id).status == "Failed"


@pytest.mark.asyncio
async def test_task_failure_and_retry(ctx):
    q = TaskQueueService(ctx)
    q.attach_loop(asyncio.get_running_loop())

    async def bad(payload, progress):
        raise RuntimeError("boom")

    q.register_handler("bad", bad)
    t = q.submit("bad", "Bad task", {})
    for _ in range(100):
        await asyncio.sleep(0.05)
        if q.get(t.id).status == "Failed":
            break
    assert q.get(t.id).status == "Failed"
    assert "boom" in q.get(t.id).error
    retry = q.retry(t.id)
    assert retry.title.endswith("(retry)")


@pytest.mark.asyncio
async def test_campaign_excludes_optout(ctx):
    # service-level behavior (no sending involved)
    t = ctx.templates.create("T", "hello")
    c_in = ctx.contacts.add(first_name="I", username="i", consent_status="Opt-in")
    c_out = ctx.contacts.add(first_name="O", username="o", consent_status="Opt-out")
    camp = ctx.campaigns.create("C", "", t.id, None, [c_in.id, c_out.id])
    recs = ctx.campaigns.recipients(camp.id)
    assert len(recs) == 1
    assert recs[0].contact_id == c_in.id


def test_campaign_consent_recheck(ctx):
    t = ctx.templates.create("T2", "hello")
    c = ctx.contacts.add(first_name="F", username="f", consent_status="Opt-in")
    camp = ctx.campaigns.create("C2", "", t.id, None, [c.id])
    ctx.contacts.set_consent(c.id, "Opt-out")
    contact = ctx.contacts.get(c.id)
    assert contact.consent_status == "Opt-out"
    assert ctx.campaigns.get(camp.id) is not None
