from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from armcanvas.adapters.so101 import HardwarePreflightError
from armcanvas.api.routes import _require_calibration_prerequisite
from armcanvas.jobs.runner import _RunningJob


def _profile(client: TestClient) -> dict[str, object]:
    return client.post(
        "/api/v1/hardware/profiles",
        json={
            "name": "测试 SO-101",
            "model": "so101",
            "kit_variant": "pro",
            "leader_port": "/dev/ttyACM0",
            "follower_port": "/dev/ttyACM1",
            "leader_voltage": 5,
            "follower_voltage": 12,
            "safety_confirmations": {
                "workspace_clear": True,
                "power_wiring_checked": True,
                "voltage_checked": True,
                "emergency_stop_ready": True,
            },
        },
    ).json()


def _write_calibration(
    client: TestClient, profile_id: str, role: str = "leader"
) -> Path:
    store = client.app.state.calibration_store
    path = store.path_for(profile_id, role)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        motor: {
            "id": index,
            "drive_mode": 0,
            "homing_offset": 0,
            "range_min": 0 if motor == "wrist_roll" else 500,
            "range_max": 4095 if motor == "wrist_roll" else 3500,
        }
        for index, motor in enumerate(
            (
                "shoulder_pan",
                "shoulder_lift",
                "elbow_flex",
                "wrist_flex",
                "wrist_roll",
                "gripper",
            ),
            start=1,
        )
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_motor_setup_still_requires_page_confirmation(app_client: TestClient) -> None:
    profile = _profile(app_client)
    response = app_client.post(
        "/api/v1/hardware/jobs/setup-motors",
        json={"profile_id": profile["id"], "role": "leader", "confirm_safety": False},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "hardware_writes_disabled"


def test_numeric_calibration_also_requires_page_confirmation(
    app_client: TestClient,
) -> None:
    profile = _profile(app_client)
    response = app_client.post(
        "/api/v1/hardware/jobs/numeric-calibration",
        json={
            "profile_id": profile["id"],
            "role": "leader",
            "confirm_safety": False,
            "confirm_motors_initialized": True,
        },
    )

    assert response.status_code == 409
    assert response.json()["code"] == "hardware_writes_disabled"


def test_camera_configuration_persists_without_opening_device(app_client: TestClient) -> None:
    profile = _profile(app_client)
    created = app_client.post(
        "/api/v1/hardware/cameras",
        json={
            "profile_id": profile["id"],
            "name": "前视相机",
            "path": "/dev/video0",
            "width": 640,
            "height": 480,
            "fps": 30,
            "fourcc": "MJPG",
            "rotation": 0,
        },
    )
    assert created.status_code == 201

    listed = app_client.get(f"/api/v1/hardware/cameras?profile_id={profile['id']}").json()["items"]
    assert len(listed) == 1
    assert listed[0]["path"] == "/dev/video0"


def test_hardware_progress_has_five_explicit_checkpoints(app_client: TestClient) -> None:
    profile = _profile(app_client)
    progress = app_client.get(f"/api/v1/hardware/profiles/{profile['id']}/progress").json()

    assert len(progress["checkpoints"]) == 5
    assert not any(item["completed"] for item in progress["checkpoints"])


def test_numeric_calibration_counts_as_the_role_calibration_checkpoint(
    app_client: TestClient,
) -> None:
    profile = _profile(app_client)
    repository = app_client.app.state.repository
    job = repository.create_job(
        kind="so101_numeric_calibrate",
        title="Leader 数值辅助校准",
        resource_keys=("serial:/dev/ttyACM0",),
        parameters={
            "profile_id": profile["id"],
            "role": "leader",
            "hardware_access": True,
            "interactive": True,
        },
    )
    repository.transition(job["id"], "preparing", message="准备")
    repository.transition(job["id"], "running", message="运行")
    repository.transition(job["id"], "finalizing", message="收尾")
    repository.transition(job["id"], "succeeded", message="完成", progress=100)
    repository.release_resources(job["id"])
    _write_calibration(app_client, str(profile["id"]))

    retry = repository.create_job(
        kind="so101_numeric_calibrate",
        title="Leader 数值辅助校准重试",
        resource_keys=("serial:/dev/ttyACM0",),
        parameters={
            "profile_id": profile["id"],
            "role": "leader",
            "hardware_access": True,
            "interactive": True,
        },
    )
    repository.transition(retry["id"], "preparing", message="准备")
    repository.transition(retry["id"], "running", message="运行")
    repository.transition(retry["id"], "failed", message="重试失败")
    repository.release_resources(retry["id"])

    progress = app_client.get(f"/api/v1/hardware/profiles/{profile['id']}/progress").json()
    leader = next(
        item
        for item in progress["checkpoints"]
        if item["operation"] == "calibrate" and item["role"] == "leader"
    )

    assert leader["completed"] is True
    assert leader["calibration_file"]["role"] == "leader"
    assert leader["latest_job"]["state"] == "failed"


def test_numeric_calibration_reference_and_endpoint_commands_reach_worker(
    app_client: TestClient,
) -> None:
    repository = app_client.app.state.repository
    coordinator = app_client.app.state.coordinator
    job = repository.create_job(
        kind="so101_numeric_calibrate",
        title="Leader 数值辅助校准",
        resource_keys=("serial:/dev/ttyACM0",),
        parameters={"hardware_access": True, "interactive": True},
    )
    repository.transition(job["id"], "preparing", message="准备")

    class FakeProcess:
        sent: list[str] = []

        def send_input(self, value: str) -> None:
            self.sent.append(value)

    process = FakeProcess()
    coordinator._jobs[job["id"]] = _RunningJob(
        thread=threading.Thread(),
        cancel_event=threading.Event(),
        process=process,
    )
    try:
        reference_response = app_client.post(
            f"/api/v1/jobs/{job['id']}/numeric-calibration",
            json={"action": "capture_reference"},
        )
        response = app_client.post(
            f"/api/v1/jobs/{job['id']}/numeric-calibration",
            json={
                "action": "capture_endpoint",
                "motor": "shoulder_pan",
                "endpoint": "a",
            },
        )
    finally:
        coordinator._jobs.pop(job["id"], None)

    assert reference_response.status_code == 200
    assert response.status_code == 200
    assert json.loads(process.sent[0]) == {
        "action": "capture_reference",
        "confirm_motion": False,
    }
    assert json.loads(process.sent[1]) == {
        "action": "capture_endpoint",
        "confirm_motion": False,
        "endpoint": "a",
        "motor": "shoulder_pan",
    }


def test_numeric_calibration_live_positions_are_not_persisted_as_job_events(
    app_client: TestClient,
) -> None:
    repository = app_client.app.state.repository
    coordinator = app_client.app.state.coordinator
    job = repository.create_job(
        kind="so101_numeric_calibrate",
        title="Leader 数值辅助校准",
        resource_keys=("serial:/dev/ttyACM0",),
        parameters={"hardware_access": True, "interactive": True},
    )
    repository.transition(job["id"], "preparing", message="准备")
    repository.transition(job["id"], "running", message="运行")
    event_count = len(repository.list_events(job["id"]))
    marker = "__ARMCANVAS_NUMERIC_CALIBRATION_LIVE__"
    coordinator._record_numeric_calibration_live(
        str(job["id"]),
        marker
        + json.dumps(
            {
                "sequence": 4,
                "sampled_at_ms": 1_785_250_000_000,
                "positions": {
                    "shoulder_pan": 1000,
                    "shoulder_lift": 1100,
                    "elbow_flex": 1200,
                    "wrist_flex": 1300,
                    "wrist_roll": 1400,
                    "gripper": 1500,
                },
            }
        ),
    )

    response = app_client.get(
        f"/api/v1/jobs/{job['id']}/numeric-calibration/live"
    )

    repository.release_resources(job["id"])
    assert response.status_code == 200
    assert response.json()["available"] is True
    assert response.json()["sequence"] == 4
    assert response.json()["positions"]["wrist_roll"] == 1400
    assert len(repository.list_events(job["id"])) == event_count


def test_existing_initialized_arm_can_skip_armcanvas_motor_setup() -> None:
    class EmptyJobRepository:
        def list_jobs(self, *, limit: int):
            assert limit == 200
            return []

    repository = EmptyJobRepository()
    with pytest.raises(HardwarePreflightError, match="尚未完成舵机 ID 初始化"):
        _require_calibration_prerequisite(
            repository,
            profile_id="profile-id",
            role="leader",
            confirm_motors_initialized=False,
        )

    _require_calibration_prerequisite(
        repository,
        profile_id="profile-id",
        role="leader",
        confirm_motors_initialized=True,
    )
