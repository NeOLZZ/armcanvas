from __future__ import annotations

from fastapi.testclient import TestClient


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


def test_real_hardware_jobs_are_blocked_in_default_read_only_mode(app_client: TestClient) -> None:
    profile = _profile(app_client)
    response = app_client.post(
        "/api/v1/hardware/jobs/calibrate",
        json={"profile_id": profile["id"], "role": "leader", "confirm_safety": True},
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
