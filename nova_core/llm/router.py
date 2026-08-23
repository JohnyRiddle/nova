"""Local-first model routing decisions for NOVA."""

from __future__ import annotations

from pydantic import BaseModel

from nova_core.config import AppSettings


class RoutingDecision(BaseModel):
    provider: str
    agent: str
    decision: str
    requires_confirmation: bool = False
    reason: str
    local_only: bool = False
    cloud_fallback_allowed: bool = False


class ModelRouter:
    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or AppSettings()

    def route(
        self,
        *,
        task_type: str,
        privacy_level: str = "normal",
        risk_level: str = "low",
        agent: str | None = None,
    ) -> RoutingDecision:
        task = task_type.strip().lower()
        privacy = privacy_level.strip().lower()
        risk = risk_level.strip().lower()
        routing = self.settings.llm.routing

        if task == "unsafe_task" or risk == "critical":
            return RoutingDecision(
                provider="none",
                agent=agent or "security_agent",
                decision="deny",
                reason="Unsafe or critical task is denied by routing policy.",
                local_only=True,
            )
        if task in {"high_risk", "device_control"} or risk == "high":
            return RoutingDecision(
                provider="local",
                agent=agent or "security_agent",
                decision="require_confirmation",
                requires_confirmation=True,
                reason="High-risk task requires confirmation before execution.",
                local_only=True,
            )
        if task in {"private_memory_task", "memory"} or privacy in {"private", "sensitive", "critical"}:
            return RoutingDecision(
                provider="local_only",
                agent=agent or "memory_agent",
                decision="allow",
                reason="Private, sensitive, or memory-related tasks must remain local.",
                local_only=True,
            )
        if task in {"code_task", "code"}:
            return RoutingDecision(
                provider="local_coder",
                agent=agent or "coder_agent",
                decision="allow",
                reason="Code task routes to local coder provider.",
                local_only=True,
            )
        if task == "file_analysis":
            return RoutingDecision(
                provider="local_rag",
                agent=agent or "file_agent",
                decision="allow",
                reason="File analysis routes to local retrieval/provider path.",
                local_only=True,
            )
        if task in {"external_research", "research"}:
            return RoutingDecision(
                provider="local",
                agent=agent or "research_agent",
                decision="allow",
                requires_confirmation=routing.allow_cloud_fallback and routing.require_confirmation_for_cloud,
                reason="Research is local-first; cloud fallback is optional only when configured.",
                local_only=False,
                cloud_fallback_allowed=bool(routing.allow_cloud_fallback),
            )
        if task in {"complex_reasoning", "unknown"}:
            return RoutingDecision(
                provider="local",
                agent=agent or "general_agent",
                decision="allow",
                requires_confirmation=routing.allow_cloud_fallback and routing.require_confirmation_for_cloud,
                reason="Complex reasoning is local-first with optional cloud fallback if enabled.",
                cloud_fallback_allowed=bool(routing.allow_cloud_fallback),
            )
        return RoutingDecision(
            provider="local",
            agent=agent or "general_agent",
            decision="allow",
            reason="Simple chat can be handled locally.",
            local_only=True,
        )
