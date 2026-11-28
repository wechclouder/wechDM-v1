"""Asyncio-based task queue with statuses, pause/resume and FloodWait handling.

Runs inside the qasync Qt event loop: tasks never block the GUI.
"""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

from sqlalchemy import select

from core import config
from core.logging import get_logger
from models import Task
from services.database import new_session

log = get_logger("task_queue")

TELETHON_FLOOD_ERR = "FloodWaitError"


class FloodWait(Exception):
    """Normalized FloodWait signal carrying the wait seconds."""

    def __init__(self, seconds: int) -> None:
        super().__init__(f"FloodWait {seconds}s")
        self.seconds = int(seconds)


class TaskQueueService:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self._tasks: dict[int, asyncio.Task] = {}
        self._paused: set[int] = set()
        self._cancelled: set[int] = set()
        self._handlers: dict[str, Callable[[dict, Any], Awaitable[None]]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    # ---------------------------------------------------------------- API
    def register_handler(self, kind: str, handler: Callable[[dict, Any], Awaitable[None]]) -> None:
        self._handlers[kind] = handler

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self._resume_interrupted()

    def submit(self, kind: str, title: str, payload: dict | None = None,
               priority: str = "Normal", total: int = 0) -> Task:
        with new_session() as s:
            t = Task(
                kind=kind,
                title=title,
                payload_json=json.dumps(payload or {}, ensure_ascii=False),
                priority=config.TASK_PRIORITIES.get(priority, 5),
                total=total,
                status="Pending",
            )
            s.add(t)
            s.commit()
            s.refresh(t)
            s.expunge(t)
        self.ctx.log_activity("task", f"Task queued: {title}")
        self.ctx.bus.emit("tasks.changed")
        self._spawn(t.id)
        return t

    def _spawn(self, task_id: int) -> None:
        if self._loop is None:
            log.warning("task %s queued before loop attached; will resume on start", task_id)
            return
        self._loop.create_task(self._run(task_id))

    # ---------------------------------------------------------------- control
    def pause(self, task_id: int) -> None:
        self._paused.add(task_id)
        self._set_status(task_id, "Paused")
        self.ctx.log_activity("task", f"Task #{task_id} paused")

    def resume(self, task_id: int) -> None:
        self._paused.discard(task_id)
        self._set_status(task_id, "Running")
        self.ctx.log_activity("task", f"Task #{task_id} resumed")
        self.ctx.bus.emit("tasks.changed")

    def cancel(self, task_id: int) -> None:
        self._cancelled.add(task_id)
        task = self._tasks.get(task_id)
        if task and not task.done():
            task.cancel()
        self._set_status(task_id, "Cancelled")
        self.ctx.log_activity("task", f"Task #{task_id} cancelled")

    def retry(self, task_id: int) -> Task:
        with new_session() as s:
            original = s.get(Task, task_id)
            payload = json.loads(original.payload_json) if original else {}
            kind, title, prio, total = (
                original.kind, original.title, original.priority, original.total
            ) if original else ("custom", "retry", 5, 0)
        return self.submit(kind, title + " (retry)", payload, prio, total)

    # ---------------------------------------------------------------- runner
    async def _run(self, task_id: int) -> None:
        with new_session() as s:
            t = s.get(Task, task_id)
            if t is None:
                return
            kind, payload_json = t.kind, t.payload_json
            t.status = "Running"
            t.started_at = datetime.now(timezone.utc)
            s.commit()
        self.ctx.bus.emit("tasks.changed")
        handler = self._handlers.get(kind)
        report = self._ProgressReporter(self, task_id)
        try:
            if handler is None:
                raise RuntimeError(f"No handler registered for task kind '{kind}'")
            await handler(json.loads(payload_json), report)
            if task_id in self._cancelled:
                return
            self._finish(task_id, "Completed")
            self.ctx.notify("success", "Task completed", kind)
        except FloodWait as fw:
            if fw.seconds > config.FLOOD_WAIT_HARD_LIMIT:
                self._finish(task_id, "Failed", f"FloodWait too long: {fw.seconds}s")
                self.ctx.notify("warning", "FloodWait too long", f"{fw.seconds}s — task failed politely")
                return
            resume_at = datetime.now(timezone.utc) + timedelta(seconds=fw.seconds + 1)
            self._pause_for_flood(task_id, resume_at, fw.seconds)
            self.ctx.notify("warning", "FloodWait", f"Task paused for {fw.seconds}s (Telegram limit)")
            await asyncio.sleep(fw.seconds + 1)
            if task_id in self._cancelled:
                return
            self._paused.discard(task_id)
            self._set_status(task_id, "Running")
            try:
                await handler(json.loads(payload_json), report)
                self._finish(task_id, "Completed")
                self.ctx.notify("success", "Task completed after FloodWait", kind)
            except Exception as exc:
                self._finish(task_id, "Failed", str(exc))
                self.ctx.notify("error", "Task failed", str(exc))
        except asyncio.CancelledError:
            self._finish(task_id, "Cancelled")
        except Exception as exc:
            log.exception("task %s failed", task_id)
            self._finish(task_id, "Failed", str(exc))
            self.ctx.notify("error", "Task failed", str(exc))
        finally:
            self._tasks.pop(task_id, None)
            self._paused.discard(task_id)
            self._cancelled.discard(task_id)

    async def checkpoint(self, task_id: int) -> None:
        """Await point: honors pause and cancel requests between steps."""
        while task_id in self._paused:
            await asyncio.sleep(0.4)
        if task_id in self._cancelled:
            raise asyncio.CancelledError()

    async def sleep(self, task_id: int, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            await self.checkpoint(task_id)
            await asyncio.sleep(min(0.2, max(0.0, end - time.monotonic())))

    # ---------------------------------------------------------------- db utils
    class _ProgressReporter:
        def __init__(self, svc: "TaskQueueService", task_id: int) -> None:
            self._svc = svc
            self.task_id = task_id

        def progress(self, done: int, total: int) -> None:
            self._svc._set_progress(self.task_id, done, total)

    def _set_progress(self, task_id: int, done: int, total: int) -> None:
        with new_session() as s:
            t = s.get(Task, task_id)
            if t:
                t.total = total
                t.progress = done
                s.commit()
        self.ctx.bus.emit("tasks.changed")

    def _set_status(self, task_id: int, status: str) -> None:
        with new_session() as s:
            t = s.get(Task, task_id)
            if t:
                t.status = status
                s.commit()
        self.ctx.bus.emit("tasks.changed")

    def _finish(self, task_id: int, status: str, error: str = "") -> None:
        with new_session() as s:
            t = s.get(Task, task_id)
            if t:
                t.status = status
                t.error = error
                t.finished_at = datetime.now(timezone.utc)
                s.commit()
        level = "info" if status in ("Completed", "Cancelled") else "error"
        self.ctx.log_activity("task", f"Task #{task_id} {status}" + (f": {error}" if error else ""), level)
        self.ctx.bus.emit("tasks.changed")

    def _pause_for_flood(self, task_id: int, resume_at: datetime, seconds: int) -> None:
        with new_session() as s:
            t = s.get(Task, task_id)
            if t:
                t.status = "Paused"
                t.resume_at = resume_at
                t.error = f"FloodWait {seconds}s"
                s.commit()
        self.ctx.bus.emit("tasks.changed")

    def _resume_interrupted(self) -> None:
        """On startup, re-queue tasks that were Running when the app closed."""
        with new_session() as s:
            rows = s.execute(select(Task).where(Task.status.in_(["Running", "Paused"]))).scalars().all()
            ids = [t.id for t in rows]
        for tid in ids:
            self._set_status(tid, "Pending")
            self._spawn(tid)

    # ---------------------------------------------------------------- queries
    def query(self, status: str | None = None) -> list[Task]:
        with new_session() as s:
            q = select(Task).order_by(Task.created_at.desc()).limit(500)
            if status and status != "All":
                q = q.where(Task.status == status)
            rows = s.execute(q).scalars().all()
            s.expunge_all()
            return list(rows)

    def get(self, task_id: int) -> Task | None:
        with new_session() as s:
            t = s.get(Task, task_id)
            if t:
                s.expunge(t)
            return t
