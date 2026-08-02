from __future__ import annotations

from fastapi.testclient import TestClient

from armcanvas.settings import Settings


def test_health_system_info_and_openapi_contract(app_client: TestClient) -> None:
    health = app_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "armcanvas-api", "version": "0.1.0"}

    info = app_client.get("/api/v1/system/info")
    assert info.status_code == 200
    assert info.json()["mode"] == "hardware"
    assert info.json()["hardware_writes_enabled"] is True

    schema = app_client.get("/api/openapi.json").json()
    required_paths = {
        "/api/v1/system/checks",
        "/api/v1/diagnostics/platform",
        "/api/v1/diagnostics/usb",
        "/api/v1/diagnostics/bundles",
        "/api/v1/diagnostics/bundles/{bundle_id}",
        "/api/v1/jobs/{job_id}",
        "/api/v1/jobs/{job_id}/events",
        "/api/v1/jobs/{job_id}/cancel",
        "/api/v1/hardware/serial",
        "/api/v1/hardware/profiles",
        "/api/v1/hardware/profiles/{profile_id}/rename",
        "/api/v1/hardware/profiles/{profile_id}/preflight",
        "/api/v1/hardware/profiles/{profile_id}/progress",
        "/api/v1/hardware/jobs/setup-motors",
        "/api/v1/hardware/jobs/numeric-calibration",
        "/api/v1/hardware/jobs/teleoperate",
        "/api/v1/jobs/{job_id}/input",
        "/api/v1/hardware/cameras",
        "/api/v1/hardware/cameras/discovery",
        "/api/v1/hardware/cameras/probe",
        "/api/v1/hardware/cameras/{camera_id}/preview.mjpg",
        "/api/v1/capture/recipes",
        "/api/v1/capture/recipes/{recipe_id}/estimate",
        "/api/v1/capture/hugging-face/status",
        "/api/v1/capture/jobs",
        "/api/v1/datasets",
        "/api/v1/datasets/{dataset_id}",
        "/api/v1/models/{model_id}/inference-preflight",
        "/api/v1/inference/jobs",
        "/api/v1/inferences",
        "/api/v1/inferences/{inference_id}",
    }
    assert required_paths <= schema["paths"].keys()
    assert "/api/v1/jobs/mock" not in schema["paths"]
    assert "/api/v1/hardware/jobs/calibrate" not in schema["paths"]
    assert "JobRead" in schema["components"]["schemas"]


def test_default_runtime_enables_hardware_capability(monkeypatch) -> None:
    monkeypatch.delenv("ARMCANVAS_HARDWARE_WRITES_ENABLED", raising=False)

    assert Settings.from_environment().hardware_writes_enabled is True


def test_validation_errors_use_stable_chinese_protocol(app_client: TestClient) -> None:
    response = app_client.post("/api/v1/hardware/profiles", json={})

    assert response.status_code == 422
    payload = response.json()
    assert payload["code"] == "request_validation_failed"
    assert payload["message"] == "提交的信息不完整或格式不正确"
    assert payload["trace_id"]
