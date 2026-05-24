"""Thin service layer for Runtime API communication."""

from __future__ import annotations

from nova_core.audit import AuditDecision
from nova_core.chat.errors import ChatHistoryError
from nova_core.events import EventType
from nova_core.llm.ollama import OllamaProvider

from apps.local_server.runtime import RuntimeNode, ServerRuntime
from apps.local_server.schemas.chat import ChatRequest, ChatResponse
from apps.local_server.schemas.runtime import LLMStatus, RuntimeStatusResponse


class RuntimeService:
    def __init__(self, runtime: ServerRuntime) -> None:
        self.runtime = runtime
        if self.runtime.voice_runtime is not None:
            self.runtime.voice_runtime.set_chat_callable(self._voice_chat)

    async def health(self) -> dict:
        return {"status": "ok"}

    async def status(self) -> RuntimeStatusResponse:
        node = self.runtime.node
        state_status = self.runtime.portable_state.status() if self.runtime.portable_state is not None else {}
        return RuntimeStatusResponse(
            runtime_id=node.runtime_id,
            node_type=node.node_type,
            mode=node.mode,
            nova_home=str(self.runtime.settings.nova_home),
            portable_state_enabled=self.runtime.settings.portable_state_enabled,
            remote_enabled=self.runtime.settings.runtime_api.allow_remote,
            server_connected=False,
            capabilities=["chat", "voice", "memory", "permissions", "plugins"],
            state_categories=state_status.get("state_categories", []),
            llm=await self._llm_status(),
        )

    async def _llm_status(self) -> LLMStatus:
        settings = self.runtime.settings
        provider = settings.llm.provider
        model = settings.llm.default_model or settings.llm.model
        if provider == "ollama":
            ollama = OllamaProvider(
                base_url=settings.ollama.base_url,
                model=model,
                timeout_seconds=min(settings.llm.timeout_seconds, 5),
                max_tokens=settings.llm.max_tokens,
                temperature=settings.llm.temperature,
                health_endpoint=settings.ollama.health_endpoint,
                chat_endpoint=settings.ollama.chat_endpoint,
                generate_endpoint=settings.ollama.generate_endpoint,
                cpu_mode=settings.ollama.cpu_mode,
            )
            try:
                health = await ollama.health_check()
            except Exception as exc:
                return LLMStatus(
                    provider=provider,
                    model=model,
                    available=False,
                    cpu_mode=settings.ollama.cpu_mode,
                    base_url=settings.ollama.base_url,
                    error=str(exc),
                )
            return LLMStatus(
                provider=provider,
                model=model,
                available=True,
                cpu_mode=bool(health.get("cpu_mode", settings.ollama.cpu_mode)),
                base_url=settings.ollama.base_url,
            )
        return LLMStatus(provider=provider, model=model, available=True, cpu_mode=None, base_url=None)

    async def chat(self, request: ChatRequest) -> ChatResponse:
        source = request.source or "runtime_api"
        safe_details = self._request_details("/chat", "POST", source, len(request.message))
        chat_session_id: str | None = None
        self.runtime.audit_api(
            action="api_request_received",
            endpoint="/chat",
            method="POST",
            source=source,
            message_length=len(request.message),
            decision=AuditDecision.CREATED,
        )
        await self.runtime.publish_api(EventType.API_REQUEST_RECEIVED, safe_details)
        try:
            chat_session_id = self._store_user_message(request)
            result = await self.runtime.dispatch_chat(request.message, source)
        except Exception as exc:
            if chat_session_id:
                self._store_assistant_message(
                    chat_session_id,
                    "NOVA API request failed safely.",
                    {"error": True, "error_category": exc.__class__.__name__},
                )
            await self._fail("/chat", "POST", source, len(request.message), exc.__class__.__name__)
            raise
        if chat_session_id:
            self._store_assistant_message(
                chat_session_id,
                result.output_text,
                {
                    "success": result.success,
                    "agent_id": result.agent_id,
                    "task_id": result.task_id,
                    "error": result.error,
                    "memory": result.data.get("memory", {"used": False, "nodes": []}),
                },
            )

        action = "api_request_completed" if result.success else "api_request_failed"
        self.runtime.audit_api(
            action=action,
            endpoint="/chat",
            method="POST",
            source=source,
            message_length=len(request.message),
            success=result.success,
            error_category=result.error,
            decision=AuditDecision.EXECUTED if result.success else AuditDecision.DENY,
        )
        await self.runtime.publish_api(
            EventType.API_REQUEST_COMPLETED if result.success else EventType.API_REQUEST_FAILED,
            {**safe_details, "success": result.success, "error_category": result.error},
        )
        return ChatResponse(
            success=result.success,
            response=result.output_text,
            task_id=result.task_id,
            agent_id=result.agent_id,
            error=result.error,
            session_id=chat_session_id,
            text=result.output_text,
            metadata={"agent_id": result.agent_id, "task_id": result.task_id, "memory": result.data.get("memory", {"used": False, "nodes": []})},
            memory=result.data.get("memory", {"used": False, "nodes": []}),
        )

    async def _voice_chat(self, transcript: str, session_id: str | None, source: str) -> ChatResponse:
        if not self.runtime.settings.voice_runtime.save_to_chat_history:
            result = await self.runtime.dispatch_chat(transcript, source)
            memory = result.data.get("memory", {"used": False, "nodes": []})
            return ChatResponse(
                success=result.success,
                response=result.output_text,
                task_id=result.task_id,
                agent_id=result.agent_id,
                error=result.error,
                session_id=session_id,
                text=result.output_text,
                metadata={"agent_id": result.agent_id, "task_id": result.task_id, "memory": memory},
                memory=memory,
            )
        return await self.chat(ChatRequest(message=transcript, source=source, session_id=session_id))

    def _store_user_message(self, request: ChatRequest) -> str | None:
        service = self.runtime.chat_history_service
        if service is None or not service.enabled:
            return None
        session = service.get_or_create_session(request.session_id, request.source or "runtime_api")
        service.add_user_message(session.id, request.message, {"source": request.source or "runtime_api"})
        return session.id

    def _store_assistant_message(self, session_id: str, content: str, metadata: dict) -> None:
        service = self.runtime.chat_history_service
        if service is None or not service.enabled:
            return
        try:
            service.add_assistant_message(session_id, content, metadata)
        except ChatHistoryError:
            return

    async def _fail(
        self,
        endpoint: str,
        method: str,
        source: str,
        message_length: int,
        error_category: str,
    ) -> None:
        self.runtime.audit_api(
            action="api_request_failed",
            endpoint=endpoint,
            method=method,
            source=source,
            message_length=message_length,
            success=False,
            error_category=error_category,
            decision=AuditDecision.DENY,
        )
        await self.runtime.publish_api(
            EventType.API_REQUEST_FAILED,
            {
                **self._request_details(endpoint, method, source, message_length),
                "success": False,
                "error_category": error_category,
            },
        )

    def _request_details(self, endpoint: str, method: str, source: str, message_length: int) -> dict:
        return {
            "source": "runtime_api",
            "endpoint": endpoint,
            "method": method,
            "request_source": source,
            "message_length": message_length,
            "runtime_id": self.runtime.node.runtime_id,
        }
