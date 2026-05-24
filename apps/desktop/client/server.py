"""HTTP desktop runtime client for NOVA Runtime API nodes."""

from __future__ import annotations

import asyncio
import json
import socket
from dataclasses import dataclass
from typing import Any
from urllib import error, request

from apps.desktop.client.base import RuntimeClientResponse, RuntimeClientStatus
from apps.desktop.client.errors import (
    RuntimeClientError,
    RuntimeClientInvalidResponseError,
    RuntimeClientTimeoutError,
    RuntimeServerUnavailableError,
)


class ServerRuntimeClient:
    """Thin HTTP adapter for a NOVA Runtime API node."""

    def __init__(self, base_url: str, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def send_message(self, message: str) -> RuntimeClientResponse:
        payload = await asyncio.to_thread(
            self._request_json,
            "POST",
            "/chat",
            {"message": message, "source": "desktop"},
        )
        if not isinstance(payload, dict) or "response" not in payload:
            raise RuntimeClientInvalidResponseError("Runtime API returned an invalid chat response")
        return RuntimeClientResponse(
            text=str(payload.get("response") or ""),
            mode="server",
            metadata={
                "success": bool(payload.get("success")),
                "task_id": payload.get("task_id"),
                "agent_id": payload.get("agent_id"),
                "error": payload.get("error"),
            },
        )

    async def get_status(self) -> RuntimeClientStatus:
        payload = await asyncio.to_thread(self._request_json, "GET", "/runtime/status", None)
        if not isinstance(payload, dict):
            raise RuntimeClientInvalidResponseError("Runtime API returned an invalid status response")
        llm = payload.get("llm") if isinstance(payload.get("llm"), dict) else {}
        return RuntimeClientStatus(
            available=True,
            mode=str(payload.get("mode") or "server"),
            runtime=payload,
            llm=llm,
        )

    async def health(self) -> bool:
        payload = await asyncio.to_thread(self._request_json, "GET", "/health", None)
        return isinstance(payload, dict) and payload.get("status") == "ok"

    def _request_json(self, method: str, path: str, payload: dict[str, Any] | None) -> dict[str, Any]:
        body = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except socket.timeout as exc:
            raise RuntimeClientTimeoutError("Runtime API request timed out") from exc
        except TimeoutError as exc:
            raise RuntimeClientTimeoutError("Runtime API request timed out") from exc
        except error.URLError as exc:
            if isinstance(exc.reason, socket.timeout):
                raise RuntimeClientTimeoutError("Runtime API request timed out") from exc
            raise RuntimeServerUnavailableError("Runtime API is unavailable") from exc
        except OSError as exc:
            raise RuntimeServerUnavailableError("Runtime API is unavailable") from exc
        try:
            parsed = json.loads(raw or "{}")
        except json.JSONDecodeError as exc:
            raise RuntimeClientInvalidResponseError("Runtime API returned invalid JSON") from exc
        if not isinstance(parsed, dict):
            raise RuntimeClientInvalidResponseError("Runtime API returned a non-object response")
        return parsed


@dataclass
class FallbackRuntimeClient:
    """Server-first client with optional in-process fallback."""

    primary: ServerRuntimeClient
    fallback: Any | None = None
    fallback_enabled: bool = True

    async def send_message(self, message: str) -> RuntimeClientResponse:
        try:
            return await self.primary.send_message(message)
        except RuntimeClientError as exc:
            if not self.fallback_enabled or self.fallback is None:
                return RuntimeClientResponse(
                    text="Runtime API unavailable. In-process fallback is disabled.",
                    mode="server",
                    metadata={"error": exc.__class__.__name__, "fallback": False},
                )
            response = await self.fallback.send_message(message)
            response.metadata = {
                **response.metadata,
                "fallback": True,
                "warning": "Runtime API unavailable. Switched to in-process fallback.",
                "server_error": exc.__class__.__name__,
            }
            return response

    async def get_status(self) -> RuntimeClientStatus:
        try:
            return await self.primary.get_status()
        except RuntimeClientError as exc:
            if not self.fallback_enabled or self.fallback is None:
                return RuntimeClientStatus(
                    available=False,
                    mode="server",
                    error=exc.__class__.__name__,
                )
            status = await self.fallback.get_status()
            status.error = f"Runtime API unavailable; using in-process fallback ({exc.__class__.__name__})"
            status.runtime = {**status.runtime, "fallback": True}
            return status
