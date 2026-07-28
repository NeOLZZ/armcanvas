from __future__ import annotations

from fastapi.testclient import TestClient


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


def test_serial_discovery_is_read_only_and_structured(app_client: TestClient) -> None:
    response = app_client.get("/api/v1/hardware/serial")
    assert response.status_code == 200
    assert response.json()["permission_group"] == "dialout"
    assert isinstance(response.json()["items"], list)
