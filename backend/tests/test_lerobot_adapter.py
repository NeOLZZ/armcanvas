from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from armcanvas.adapters import lerobot as module
from armcanvas.adapters.lerobot import LeRobotAdapter, UnsupportedOperationError


def test_command_builder_uses_allowlist_and_preserves_argument_boundaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(module.shutil, "which", lambda _command: "/opt/armcanvas/bin/lerobot-train")
    monkeypatch.setattr(
        module,
        "assert_safe_lerobot_installation",
        lambda: SimpleNamespace(installed=True, version="0.6.0"),
    )

    command = LeRobotAdapter().build_command("train", ("--steps=2", "value;not-a-shell-command"))

    assert command == (
        str(Path("/opt/armcanvas/bin/lerobot-train")),
        "--steps=2",
        "value;not-a-shell-command",
    )


def test_command_builder_rejects_unknown_operation() -> None:
    with pytest.raises(UnsupportedOperationError):
        LeRobotAdapter().build_command("arbitrary-shell")


def test_command_builder_rejects_nul(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module.shutil, "which", lambda _command: "/bin/true")
    with pytest.raises(ValueError, match="NUL"):
        LeRobotAdapter().build_command("train", ("bad\x00value",))
