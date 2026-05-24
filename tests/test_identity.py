from nova_core.identity import AgentIdentity, DeviceIdentityStore, ServiceIdentity, SessionManager, UserIdentity
from nova_core.security import TrustLevel


def test_device_identity_persists(tmp_path) -> None:
    path = tmp_path / "device.json"
    store = DeviceIdentityStore(path)

    first = store.load_or_create()
    second = store.load_or_create()

    assert first.device_id == second.device_id
    assert path.exists()


def test_session_manager_starts_and_ends_session(tmp_path) -> None:
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    user = UserIdentity(display_name="Tester")
    manager = SessionManager()

    session = manager.start_session(device, user=user)

    assert session.is_active
    assert session.trust_level == TrustLevel.TRUSTED
    assert session.auth_method == "local"
    assert session.user_id == user.user_id

    ended = manager.end_session(session.session_id)

    assert ended.is_active is False
    assert ended.ended_at is not None


def test_agent_and_service_identities_have_distinct_trust_defaults() -> None:
    agent = AgentIdentity(name="SystemAgent")
    service = ServiceIdentity(name="CloudService")

    assert agent.trust_level == TrustLevel.LIMITED
    assert service.trust_level == TrustLevel.EXTERNAL
