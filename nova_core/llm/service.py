"""LLM service with permission, audit, and event integration."""

from __future__ import annotations

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import AppSettings
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import SessionIdentity
from nova_core.llm.base import LLMProvider, LLMResponse
from nova_core.llm.dummy import DummyProvider
from nova_core.llm.errors import LLMConfigurationError, LLMProviderError
from nova_core.llm.ollama import OllamaProvider
from nova_core.llm.openai_provider import OpenAIProvider
from nova_core.permissions import Capability, PermissionDecision, PermissionEngine
from nova_core.security import RiskLevel


SAFE_LLM_ERROR_MESSAGE = "NOVA не смогла получить ответ от LLM. Проверьте настройки провайдера."


class LLMService:
    def __init__(
        self,
        *,
        settings: AppSettings,
        permission_engine: PermissionEngine,
        audit_logger: AuditLogger,
        event_bus: EventBus,
        provider: LLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.permission_engine = permission_engine
        self.audit_logger = audit_logger
        self.event_bus = event_bus
        self.provider = provider

    async def generate_response(
        self,
        prompt: str,
        session: SessionIdentity,
        context: dict | None = None,
    ) -> str:
        provider_name = self.settings.llm.provider
        prompt_length = len(prompt)
        safe_details = {"provider": provider_name, "prompt_length": prompt_length}

        await self._publish(EventType.LLM_REQUEST_STARTED, safe_details)
        self._audit(
            session=session,
            action="llm_request_started",
            decision=AuditDecision.CREATED,
            risk_level=RiskLevel.LOW,
            details=safe_details,
        )

        try:
            provider = self.provider or self._create_provider(provider_name)
            capability = self._capability_for_provider(provider.provider_name)
            permission = self._check_permission(
                session=session,
                provider_name=provider.provider_name,
                capability=capability,
            )
            if permission is not PermissionDecision.ALLOW:
                raise LLMConfigurationError("LLM request was denied by permission policy.")

            if prompt_length > self.settings.llm.max_prompt_chars:
                raise LLMConfigurationError("Prompt exceeds local runtime guardrail.")

            response_obj = await self._generate_structured(provider, prompt, context or {})
            response = response_obj.text
        except LLMProviderError as exc:
            self._audit(
                session=session,
                action="llm_request_failed",
                decision=AuditDecision.DENY,
                risk_level=RiskLevel.LOW,
                details={**safe_details, "error": str(exc), "error_category": exc.__class__.__name__},
            )
            await self._publish(EventType.LLM_REQUEST_FAILED, {**safe_details, "error_category": exc.__class__.__name__})
            return SAFE_LLM_ERROR_MESSAGE

        completed_details = {
            **safe_details,
            "model": response_obj.model,
            "response_length": len(response),
            "metadata": self._audit_metadata(response_obj.metadata),
        }
        self._audit(
            session=session,
            action="llm_request_completed",
            decision=AuditDecision.EXECUTED,
            risk_level=self._risk_for_provider(provider.provider_name),
            details=completed_details,
        )
        await self._publish(
            EventType.LLM_RESPONSE_RECEIVED,
            completed_details,
        )
        return response

    async def _generate_structured(self, provider: LLMProvider, prompt: str, context: dict) -> LLMResponse:
        if hasattr(provider, "generate_response"):
            return await provider.generate_response(prompt, context=context)
        text = await provider.generate(prompt, context=context)
        return LLMResponse(
            text=text,
            provider=provider.provider_name,
            model=getattr(provider, "model", self.settings.llm.model),
            metadata={},
        )

    def _create_provider(self, provider_name: str) -> LLMProvider:
        normalized = provider_name.strip().lower()
        if normalized == "dummy":
            return DummyProvider()
        if normalized == "ollama":
            return OllamaProvider(
                base_url=self.settings.ollama.base_url,
                model=self.settings.llm.default_model or self.settings.ollama.model,
                timeout_seconds=self.settings.llm.timeout_seconds,
                max_tokens=self.settings.llm.max_tokens,
                temperature=self.settings.llm.temperature,
                health_endpoint=self.settings.ollama.health_endpoint,
                chat_endpoint=self.settings.ollama.chat_endpoint,
                generate_endpoint=self.settings.ollama.generate_endpoint,
                cpu_mode=self.settings.ollama.cpu_mode,
            )
        if normalized == "openai":
            if not self.settings.llm.allow_cloud:
                raise LLMConfigurationError("Cloud LLM provider is disabled by configuration.")
            return OpenAIProvider(
                model=self.settings.openai.model,
                api_key_env=self.settings.openai.api_key_env,
                allow_cloud=self.settings.llm.allow_cloud,
            )
        raise LLMConfigurationError(f"Unknown LLM provider: {provider_name}")

    def _capability_for_provider(self, provider_name: str) -> Capability:
        if provider_name == "openai":
            return Capability.LLM_CLOUD_GENERATE
        return Capability.LLM_LOCAL_GENERATE

    def _audit_metadata(self, metadata: dict) -> dict:
        allowed = {"local", "cpu_mode", "latency_ms", "max_tokens", "temperature", "mock"}
        return {key: value for key, value in metadata.items() if key in allowed}

    def _risk_for_provider(self, provider_name: str) -> RiskLevel:
        if provider_name == "openai":
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    def _check_permission(
        self,
        *,
        session: SessionIdentity,
        provider_name: str,
        capability: Capability,
    ) -> PermissionDecision:
        return self.permission_engine.check(
            actor_id=str(session.user_id),
            trust_level=session.trust_level,
            capability=capability,
            target=provider_name,
            context={"provider": provider_name},
            agent_capabilities={capability},
        )

    def _audit(
        self,
        *,
        session: SessionIdentity,
        action: str,
        decision: AuditDecision,
        risk_level: RiskLevel,
        details: dict,
    ) -> None:
        self.audit_logger.log(
            AuditRecord(
                session_id=session.session_id,
                actor_id=str(session.user_id),
                device_id=session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )

    async def _publish(self, event_type: EventType, payload: dict) -> None:
        await self.event_bus.publish(BaseEvent(source="llm_service", event_type=event_type, payload=payload))
