import pytest

from nova_core.memory import (
    MemoryGovernance,
    MemoryGovernanceError,
    MemoryItem,
    MemorySensitivity,
    MemoryType,
)


def make_item(content: str = "hello", sensitivity: MemorySensitivity = MemorySensitivity.PRIVATE):
    return MemoryItem(type=MemoryType.NOTE, sensitivity=sensitivity, content=content)


def test_empty_content_rejected() -> None:
    governance = MemoryGovernance()

    with pytest.raises(MemoryGovernanceError):
        governance.validate_for_write(make_item(" "))


def test_too_long_content_rejected() -> None:
    governance = MemoryGovernance(max_item_length=3)

    with pytest.raises(MemoryGovernanceError):
        governance.validate_for_write(make_item("abcd"))


def test_sensitive_and_critical_require_confirmation() -> None:
    governance = MemoryGovernance(require_confirmation_for_sensitive=True)

    assert governance.requires_confirmation(make_item(sensitivity=MemorySensitivity.SENSITIVE))
    assert governance.requires_confirmation(make_item(sensitivity=MemorySensitivity.CRITICAL))


def test_system_memory_rejected_without_special_flag() -> None:
    governance = MemoryGovernance()
    item = MemoryItem(
        type=MemoryType.SYSTEM,
        sensitivity=MemorySensitivity.INTERNAL,
        content="system fact",
    )

    with pytest.raises(MemoryGovernanceError):
        governance.validate_for_write(item)

    governance.validate_for_write(item, allow_system_write=True)


def test_sensitive_memory_not_shared_with_cloud() -> None:
    governance = MemoryGovernance()

    assert not governance.can_share_with_cloud(make_item(sensitivity=MemorySensitivity.SENSITIVE))
    assert not governance.can_share_with_cloud(make_item(sensitivity=MemorySensitivity.CRITICAL))
    assert not governance.can_share_with_cloud(make_item(sensitivity=MemorySensitivity.PRIVATE))
    assert governance.can_share_with_cloud(make_item(sensitivity=MemorySensitivity.INTERNAL))
