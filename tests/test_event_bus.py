import asyncio

from nova_core.events import BaseEvent, EventBus, EventType


def test_event_bus_delivers_to_async_and_wildcard_handlers() -> None:
    asyncio.run(_run_event_bus_delivery_test())


async def _run_event_bus_delivery_test() -> None:
    bus = EventBus()
    seen: list[str] = []

    async def typed_handler(event: BaseEvent) -> None:
        seen.append(f"typed:{event.event_type}")

    def wildcard_handler(event: BaseEvent) -> None:
        seen.append(f"wildcard:{event.event_type}")

    bus.subscribe(EventType.COMMAND_REQUESTED, typed_handler)
    bus.subscribe("*", wildcard_handler)

    await bus.publish(BaseEvent(event_type=EventType.COMMAND_REQUESTED, source="test"))

    assert seen == [
        f"typed:{EventType.COMMAND_REQUESTED}",
        f"wildcard:{EventType.COMMAND_REQUESTED}",
    ]
