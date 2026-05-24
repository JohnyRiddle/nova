"""FastAPI dependency for Runtime Control Panel service."""

from __future__ import annotations

from fastapi import Request

from apps.local_server.services.control_service import ControlPanelService


def get_control_service(request: Request) -> ControlPanelService:
    return request.app.state.control_service
