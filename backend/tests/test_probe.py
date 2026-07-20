from __future__ import annotations

from armcanvas.system.probe import build_doctor_report


def test_doctor_report_has_stable_chinese_structure() -> None:
    report = build_doctor_report()

    assert report["schema_version"] == 1
    assert report["checks"]
    assert {"system", "paths", "checks", "devices", "lerobot_capabilities"} <= report.keys()
    assert all("title" in check and "summary" in check for check in report["checks"])
