from __future__ import annotations

from pathlib import Path

from armcanvas.paths import AppPaths, isolated_subprocess_environment


def test_isolated_environment_owns_all_runtime_paths(
    monkeypatch,
    tmp_path: Path,
) -> None:
    paths = AppPaths(
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        config=tmp_path / "config",
        logs=tmp_path / "data/logs",
        outputs=tmp_path / "data/outputs",
    )
    monkeypatch.setenv("PYTHONPATH", "/some/legacy/path")

    env = isolated_subprocess_environment(paths)

    assert env["HF_HOME"].startswith(str(paths.cache))
    assert env["HF_LEROBOT_HOME"].startswith(str(paths.data))
    assert env["PYTHONNOUSERSITE"] == "1"
    assert "PYTHONPATH" not in env
    assert paths.outputs.is_dir()
