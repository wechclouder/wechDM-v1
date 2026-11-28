"""Simple synchronous in-process event bus used to decouple services and UI."""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Callable

log = logging.getLogger("wech.eventbus")


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Callable[..., Any]]] = defaultdict(list)

    def subscribe(self, topic: str, callback: Callable[..., Any]) -> None:
        if callback not in self._subs[topic]:
            self._subs[topic].append(callback)

    def unsubscribe(self, topic: str, callback: Callable[..., Any]) -> None:
        try:
            self._subs[topic].remove(callback)
        except ValueError:
            pass

    def emit(self, topic: str, *args: Any, **kwargs: Any) -> None:
        for cb in list(self._subs.get(topic, ())):
            try:
                cb(*args, **kwargs)
            except Exception:  # subscriber errors must not break emitters
                log.exception("eventbus subscriber failed for %s", topic)
