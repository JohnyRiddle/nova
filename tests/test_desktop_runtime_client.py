import asyncio
from types import SimpleNamespace

from apps.desktop.client import FallbackRuntimeClient, InProcessRuntimeClient, create_desktop_runtime_client
from apps.desktop.client.base import RuntimeClientResponse
from apps.desktop.client.errors import RuntimeServerUnavailableError
from nova_core.config import AppSettings, DesktopSettings


class FakeRuntime:
    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or AppSettings()
        self.session = SimpleNamespace()

    async def _send_message_in_process(self, message: str) -> str:
        return f"in-process: {message}"


class FailingPrimary:
    async def send_message(self, message: str) -> RuntimeClientResponse:
        raise RuntimeServerUnavailableError("down")

    async def get_status(self):
        raise RuntimeServerUnavailableError("down")


def test_client_mode_selection_from_config() -> None:
    runtime = FakeRuntime(
        AppSettings(desktop=DesktopSettings(runtime_mode="server", fallback_to_in_process=True))
    )

    client = create_desktop_runtime_client(runtime.settings, runtime)

    assert isinstance(client, FallbackRuntimeClient)


def test_in_process_client_response() -> None:
    runtime = FakeRuntime()
    client = InProcessRuntimeClient(runtime)

    response = asyncio.run(client.send_message("hello"))

    assert response.text == "in-process: hello"
    assert response.mode == "in_process"
    assert response.provider == runtime.settings.llm.provider


def test_fallback_to_in_process_on_server_unavailable() -> None:
    runtime = FakeRuntime()
    fallback = FallbackRuntimeClient(
        primary=FailingPrimary(),
        fallback=InProcessRuntimeClient(runtime),
        fallback_enabled=True,
    )

    response = asyncio.run(fallback.send_message("hello"))

    assert response.text == "in-process: hello"
    assert response.mode == "in_process"
    assert response.metadata["fallback"] is True
    assert "Runtime API unavailable" in response.metadata["warning"]


def test_no_fallback_returns_safe_error() -> None:
    fallback = FallbackRuntimeClient(primary=FailingPrimary(), fallback=None, fallback_enabled=False)

    response = asyncio.run(fallback.send_message("hello"))

    assert response.mode == "server"
    assert "fallback is disabled" in response.text
    assert response.metadata["fallback"] is False
