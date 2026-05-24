import importlib
import sys

import pytest

from apps.local_server.runtime import ServerSecurityError, validate_runtime_api_settings
from nova_core.config import AppSettings, RuntimeApiSettings


def test_non_local_host_denied_when_allow_remote_false() -> None:
    settings = AppSettings(runtime_api=RuntimeApiSettings(host="0.0.0.0", allow_remote=False))

    with pytest.raises(ServerSecurityError):
        validate_runtime_api_settings(settings)


def test_remote_access_still_denied_even_when_flag_set_in_mvp() -> None:
    settings = AppSettings(runtime_api=RuntimeApiSettings(host="0.0.0.0", allow_remote=True))

    with pytest.raises(ServerSecurityError):
        validate_runtime_api_settings(settings)


def test_localhost_configuration_validation() -> None:
    settings = AppSettings(runtime_api=RuntimeApiSettings(host="127.0.0.1", allow_remote=False))

    validate_runtime_api_settings(settings)


def test_core_imports_do_not_require_fastapi() -> None:
    import nova_core.config
    import nova_core.agents

    assert nova_core.config.AppSettings is not None
    assert nova_core.agents.AgentRuntime is not None


def test_fastapi_import_missing_does_not_break_core_imports(monkeypatch) -> None:
    original_import = __import__

    def fake_import(name, *args, **kwargs):
        if name == "fastapi" or name.startswith("fastapi."):
            raise ImportError("missing fastapi")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", fake_import)
    import nova_core.config

    assert nova_core.config.AppSettings is not None


def test_no_direct_system_or_plugin_execution_endpoint(tmp_path) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from apps.local_server.app import create_app
    from apps.local_server.runtime import build_server_runtime
    from nova_core.config import AuditSettings, IdentitySettings, MemorySettings

    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
    )
    client = TestClient(create_app(runtime=build_server_runtime(settings)))

    assert client.post("/system/open", json={}).status_code == 404
    assert client.post("/plugin/execute", json={}).status_code == 404
