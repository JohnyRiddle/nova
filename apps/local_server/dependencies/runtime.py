"""Runtime API dependency helpers."""

from __future__ import annotations

from fastapi import Request

from apps.local_server.services.runtime_service import RuntimeService


def get_runtime_service(request: Request) -> RuntimeService:
    return request.app.state.runtime_service
