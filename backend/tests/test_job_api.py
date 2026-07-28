from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from armcanvas.domain.jobs import ResourceBusyError

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def _create_mock(client: TestClient, *, title: str = "测试完整流程", step_delay_ms: int = 25):
    return client.app.state.coordinator.create_mock_job(
        title=title,
        step_delay_ms=step_delay_ms,
    )


def _wait_for_terminal(client: TestClient, job_id: str, timeout_s: float = 5) -> dict[str, object]:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        payload = client.get(f"/api/v1/jobs/{job_id}").json()
        if payload["state"] in TERMINAL:
            return payload
        time.sleep(0.03)
    raise AssertionError("任务未在预期时间内结束")


def test_mock_job_persists_events_logs_and_releases_lock(app_client: TestClient) -> None:
    job = _create_mock(app_client)

    with pytest.raises(ResourceBusyError):
        _create_mock(app_client)

    finished = _wait_for_terminal(app_client, job["id"])
    assert finished["state"] == "succeeded"
    assert finished["progress"] == 100

    events = app_client.get(f"/api/v1/jobs/{job['id']}/events").json()["items"]
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert any(event["payload"].get("step") == "train" for event in events)
    assert Path(finished["log_path"]).read_text(encoding="utf-8").count("\n") == len(events)

    next_job = _create_mock(app_client)
    _wait_for_terminal(app_client, next_job["id"])


def test_mock_job_can_be_cancelled(app_client: TestClient) -> None:
    created = _create_mock(app_client, step_delay_ms=150)
    response = app_client.post(f"/api/v1/jobs/{created['id']}/cancel")

    assert response.status_code == 200
    finished = _wait_for_terminal(app_client, created["id"])
    assert finished["state"] == "cancelled"
    events = app_client.get(f"/api/v1/jobs/{created['id']}/events").json()["items"]
    assert any(event["kind"] == "cancel_requested" for event in events)


def test_websocket_stream_supports_sequence_reconnect(app_client: TestClient) -> None:
    job = _create_mock(app_client, step_delay_ms=50)
    with app_client.websocket_connect(f"/api/v1/jobs/{job['id']}/stream?after=0") as socket:
        first = socket.receive_json()
        assert first["type"] in {"events", "snapshot"}

    rest = app_client.get(f"/api/v1/jobs/{job['id']}/events?after=1").json()
    assert all(item["sequence"] > 1 for item in rest["items"])
    _wait_for_terminal(app_client, job["id"])
