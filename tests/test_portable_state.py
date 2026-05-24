from nova_core.config import AppSettings
from nova_core.state import STATE_CATEGORIES, apply_portable_state_defaults, build_portable_state


def test_nova_home_creation_and_structure(tmp_path) -> None:
    settings = AppSettings(nova_home=tmp_path / ".nova")

    state = build_portable_state(settings)

    assert state.nova_home.exists()
    for category in STATE_CATEGORIES:
        assert (state.nova_home / category).is_dir()


def test_portable_state_defaults_point_outside_repo(tmp_path) -> None:
    settings = AppSettings(nova_home=tmp_path / ".nova")
    state = build_portable_state(settings)
    updated = apply_portable_state_defaults(settings, state)

    assert updated.memory.storage_path == state.nova_home / "memory" / "memory.json"
    assert updated.audit.log_path == state.nova_home / "audit" / "audit.jsonl"
    assert updated.identity.device_id_path == state.nova_home / "config" / "device_identity.json"
    assert updated.tools.allowed_directories == [state.nova_home / "workspace"]


def test_portable_state_status(tmp_path) -> None:
    settings = AppSettings(nova_home=tmp_path / ".nova")
    state = build_portable_state(settings)

    status = state.status()

    assert status["nova_home"] == str(state.nova_home)
    assert status["portable_state_enabled"] is True
    assert status["state_categories"] == list(STATE_CATEGORIES)
