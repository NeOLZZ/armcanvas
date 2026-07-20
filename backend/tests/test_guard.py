from __future__ import annotations

from importlib.machinery import ModuleSpec
from pathlib import Path

import pytest

from armcanvas.compat import guard


def test_absent_lerobot_is_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(guard.importlib.util, "find_spec", lambda _name: None)

    result = guard.inspect_lerobot_installation((Path("/blocked"),))

    assert result.installed is False
    assert result.safe is True


def test_refuses_import_from_forbidden_checkout(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forbidden = tmp_path / "legacy-checkout"
    origin = forbidden / "src" / "lerobot" / "__init__.py"
    origin.parent.mkdir(parents=True)
    origin.touch()
    spec = ModuleSpec("lerobot", loader=None, origin=str(origin))
    monkeypatch.setattr(guard.importlib.util, "find_spec", lambda _name: spec)
    monkeypatch.setattr(guard, "_editable_source", lambda: forbidden)
    monkeypatch.setattr(guard.importlib.metadata, "version", lambda _name: "0.6.0")

    result = guard.inspect_lerobot_installation((forbidden,))

    assert result.installed is True
    assert result.safe is False
    with pytest.raises(guard.UnsafeLeRobotInstallationError, match="拒绝使用"):
        guard.assert_safe_lerobot_installation((forbidden,))


def test_accepts_distribution_outside_forbidden_root(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forbidden = tmp_path / "legacy-checkout"
    origin = tmp_path / "environment" / "site-packages" / "lerobot" / "__init__.py"
    origin.parent.mkdir(parents=True)
    origin.touch()
    spec = ModuleSpec("lerobot", loader=None, origin=str(origin))
    monkeypatch.setattr(guard.importlib.util, "find_spec", lambda _name: spec)
    monkeypatch.setattr(guard, "_editable_source", lambda: None)
    monkeypatch.setattr(guard.importlib.metadata, "version", lambda _name: "0.6.0")

    result = guard.assert_safe_lerobot_installation((forbidden,))

    assert result.safe is True
    assert result.origin == origin.resolve()
