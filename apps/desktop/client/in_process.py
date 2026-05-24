"""In-process desktop runtime client."""

from __future__ import annotations

from apps.desktop.client.base import RuntimeClientResponse, RuntimeClientStatus


class InProcessRuntimeClient:
    def __init__(self, runtime) -> None:
        self.runtime = runtime

    async def send_message(self, message: str) -> RuntimeClientResponse:
        text = await self.runtime._send_message_in_process(message)
        return RuntimeClientResponse(
            text=text,
            provider=self.runtime.settings.llm.provider,
            model=self.runtime.settings.llm.default_model or self.runtime.settings.llm.model,
            mode="in_process",
            metadata={"fallback": False},
        )

    async def get_status(self) -> RuntimeClientStatus:
        return RuntimeClientStatus(
            available=True,
            mode="in_process",
            runtime={
                "runtime_id": self.runtime.settings.runtime_api.runtime_id,
                "node_type": self.runtime.settings.runtime_api.node_type,
                "mode": str(self.runtime.settings.runtime_api.mode),
                "client": "in_process",
            },
            llm={
                "provider": self.runtime.settings.llm.provider,
                "model": self.runtime.settings.llm.default_model or self.runtime.settings.llm.model,
            },
        )
