from __future__ import annotations

import argparse
import json
import signal
from pathlib import Path
from typing import Any

from armcanvas.compat.guard import assert_safe_lerobot_installation
from armcanvas.datasets.index import DatasetIndex
from armcanvas.paths import AppPaths

MARKER = "__ARMCANVAS_DERIVE__"


def _emit(event: str, **payload: object) -> None:
    print(
        MARKER + json.dumps({"event": event, **payload}, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


def _load_spec(path: Path) -> dict[str, Any]:
    allowed_root = AppPaths.from_environment().capture_specs.resolve(strict=False)
    resolved = path.resolve(strict=True)
    if resolved.parent != allowed_root or resolved.suffix != ".json":
        raise ValueError("派生任务配置文件不在 ArmCanvas 隔离目录中")
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("派生任务配置格式不正确")
    return value


def _validate_root(paths: AppPaths, dataset_id: str, raw: str) -> Path:
    root = Path(raw).resolve(strict=False)
    expected = (paths.datasets / dataset_id / "dataset").resolve(strict=False)
    if root != expected:
        raise ValueError("数据集目录不在 ArmCanvas 隔离目录中")
    return root


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas derived LeRobot dataset worker")
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    spec = _load_spec(args.spec)
    paths = AppPaths.from_environment()
    index = DatasetIndex(paths)
    target_id = str(spec["target_dataset_id"])
    source_root = _validate_root(paths, str(spec["source_dataset_id"]), str(spec["source_root"]))
    target_root = _validate_root(paths, target_id, str(spec["target_root"]))

    def interrupt(_signum, _frame) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    assert_safe_lerobot_installation()
    from lerobot.datasets import LeRobotDataset
    from lerobot.datasets.dataset_tools import delete_episodes

    try:
        _emit("loading", source_dataset_id=spec["source_dataset_id"])
        source = LeRobotDataset(str(spec["source_repo_id"]), root=source_root)
        excluded = [int(value) for value in spec["excluded_episodes"]]
        _emit("deriving", excluded=len(excluded), kept=len(spec["kept_episodes"]))
        derived = delete_episodes(
            source,
            excluded,
            output_dir=target_root,
            repo_id=str(spec["target_repo_id"]),
        )
        index.update(
            target_id,
            status="ready",
            num_episodes=derived.num_episodes,
            num_frames=derived.num_frames,
            last_error=None,
        )
        _emit("completed", total_episodes=derived.num_episodes, total_frames=derived.num_frames)
    except KeyboardInterrupt:
        index.update(target_id, status="interrupted", last_error="派生任务被中断")
        raise
    except Exception as exc:
        index.update(target_id, status="failed", last_error=repr(exc))
        raise


if __name__ == "__main__":
    main()
