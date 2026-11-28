"""Campaign runner: consent-safe sequential sender as a Task Queue handler.

- Works only with contacts whose consent_status == Opt-in
- Skips anything not Pending
- Honors the per-message delay
- FloodWait raises TaskQueueService.FloodWait, which pauses the task
- Pause/Resume/Cancel between messages via queue checkpoint
"""
from __future__ import annotations

import asyncio

from core.logging import get_logger
from services import task_queue
from services.database import new_session

log = get_logger("campaign_runner")


async def run_campaign(payload: dict, progress, ctx) -> None:
    from models import Account, Campaign
    from services.task_queue import FloodWait

    campaign_id = int(payload.get("campaign_id", 0))
    camp = ctx.campaigns.get(campaign_id)
    if camp is None:
        raise RuntimeError(f"Campaign #{campaign_id} not found")

    # resolve the sending account
    account_id = camp.account_id
    if account_id is None:
        # fall back to first online account
        online = ctx.telegram.online_ids() if ctx.telegram else []
        if not online:
            raise RuntimeError("No online account available to send this campaign")
        account_id = online[0]
    client = ctx.telegram.client_for(account_id) if ctx.telegram else None
    if client is None or client.status != "Online":
        raise RuntimeError("Selected account is not online — connect it in Accounts")

    with new_session() as s:
        account = s.get(Account, account_id)
        api_ok = account is not None

    delay = max(0.5, float(camp.delay_seconds or 3.0))
    recipients = ctx.campaigns.recipients(campaign_id)
    pending = [r for r in recipients if r.status == "Pending"]
    total = len(pending)
    if total == 0:
        ctx.campaigns.set_status(campaign_id, "Completed")
        return

    template = ctx.templates.get(camp.template_id) if camp.template_id else None
    if template is None:
        raise RuntimeError("Campaign template missing")

    done = 0
    sent = 0
    failed = 0
    for r in pending:
        await ctx.task_queue.checkpoint(progress.task_id)
        # fetch contact fresh — consent is checked again at send time
        with new_session() as s:
            from models import Contact

            contact = s.get(Contact, r.contact_id)
            if contact is None:
                ctx.campaigns.mark_recipient(campaign_id, r.contact_id, "Skipped", "contact deleted")
                continue
            # consent re-check: never message non-consenting recipients
            if contact.consent_status != "Opt-in":
                ctx.campaigns.mark_recipient(campaign_id, r.contact_id, "Skipped", f"consent={contact.consent_status}")
                ctx.log_activity("campaign", f"Skipped {contact.display_name}: consent={contact.consent_status}")
                continue
            handle = contact.username and ("@" + contact.username)
            target = handle or (contact.tg_id or "")
            name = contact.display_name
            username = contact.username or ""

        if not target:
            ctx.campaigns.mark_recipient(campaign_id, r.contact_id, "Failed", "no username or Telegram ID")
            failed += 1
            done += 1
            progress.progress(done, total)
            continue

        body = ctx.templates.render(template.body, name=name, username=username)
        try:
            ok = await client.send_message(target, body, file_path=template.attachment_path or None)
            if ok:
                ctx.campaigns.mark_recipient(campaign_id, r.contact_id, "Sent")
                sent += 1
                ctx.log_activity("campaign", f"Sent to {name} ({target})")
        except FloodWait as fw:
            ctx.log_activity("campaign", f"FloodWait {fw.seconds}s during campaign {camp.name}", "warning")
            raise
        except Exception as exc:
            detail = str(exc)[:300]
            if "FloodWait" in detail:
                import re

                m = re.search(r"(\d+)", detail)
                if m:
                    raise FloodWait(int(m.group(1))) from exc
            ctx.campaigns.mark_recipient(campaign_id, r.contact_id, "Failed", detail)
            failed += 1
            ctx.log_activity("campaign", f"Failed to send to {name}: {detail}", "error")
        done += 1
        progress.progress(done, total)
        if done < total:
            await ctx.task_queue.sleep(progress.task_id, delay)

    ctx.campaigns.set_status(campaign_id, "Completed")
    ctx.log_activity("campaign", f"Campaign {camp.name} finished: {sent} sent, {failed} failed")
    ctx.notify("success", "Campaign finished", f"{camp.name}: {sent} sent, {failed} failed")


def register(ctx) -> None:
    ctx.task_queue.register_handler("campaign", lambda payload, progress: run_campaign(payload, progress, ctx))
