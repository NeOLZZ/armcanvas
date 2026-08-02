from __future__ import annotations

from fastapi.testclient import TestClient

from armcanvas.persistence.models import HardwareProfileModel


def _payload(**overrides):
    payload = {
        "name": "我的 SO-101",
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
    }
    payload.update(overrides)
    return payload


def test_profile_requires_distinct_ports_and_all_safety_confirmations(app_client: TestClient) -> None:
    same_port = app_client.post(
        "/api/v1/hardware/profiles",
        json=_payload(follower_port="/dev/ttyACM0"),
    )
    assert same_port.status_code == 409
    assert same_port.json()["code"] == "unsafe_hardware_profile"

    unsafe = _payload()
    unsafe["safety_confirmations"]["emergency_stop_ready"] = False
    response = app_client.post("/api/v1/hardware/profiles", json=unsafe)
    assert response.status_code == 409

    unsupported_version = app_client.post(
        "/api/v1/hardware/profiles",
        json=_payload(kit_variant="standard"),
    )
    assert unsupported_version.status_code == 422
    assert unsupported_version.json()["code"] == "request_validation_failed"


def test_profile_persists_and_preflight_reports_live_status(app_client: TestClient) -> None:
    created = app_client.post("/api/v1/hardware/profiles", json=_payload())
    assert created.status_code == 201
    profile = created.json()

    listed = app_client.get("/api/v1/hardware/profiles").json()["items"]
    assert [item["id"] for item in listed] == [profile["id"]]

    preflight = app_client.get(f"/api/v1/hardware/profiles/{profile['id']}/preflight")
    assert preflight.status_code == 200
    assert preflight.json()["hardware_writes_enabled"] is True
    assert preflight.json()["resolved_ports"] == {
        "leader": "/dev/ttyACM0",
        "follower": "/dev/ttyACM1",
    }
    assert isinstance(preflight.json()["blockers"], list)
    assert isinstance(preflight.json()["warnings"], list)


def test_same_usb_serial_pair_reuses_existing_profile(app_client: TestClient) -> None:
    first = app_client.post(
        "/api/v1/hardware/profiles",
        json=_payload(
            leader_serial_number="leader-serial",
            follower_serial_number="follower-serial",
        ),
    ).json()
    second = app_client.post(
        "/api/v1/hardware/profiles",
        json=_payload(
            name="重新识别后的名称",
            leader_port="/dev/ttyACM2",
            follower_port="/dev/ttyACM3",
            leader_serial_number="leader-serial",
            follower_serial_number="follower-serial",
        ),
    ).json()

    assert second["id"] == first["id"]
    assert second["reused"] is True
    assert second["leader_port"] == "/dev/ttyACM2"
    assert len(app_client.get("/api/v1/hardware/profiles").json()["items"]) == 1


def test_legacy_duplicate_profiles_are_hidden_and_renamed_together(app_client: TestClient) -> None:
    first = app_client.post(
        "/api/v1/hardware/profiles",
        json=_payload(
            leader_serial_number="leader-serial",
            follower_serial_number="follower-serial",
        ),
    ).json()
    camera = app_client.post(
        "/api/v1/hardware/cameras",
        json={
            "profile_id": first["id"],
            "name": "旧配置相机",
            "path": "/dev/video0",
            "width": 640,
            "height": 480,
            "fps": 30,
            "rotation": 0,
        },
    ).json()
    repository = app_client.app.state.hardware_repository
    second = repository.create(
        **_payload(
            leader_serial_number="another-leader",
            follower_serial_number="another-follower",
        )
    )
    with repository.database.sessions.begin() as session:
        model = session.get(HardwareProfileModel, second["id"])
        assert model is not None
        model.leader_serial_number = "leader-serial"
        model.follower_serial_number = "follower-serial"

    listed = app_client.get("/api/v1/hardware/profiles").json()["items"]
    assert len(listed) == 1
    assert set(listed[0]["equivalent_profile_ids"]) == {first["id"], second["id"]}
    visible_id = listed[0]["id"]
    visible_cameras = app_client.get(
        f"/api/v1/hardware/cameras?profile_id={visible_id}"
    ).json()["items"]
    assert [item["id"] for item in visible_cameras] == [camera["id"]]

    recipe = app_client.post(
        "/api/v1/capture/recipes",
        json={
            "name": "兼容旧配置的采集",
            "profile_id": visible_id,
            "repo_id": "tester/equivalent-profile",
            "task": "移动方块",
            "episode_count": 2,
            "episode_duration_s": 10,
            "reset_duration_s": 5,
            "fps": 30,
            "camera_ids": [camera["id"]],
            "push_to_hub": False,
            "hub_private": True,
        },
    )
    assert recipe.status_code == 201
    assert len(
        app_client.get(f"/api/v1/capture/recipes?profile_id={visible_id}").json()["items"]
    ) == 1

    renamed = app_client.post(
        f"/api/v1/hardware/profiles/{visible_id}/rename",
        json={"name": "桌面抓取双臂"},
    )
    assert renamed.status_code == 200
    assert {item["name"] for item in repository.equivalent_profiles(first["id"])} == {
        "桌面抓取双臂"
    }


def test_serial_discovery_is_read_only_and_structured(app_client: TestClient) -> None:
    response = app_client.get("/api/v1/hardware/serial")
    assert response.status_code == 200
    assert response.json()["permission_group"] == "dialout"
    assert isinstance(response.json()["items"], list)
