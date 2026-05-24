"""Small asyncio event bus."""

from __future__ import annotations

import asyncio
import inspect
from collections import defaultdict
from collections.abc import Awaitable, Callable

from nova_core.events.events import BaseEvent

EventHandler = Callable[[BaseEvent], Awaitable[None] | None]


class EventBus:
    """In-process pub/sub bus for Phase 0."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._wildcard_handlers: list[EventHandler] = []

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        event_key = str(event_type)
        if event_key == "*":
            self._wildcard_handlers.append(handler)
            return
        self._handlers[event_key].append(handler)

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        event_key = str(event_type)
        handlers = self._wildcard_handlers if event_key == "*" else self._handlers[event_key]
        handlers.remove(handler)

    async def publish(self, event: BaseEvent) -> None:
        handlers = [*self._handlers.get(str(event.event_type), []), *self._wildcard_handlers]
        await asyncio.gather(*(self._call(handler, event) for handler in handlers))

    async def _call(self, handler: EventHandler, event: BaseEvent) -> None:
        result = handler(event)
        if inspect.isawaitable(result):
            await result
