"""Rule-based deterministic task planning for NOVA Core."""

from __future__ import annotations

from typing import Any

from nova_core.agents.task_classifier import TaskClassification, TaskClassifier
from nova_core.tasks.graph import TaskGraph, TaskNode


class TaskPlanner:
    """Build deterministic task graphs from user requests without LLM planning."""

    def __init__(self, classifier: TaskClassifier | None = None) -> None:
        self.classifier = classifier or TaskClassifier()

    def plan(self, request: str, classification: TaskClassification | None = None) -> TaskGraph:
        classification = classification or self.classifier.classify(request)
        planner_name, steps = self._steps_for(request, classification)
        graph = TaskGraph(
            original_request=request,
            nodes=[self._node(step, classification) for step in steps],
            metadata={
                "classification": _dump_classification(classification),
                "planner": planner_name,
                "deterministic": True,
                "llm_planning": False,
            },
        )
        graph.validate()
        return graph

    def _steps_for(self, request: str, classification: TaskClassification) -> tuple[str, list[dict[str, Any]]]:
        text = request.strip().lower()
        task_type = getattr(classification, "task_type", None) or self._keyword_task_type(text)

        if self._is_security_sensitive(text, task_type):
            return "security_sensitive", [
                self._step("classify_risk", "Classify the security risk of the requested action.", "security", "security_sensitive"),
                self._step("check_permissions", "Check local permissions before any sensitive action.", "security", "permission_check", ["classify_risk"]),
                self._step(
                    "require_confirmation_or_deny",
                    "Require explicit confirmation or deny the unsafe request.",
                    "security",
                    "security_sensitive",
                    ["check_permissions"],
                ),
                self._step(
                    "generate_security_response",
                    "Generate a safe security-aware response.",
                    "security_response",
                    "chat",
                    ["require_confirmation_or_deny"],
                ),
            ]
        if self._is_finance(text, task_type):
            return "expense_analysis", [
                self._step("load_data", "Load the requested finance or expense data.", "finance", "file_read"),
                self._step("normalize_data", "Normalize rows, dates, amounts, and merchant labels.", "finance", "analysis", ["load_data"]),
                self._step(
                    "categorize_expenses",
                    "Categorize expenses into deterministic spending groups.",
                    "finance",
                    "analysis",
                    ["normalize_data"],
                ),
                self._step("detect_anomalies", "Detect unusual or risky expense patterns.", "finance", "analysis", ["categorize_expenses"]),
                self._step("generate_report", "Generate the final expense analysis report.", "report", "report_generation", ["detect_anomalies"]),
            ]
        if task_type == "memory" or self._contains(text, ["remember", "recall", "memory", "forget", "запомни", "вспомни"]):
            return "memory", [
                self._step("check_memory_policy", "Check memory governance policy for the request.", "memory", "memory"),
                self._step("retrieve_memory", "Retrieve relevant local memories when allowed.", "memory", "memory", ["check_memory_policy"]),
                self._step("update_or_answer", "Update memory or answer from retrieved memory.", "memory", "memory", ["retrieve_memory"]),
            ]
        if task_type == "device_control" or self._contains(text, ["open app", "run command", "system", "device", "shell", "terminal"]):
            return "device_control", [
                self._step("check_permissions", "Check device-control permissions.", "device_control", "device_control"),
                self._step("evaluate_risk", "Evaluate local execution risk.", "device_control", "security_sensitive", ["check_permissions"]),
                self._step("execute_action", "Execute the allowed local action.", "device_control", "device_control", ["evaluate_risk"]),
                self._step("report_result", "Report the action result to the user.", "device_control", "chat", ["execute_action"]),
            ]
        if task_type == "file_analysis" or self._contains(text, ["file", "document", ".pdf", ".docx", ".xlsx", ".csv", ".json", ".md"]):
            return "file_analysis", [
                self._step("load_file", "Load the requested file or document.", "file_analysis", "file_read"),
                self._step("parse_content", "Parse file content into structured local context.", "file_analysis", "file_analysis", ["load_file"]),
                self._step("analyze_content", "Analyze parsed content.", "analysis", "analysis", ["parse_content"]),
                self._step("generate_summary", "Generate a concise summary.", "summary", "summarization", ["analyze_content"]),
            ]
        if task_type == "code" or self._contains(text, ["code", "debug", "traceback", "python", "typescript", "refactor", "function", "class "]):
            return "code", [
                self._step("analyze_request", "Analyze the code or debugging request.", "code", "code_generation"),
                self._step("inspect_context", "Inspect available code context.", "code", "debugging", ["analyze_request"]),
                self._step("propose_solution", "Propose a deterministic solution path.", "code", "code_generation", ["inspect_context"]),
                self._step("generate_response", "Generate the response or implementation notes.", "code", "chat", ["propose_solution"]),
            ]
        if task_type in {"chat", "voice"}:
            return "simple_chat", [self._step("respond", "Respond to the user request.", task_type, "chat")]
        return "unknown", [self._step("clarify_or_route_general", "Clarify the request or route to a general response.", "unknown", "chat")]

    def _node(self, step: dict[str, Any], classification: TaskClassification) -> TaskNode:
        return TaskNode(
            id=step["id"],
            name=step["name"],
            description=step["description"],
            task_type=step["task_type"],
            required_capability=step["required_capability"],
            agent_name=step["agent_name"],
            dependencies=step["dependencies"],
            risk_level=getattr(classification, "risk_level", "low"),
            privacy_level=getattr(classification, "privacy_level", "normal"),
            capabilities=[step["required_capability"]] if step["required_capability"] else [],
            output_key=step["id"],
        )

    def _step(
        self,
        node_id: str,
        description: str,
        task_type: str,
        required_capability: str | None,
        dependencies: list[str] | None = None,
    ) -> dict[str, Any]:
        return {
            "id": node_id,
            "name": node_id.replace("_", " ").title(),
            "description": description,
            "task_type": task_type,
            "required_capability": required_capability,
            "agent_name": self._agent_for(task_type),
            "dependencies": dependencies or [],
        }

    def _keyword_task_type(self, text: str) -> str:
        return self.classifier.classify(text).task_type

    def _agent_for(self, task_type: str) -> str:
        if task_type == "code":
            return "coder_agent"
        if task_type == "file_analysis":
            return "file_agent"
        if task_type == "memory":
            return "memory_agent"
        if task_type in {"security", "security_response"}:
            return "security_agent"
        if task_type == "device_control":
            return "system_agent"
        return "general_agent"

    def _is_finance(self, text: str, task_type: str) -> bool:
        return task_type in {"finance", "expense_analysis"} or (
            self._contains(text, ["expense", "expenses", "spend", "spending", "cost", "costs", "finance", "budget", "расход", "затрат"])
            and self._contains(text, ["report", "summary", "analyze", "analysis", "отчет", "отчёт", "сводк"])
        )

    def _is_security_sensitive(self, text: str, task_type: str) -> bool:
        return task_type in {"high_risk", "security_sensitive"} or self._contains(
            text,
            ["password", "api key", "secret", "token", "credential", "delete all", "format disk", "disable security"],
        )

    def _contains(self, text: str, needles: list[str]) -> bool:
        return any(needle in text for needle in needles)


def _dump_classification(classification: TaskClassification) -> dict:
    if hasattr(classification, "model_dump"):
        return classification.model_dump()
    return {
        "task_type": getattr(classification, "task_type", "unknown"),
        "capabilities": getattr(classification, "capabilities", []),
        "privacy_level": getattr(classification, "privacy_level", "normal"),
        "risk_level": getattr(classification, "risk_level", "low"),
    }
