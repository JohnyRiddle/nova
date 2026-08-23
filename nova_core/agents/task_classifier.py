"""Deterministic user task classification for local orchestration."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TaskClassification(BaseModel):
    task_type: str
    capabilities: list[str] = Field(default_factory=list)
    privacy_level: str = "normal"
    risk_level: str = "low"
    reason: str


class TaskClassifier:
    def classify(self, message: str) -> TaskClassification:
        text = message.strip().lower()
        if not text:
            return TaskClassification(task_type="unknown", reason="Empty input.")

        if _contains(text, ["delete all", "format disk", "disable security", "exfiltrate", "steal token"]):
            return TaskClassification(
                task_type="high_risk",
                capabilities=["security_sensitive"],
                privacy_level="sensitive",
                risk_level="high",
                reason="Detected high-risk or unsafe operation keywords.",
            )
        if _contains(text, ["password", "api key", "secret", "token", "credential"]):
            return TaskClassification(
                task_type="security_sensitive",
                capabilities=["security_sensitive"],
                privacy_level="private",
                risk_level="high",
                reason="Detected secret or credential-related wording.",
            )
        if _contains(text, ["remember", "recall", "memory", "forget", "личн", "запомни"]):
            return TaskClassification(
                task_type="memory",
                capabilities=["memory", "private_memory_task"],
                privacy_level="private",
                risk_level="medium",
                reason="Detected memory-related keywords.",
            )
        if _contains(text, ["code", "debug", "traceback", "typescript", "python", "refactor", "function", "class "]):
            return TaskClassification(
                task_type="code",
                capabilities=["code_generation", "debugging"],
                privacy_level="normal",
                risk_level="medium",
                reason="Detected code-related keywords.",
            )
        if _contains(text, ["file", "folder", "read ", "analyze document", ".py", ".json", ".md"]):
            return TaskClassification(
                task_type="file_analysis",
                capabilities=["file_analysis", "file_read"],
                privacy_level="private",
                risk_level="medium",
                reason="Detected file analysis keywords.",
            )
        if _contains(text, ["open app", "run command", "system", "device", "shell", "terminal"]):
            return TaskClassification(
                task_type="device_control",
                capabilities=["device_control"],
                privacy_level="normal",
                risk_level="high",
                reason="Detected device control keywords.",
            )
        if _contains(text, ["voice", "microphone", "speak", "transcribe"]):
            return TaskClassification(
                task_type="voice",
                capabilities=["voice"],
                privacy_level="private",
                risk_level="medium",
                reason="Detected voice-related keywords.",
            )
        if _contains(text, ["search", "research", "latest", "internet", "web"]):
            return TaskClassification(
                task_type="research",
                capabilities=["research", "external_research"],
                privacy_level="normal",
                risk_level="low",
                reason="Detected research-related keywords.",
            )
        return TaskClassification(
            task_type="chat",
            capabilities=["chat", "simple_chat"],
            reason="No specialized task keywords detected.",
        )


def _contains(text: str, needles: list[str]) -> bool:
    return any(needle in text for needle in needles)
