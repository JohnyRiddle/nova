"""Voice Runtime API routes."""

from __future__ import annotations

from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.schemas.voice import (
    VoicePushToTalkRequest,
    VoicePushToTalkResponse,
    VoiceSessionStartResponse,
    VoiceSessionStopResponse,
    VoiceStatusResponse,
)
from apps.local_server.services.runtime_service import RuntimeService
from nova_core.voice.errors import VoiceRuntimeDisabledError


router = APIRouter(tags=["voice"])

ALLOWED_AUDIO_MIME_TYPES = {
    "audio/wav",
    "audio/wave",
    "audio/x-wav",
    "audio/webm",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/ogg",
    "application/octet-stream",
}
MIME_EXTENSION_MAP = {
    "audio/wav": ".wav",
    "audio/wave": ".wav",
    "audio/x-wav": ".wav",
    "audio/webm": ".webm",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/m4a": ".m4a",
    "audio/ogg": ".ogg",
}


def _voice_runtime(service: RuntimeService):
    runtime = service.runtime.voice_runtime
    if runtime is None:
        raise HTTPException(status_code=503, detail="Voice runtime is not configured.")
    return runtime


@router.post("/voice/session/start", response_model=VoiceSessionStartResponse)
async def voice_session_start(service: RuntimeService = Depends(get_runtime_service)) -> VoiceSessionStartResponse:
    try:
        status = await _voice_runtime(service).start_session()
    except VoiceRuntimeDisabledError as exc:
        raise HTTPException(status_code=403, detail="Voice runtime is disabled.") from exc
    return VoiceSessionStartResponse.model_validate(status.to_dict())


@router.post("/voice/session/stop", response_model=VoiceSessionStopResponse)
async def voice_session_stop(service: RuntimeService = Depends(get_runtime_service)) -> VoiceSessionStopResponse:
    status = await _voice_runtime(service).stop_session()
    return VoiceSessionStopResponse.model_validate(status.to_dict())


@router.get("/voice/session/status", response_model=VoiceStatusResponse)
async def voice_session_status(service: RuntimeService = Depends(get_runtime_service)) -> VoiceStatusResponse:
    return VoiceStatusResponse.model_validate(_voice_runtime(service).status_dict())


@router.post("/voice/push-to-talk", response_model=VoicePushToTalkResponse)
async def voice_push_to_talk(
    request: Request,
    service: RuntimeService = Depends(get_runtime_service),
) -> VoicePushToTalkResponse:
    runtime = _voice_runtime(service)
    uploaded_path: Path | None = None
    try:
        payload = await _parse_voice_request(request, service)
        uploaded_path = payload.pop("_uploaded_path", None)
        result = await runtime.push_to_talk(
            text_hint=payload.get("text_hint"),
            audio_path=payload.get("audio_path"),
            session_id=payload.get("session_id"),
            source=runtime.settings.voice_runtime.default_source,
            speak=payload.get("speak", True),
        )
    except VoiceRuntimeDisabledError as exc:
        raise HTTPException(status_code=403, detail="Voice runtime is disabled.") from exc
    except HTTPException:
        raise
    finally:
        if uploaded_path is not None and service.runtime.settings.voice_runtime.delete_uploaded_audio:
            uploaded_path.unlink(missing_ok=True)
    return VoicePushToTalkResponse.model_validate(result.to_dict())


async def _parse_voice_request(request: Request, service: RuntimeService) -> dict:
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        return await _parse_multipart_voice_request(request, service)
    try:
        payload = VoicePushToTalkRequest.model_validate(await request.json())
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid voice request payload.") from exc
    return payload.model_dump()


async def _parse_multipart_voice_request(request: Request, service: RuntimeService) -> dict:
    settings = service.runtime.settings
    body = await request.body()
    if len(body) > settings.voice_runtime.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Voice audio upload is too large.")
    content_type = request.headers.get("content-type", "")
    message = BytesParser(policy=default).parsebytes(
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
    )
    if not message.is_multipart():
        raise HTTPException(status_code=400, detail="Invalid multipart voice upload.")
    fields: dict[str, str] = {}
    file_payload: bytes | None = None
    file_name = "speech.webm"
    file_mime = "application/octet-stream"
    for part in message.iter_parts():
        disposition = part.get("content-disposition", "")
        if "form-data" not in disposition:
            continue
        name = part.get_param("name", header="content-disposition")
        payload = part.get_payload(decode=True) or b""
        if name == "file":
            file_payload = payload
            file_name = part.get_filename() or file_name
            file_mime = (part.get_content_type() or file_mime).lower()
        elif name:
            fields[str(name)] = payload.decode("utf-8", errors="ignore")
    if file_payload is None:
        raise HTTPException(status_code=400, detail="Voice audio upload requires a file field.")
    if len(file_payload) > settings.voice_runtime.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Voice audio upload is too large.")
    if file_mime not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported audio MIME type.")
    extension = _safe_audio_extension(file_name, file_mime, settings.voice_runtime.allowed_upload_extensions)
    upload_dir = _voice_upload_dir(settings)
    upload_dir.mkdir(parents=True, exist_ok=True)
    uploaded_path = upload_dir / f"voice_upload_{uuid4().hex}{extension}"
    uploaded_path.write_bytes(file_payload)
    return {
        "text_hint": None,
        "audio_path": str(uploaded_path),
        "session_id": fields.get("session_id") or None,
        "speak": fields.get("speak", "true").strip().lower() not in {"0", "false", "no", "off"},
        "_uploaded_path": uploaded_path,
    }


def _safe_audio_extension(file_name: str, mime_type: str, allowed_extensions: list[str]) -> str:
    extension = Path(file_name).suffix.lower() or MIME_EXTENSION_MAP.get(mime_type, "")
    allowed = {item.lower() if item.startswith(".") else f".{item.lower()}" for item in allowed_extensions}
    if extension not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported audio file extension.")
    return extension


def _voice_upload_dir(settings) -> Path:
    configured = Path(settings.voice_runtime.upload_dir)
    if configured.is_absolute():
        return configured
    return Path(settings.nova_home) / configured
