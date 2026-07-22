from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from armcanvas.compat.guard import assert_safe_lerobot_installation
from armcanvas.paths import AppPaths, isolated_subprocess_environment

MARKER = "__ARMCANVAS_EVALUATION__"


def _emit(event: str, **payload: object) -> None:
    print(
        MARKER + json.dumps({"event": event, **payload}, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


class EvaluationControl:
    def __init__(self) -> None:
        self.begin = threading.Event()
        self.stop = threading.Event()

    def read(self) -> None:
        for line in sys.stdin:
            action = line.strip()
            if action == "begin_evaluation":
                self.begin.set()
            elif action == "stop_evaluation":
                self.stop.set()
                self.begin.set()


def _load_spec(path: Path) -> dict[str, Any]:
    allowed = AppPaths.from_environment().capture_specs.resolve(strict=False)
    resolved = path.resolve(strict=True)
    if resolved.parent != allowed or resolved.suffix != ".json":
        raise ValueError("评估任务配置不在 ArmCanvas 隔离目录中")
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("评估任务配置格式不正确")
    return value


def _camera_argument(cameras: list[dict[str, Any]]) -> str:
    value: dict[str, dict[str, Any]] = {}
    for index, camera in enumerate(cameras, start=1):
        rotation = -90 if camera.get("rotation", 0) == 270 else camera.get("rotation", 0)
        if camera.get("backend", "opencv") == "realsense":
            value[f"camera_{index}"] = {
                "type": "intelrealsense",
                "serial_number_or_name": camera["device_id"],
                "width": camera["width"],
                "height": camera["height"],
                "fps": camera["fps"],
                "use_depth": camera.get("use_depth", False),
                "rotation": rotation,
            }
        else:
            if camera.get("backend") == "orbbec" and camera.get("use_depth"):
                raise ValueError("LeRobot v0.6 暂不支持 Orbbec 深度评估采集")
            value[f"camera_{index}"] = {
                "type": "opencv",
                "index_or_path": camera["path"],
                "width": camera["width"],
                "height": camera["height"],
                "fps": camera["fps"],
                "fourcc": camera.get("fourcc"),
                "rotation": rotation,
            }
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas supervised model evaluation worker")
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    spec = _load_spec(args.spec)
    paths = AppPaths.from_environment()
    dataset_root = Path(str(spec["dataset_root"])).resolve(strict=False)
    expected = (paths.datasets / str(spec["dataset_id"]) / "dataset").resolve(strict=False)
    if dataset_root != expected:
        raise ValueError("评估数据集不在 ArmCanvas 隔离目录中")
    checkpoint = Path(str(spec["checkpoint"])).resolve(strict=True)
    model_container = (paths.models / str(spec["model_id"])).resolve(strict=False)
    if model_container not in checkpoint.parents or not (checkpoint / "config.json").is_file():
        raise ValueError("评估模型检查点不属于 ArmCanvas 模型目录")
    assert_safe_lerobot_installation()
    control = EvaluationControl()
    threading.Thread(target=control.read, daemon=True).start()
    child: subprocess.Popen[str] | None = None

    def stop(_signum, _frame) -> None:
        control.stop.set()
        control.begin.set()
        if child is not None and child.poll() is None:
            child.send_signal(signal.SIGINT)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    _emit("ready", episodes=spec["num_episodes"], duration_s=spec["episode_duration_s"])
    while not control.begin.wait(0.2):
        if control.stop.is_set():
            return
    if control.stop.is_set():
        return
    command = (
        str(Path(sys.executable).resolve(strict=False)),
        "-m",
        "lerobot.scripts.lerobot_rollout",
        "--strategy.type=episodic",
        f"--policy.path={checkpoint}",
        "--robot.type=so101_follower",
        f"--robot.port={spec['follower_port']}",
        f"--robot.id=armcanvas-{spec['profile_id']}-follower",
        "--robot.max_relative_target=5.0",
        f"--robot.cameras={_camera_argument(spec['cameras'])}",
        f"--dataset.repo_id={spec['repo_id']}",
        f"--dataset.root={dataset_root}",
        f"--dataset.single_task={spec['task']}",
        f"--dataset.fps={spec['fps']}",
        f"--dataset.num_episodes={spec['num_episodes']}",
        f"--dataset.episode_time_s={spec['episode_duration_s']}",
        f"--dataset.reset_time_s={spec['reset_duration_s']}",
        "--dataset.push_to_hub=false",
        f"--fps={spec['fps']}",
        f"--task={spec['task']}",
        "--play_sounds=false",
        "--display_data=false",
        "--return_to_initial_position=true",
    )
    _emit("starting", episodes=spec["num_episodes"])
    child = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=isolated_subprocess_environment(paths),
    )

    def watch_stop() -> None:
        control.stop.wait()
        if child is not None and child.poll() is None:
            child.send_signal(signal.SIGINT)

    threading.Thread(target=watch_stop, daemon=True).start()
    assert child.stdout is not None
    episode = 0
    for raw in child.stdout:
        line = raw.rstrip()
        if line:
            print(line, flush=True)
        if "Recording episode" in line:
            episode += 1
            _emit("episode", episode=episode, episodes=spec["num_episodes"])
        elif "Reset the environment" in line:
            _emit("resetting", episode=episode, episodes=spec["num_episodes"])
    return_code = child.wait()
    if control.stop.is_set():
        _emit("stopped", episode=episode, episodes=spec["num_episodes"])
        return
    if return_code != 0:
        raise RuntimeError(f"LeRobot 评估进程退出码 {return_code}")
    info_path = dataset_root / "meta" / "info.json"
    info = json.loads(info_path.read_text(encoding="utf-8"))
    _emit(
        "completed",
        episodes=int(info.get("total_episodes", episode)),
        frames=int(info.get("total_frames", 0)),
        repo_id=info.get("repo_id", spec["repo_id"]),
    )


if __name__ == "__main__":
    main()
