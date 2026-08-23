from nova_core.memory import MemoryItem, MemoryPolicy


def test_memory_policy_allows_normal_local_read() -> None:
    policy = MemoryPolicy()
    item = MemoryItem(content="hello", privacy_level="internal")

    assert policy.can_read(item) is True


def test_memory_policy_blocks_private_memory_from_cloud() -> None:
    policy = MemoryPolicy()
    item = MemoryItem(content="secret", privacy_level="private")

    assert policy.can_send_to_cloud(item) is False


def test_memory_policy_allows_private_cloud_only_with_explicit_permission() -> None:
    policy = MemoryPolicy(allow_cloud_memory_context=True)
    item = MemoryItem(content="private", privacy_level="private")

    assert policy.can_send_to_cloud(item, context={"explicit_cloud_memory_permission": True}) is True


def test_memory_policy_blocks_sensitive_memory_from_cloud() -> None:
    policy = MemoryPolicy(allow_cloud_memory_context=True)
    item = MemoryItem(content="secret", privacy_level="sensitive")

    assert policy.can_send_to_cloud(item, context={"explicit_cloud_memory_permission": True}) is False
    assert policy.can_send_to_cloud(item) is False
