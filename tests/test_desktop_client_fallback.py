import asyncio

from apps.desktop.client import FallbackRuntimeClient
from apps.desktop.client.base import RuntimeClientResponse, RuntimeClientStatus
from apps.desktop.client.errors import RuntimeServerUnavailableError


class DownServerClient:
    async def send_message(self, message: str) -> RuntimeClientResponse:
        raise RuntimeServerUnavailableError("down")

    async def get_status(self) -> RuntimeClientStatus:
        raise RuntimeServerUnavailableError("down")


class HealthyFallbackClient:
    async def send_message(self, message: str) -> RuntimeClientResponse:
        return RuntimeClientResponse(text="fallback ok", mode="in_process")

    async def get_status(self) -> RuntimeClientStatus:
        return RuntimeClientStatus(
            available=True,
            mode="in_process",
            runtime={"runtime_id": "fallback"},
            llm={"provider": "dummy", "model": "nova-dummy"},
        )


def test_fallback_status_marks_runtime_as_fallback() -> None:
    client = FallbackRuntimeClient(
        primary=DownServerClient(),
        fallback=HealthyFallbackClient(),
        fallback_enabled=True,
    )

    status = asyncio.run(client.get_status())

    assert status.available is True
    assert status.mode == "in_process"
    assert status.runtime["fallback"] is True
    assert "Runtime API unavailable" in status.error


def test_disabled_fallback_status_unavailable() -> None:
    client = FallbackRuntimeClient(
        primary=DownServerClient(),
        fallback=HealthyFallbackClient(),
        fallback_enabled=False,
    )

    status = asyncio.run(client.get_status())

    assert status.available is False
    assert status.mode == "server"
    assert status.error == "RuntimeServerUnavailableError"
