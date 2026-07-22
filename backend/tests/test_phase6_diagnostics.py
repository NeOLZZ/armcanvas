from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from armcanvas.api.schemas import CameraConfigCreate
from armcanvas.paths import AppPaths
from armcanvas.system.diagnostic_bundle import DiagnosticBundleService
from armcanvas.system.platform import usb_report


def test_realsense_uses_stable_serial_resource() -> None:
    config = CameraConfigCreate(
        profile_id="profile",
        name="front",
        backend="realsense",
        path="realsense:123456",
        device_id="123456",
        use_depth=True,
    )
    assert config.device_id == "123456"
    assert config.use_depth is True


def test_orbbec_depth_is_explicitly_rejected() -> None:
    with pytest.raises(ValidationError, match="Orbbec"):
        CameraConfigCreate(
            profile_id="profile",
            name="front",
            backend="orbbec",
            path="/dev/video0",
            use_depth=True,
        )


def test_usb_report_warns_for_high_bandwidth_and_small_usbfs() -> None:
    report = usb_report(
        [
            {
                "id": "camera",
                "name": "depth",
                "backend": "realsense",
                "width": 1920,
                "height": 1080,
                "fps": 60,
                "use_depth": True,
            }
        ]
    )
    assert report["estimated_total_mbps"] > 0
    assert report["estimate_note"]


def test_diagnostic_bundle_redacts_secrets_and_excludes_database(tmp_path: Path) -> None:
    paths = AppPaths(
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        config=tmp_path / "config",
        logs=tmp_path / "data/logs",
        outputs=tmp_path / "data/outputs",
    )
    paths.ensure()
    log = paths.logs / "jobs/job.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("Authorization: Bearer hf_12345678901234567890\n", encoding="utf-8")
    result = DiagnosticBundleService(paths).create(
        reports={"doctor": {"token": "hf_12345678901234567890", "safe": True}},
        jobs=[{"id": "job", "log_path": str(log), "parameters": {"password": "secret"}}],
    )
    archive_path = paths.diagnostics / str(result["filename"])
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        content = "\n".join(archive.read(name).decode("utf-8", errors="replace") for name in names)
    assert "hf_12345678901234567890" not in content
    assert "secret" not in content
    assert not any(name.endswith(".db") for name in names)
    assert json.loads(zipfile.ZipFile(archive_path).read("reports/doctor.json"))["token"] == "[REDACTED]"
