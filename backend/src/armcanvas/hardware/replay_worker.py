from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Any

from armcanvas.compat.guard import assert_safe_lerobot_installation
from armcanvas.paths import AppPaths

MARKER = "__ARMCANVAS_REPLAY__"


def _emit(event: str, **payload: object) -> None:
    print(
        MARKER + json.dumps({"event": event, **payload}, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


class ReplayControl:
    def __init__(self) -> None:
        self.begin = threading.Event()
        self.stop = threading.Event()

    def read(self) -> None:
        for line in sys.stdin:
            action = line.strip()
            if action == "begin_replay":
                self.begin.set()
            elif action == "stop_replay":
                self.stop.set()


def _load_spec(path: Path) -> dict[str, Any]:
    allowed_root = AppPaths.from_environment().capture_specs.resolve(strict=False)
    resolved = path.resolve(strict=True)
    if resolved.parent != allowed_root or resolved.suffix != ".json":
        raise ValueError("回放任务配置文件不在 ArmCanvas 隔离目录中")
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("回放任务配置格式不正确")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas supervised SO-101 replay worker")
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    spec = _load_spec(args.spec)
    paths = AppPaths.from_environment()
    dataset_id = str(spec["dataset_id"])
    root = Path(str(spec["dataset_root"])).resolve(strict=False)
    if root != (paths.datasets / dataset_id / "dataset").resolve(strict=False):
        raise ValueError("回放数据集不在 ArmCanvas 隔离目录中")
    control = ReplayControl()
    threading.Thread(target=control.read, daemon=True).start()

    def stop(_signum, _frame) -> None:
        control.stop.set()
        control.begin.set()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    assert_safe_lerobot_installation()
    from lerobot.datasets import LeRobotDataset
    from lerobot.processor import make_default_robot_action_processor
    from lerobot.robots.so_follower.config_so_follower import SO101FollowerConfig
    from lerobot.robots.so_follower.so_follower import SO101Follower
    from lerobot.utils.constants import ACTION
    from lerobot.utils.robot_utils import precise_sleep

    episode = int(spec["episode_index"])
    dataset = LeRobotDataset(str(spec["repo_id"]), root=root, episodes=[episode])
    actions = dataset.select_columns(ACTION)
    follower = SO101Follower(
        SO101FollowerConfig(
            port=str(spec["follower_port"]),
            id=f"armcanvas-{spec['profile_id']}-follower",
            max_relative_target=5.0,
            disable_torque_on_disconnect=True,
        )
    )
    processor = make_default_robot_action_processor()
    try:
        _emit("connecting", episode=episode)
        follower.connect()
        first_values = actions[0][ACTION]
        names = list(dataset.features[ACTION]["names"])
        first_action = {name: float(first_values[index]) for index, name in enumerate(names)}
        observation = follower.get_observation()
        deltas = {
            name: round(abs(first_action[name] - float(observation[name])), 3)
            for name in names
            if name in observation
        }
        unsafe = {
            name: value for name, value in deltas.items() if value > (15.0 if name == "gripper.pos" else 10.0)
        }
        if unsafe:
            _emit("start_pose_blocked", deltas=deltas, unsafe=unsafe)
            raise RuntimeError("Follower 当前姿态与 episode 起始动作相差过大，已阻止回放")
        _emit("ready", episode=episode, deltas=deltas, frames=dataset.num_frames, fps=dataset.fps)
        while not control.begin.wait(0.2):
            if control.stop.is_set():
                return
        if control.stop.is_set():
            return
        _emit("replaying", episode=episode, frame=0, frames=dataset.num_frames)
        for index in range(dataset.num_frames):
            if control.stop.is_set():
                _emit("stopped", frame=index, frames=dataset.num_frames)
                return
            started = time.perf_counter()
            values = actions[index][ACTION]
            action = {name: float(values[offset]) for offset, name in enumerate(names)}
            robot_observation = follower.get_observation()
            sent = follower.send_action(processor((action, robot_observation)))
            if index == 0 or index % max(1, dataset.fps // 5) == 0:
                _emit(
                    "progress",
                    frame=index + 1,
                    frames=dataset.num_frames,
                    sent={key: round(float(value), 3) for key, value in sent.items()},
                )
            precise_sleep(max(1 / dataset.fps - (time.perf_counter() - started), 0.0))
        _emit("completed", frame=dataset.num_frames, frames=dataset.num_frames)
    finally:
        if follower.is_connected:
            follower.disconnect()


if __name__ == "__main__":
    main()
