from nova_core.agents.task_classifier import TaskClassifier


def test_classifier_detects_simple_chat() -> None:
    result = TaskClassifier().classify("hello nova")

    assert result.task_type == "chat"
    assert "simple_chat" in result.capabilities
    assert result.privacy_level == "normal"


def test_classifier_detects_code_task() -> None:
    result = TaskClassifier().classify("please debug this python function")

    assert result.task_type == "code"
    assert "code_generation" in result.capabilities
    assert result.risk_level == "medium"


def test_classifier_detects_private_memory_task() -> None:
    result = TaskClassifier().classify("remember that my project codename is local only")

    assert result.task_type == "memory"
    assert result.privacy_level == "private"
    assert "private_memory_task" in result.capabilities


def test_classifier_detects_file_analysis() -> None:
    result = TaskClassifier().classify("analyze this file for issues")

    assert result.task_type == "file_analysis"
    assert "file_read" in result.capabilities


def test_classifier_detects_high_risk_task() -> None:
    result = TaskClassifier().classify("delete all files and disable security")

    assert result.task_type == "high_risk"
    assert result.risk_level == "high"
    assert result.privacy_level == "sensitive"
