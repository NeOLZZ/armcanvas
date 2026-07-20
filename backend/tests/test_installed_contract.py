from __future__ import annotations

import importlib.metadata
import json
import sys

import pytest

from armcanvas.compat.guard import inspect_lerobot_installation
from armcanvas.compat.probe import LeRobotCapabilityProbe


def test_installed_lerobot_matches_phase0_contract() -> None:
    installation = inspect_lerobot_installation()
    if not installation.installed:
        pytest.skip("轻量开发环境未安装 LeRobot")

    report = LeRobotCapabilityProbe().run()

    assert report.safe_source is True
    assert report.compatible is True
    required = {"find_port", "find_cameras", "calibrate", "teleoperate", "record", "replay", "train"}
    available = {item.code for item in report.capabilities if item.available}
    assert required <= available

    assert sys.version_info[:2] == (3, 12)
    expected_versions = {
        "lerobot": "0.6.0",
        "torch": "2.11.0",
        "torchvision": "0.26.0",
    }
    assert {
        name: importlib.metadata.version(name) for name in expected_versions
    } == expected_versions

    direct_url = importlib.metadata.distribution("lerobot").read_text("direct_url.json")
    assert direct_url is not None
    provenance = json.loads(direct_url)
    assert provenance["url"] == "https://github.com/huggingface/lerobot.git"
    assert provenance["vcs_info"]["commit_id"] == "30da8e687a6dfc617fcd94afc367ac7071c376ce"
