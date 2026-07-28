from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from armcanvas.api.main import create_app
from armcanvas.settings import Settings


def test_backend_restart_marks_active_jobs_interrupted_and_releases_locks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ARMCANVAS_DATA_HOME", str(tmp_path / "data"))
    database_url = f"sqlite+pysqlite:///{tmp_path / 'restart.db'}"
    settings = Settings(database_url=database_url, testing=True)

    first_app = create_app(settings)
    with TestClient(first_app):
        queued = first_app.state.repository.create_job(
            kind="mock_full_workflow",
            title="模拟崩溃中的任务",
            resource_keys=("mock:so101",),
            parameters={},
        )

    second_app = create_app(settings)
    with TestClient(second_app) as client:
        recovered = client.get(f"/api/v1/jobs/{queued['id']}")
        assert recovered.json()["state"] == "interrupted"
        created = second_app.state.coordinator.create_mock_job(
            title="重启后的内部测试任务",
            step_delay_ms=25,
        )
        assert created["kind"] == "mock_full_workflow"
