from __future__ import annotations

import argparse
import contextlib
import json
import signal
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from armcanvas.compat.guard import assert_safe_lerobot_installation
from armcanvas.datasets.index import DatasetIndex
from armcanvas.paths import AppPaths

MARKER = "__ARMCANVAS_CAPTURE__"


def _emit(event: str, **payload: object) -> None:
    print(
        MARKER + json.dumps({"event": event, **payload}, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


class CaptureControl:
    def __init__(self) -> None:
        self.events = {
            "exit_early": False,
            "rerecord_episode": False,
            "stop_recording": False,
            "start_episode": False,
        }
        self.stage = "preparing"
        self.normal_stop = False
        self.signal_stop = False
        self._lock = threading.RLock()

    def set_stage(self, stage: str) -> None:
        with self._lock:
            self.stage = stage

    def request(self, action: str) -> None:
        with self._lock:
            if action == "stop_session":
                self.normal_stop = True
                self.events["stop_recording"] = True
                self.events["exit_early"] = True
                _emit("command_received", action=action)
                return
            if action == "begin_episode":
                if self.stage != "waiting_to_record":
                    _emit("command_rejected", action=action, reason="当前还不能开始新的 episode")
                    return
                self.events["start_episode"] = True
                _emit("command_received", action=action)
                return
            if self.stage != "recording":
                _emit("command_rejected", action=action, reason="当前不在 episode 录制阶段")
                return
            if action == "finish_episode":
                self.events["exit_early"] = True
            elif action == "discard_episode":
                self.events["rerecord_episode"] = True
                self.events["exit_early"] = True
            else:
                _emit("command_rejected", action=action, reason="不支持的采集动作")
                return
            _emit("command_received", action=action)

    def stop_from_signal(self) -> None:
        with self._lock:
            self.signal_stop = True
            self.events["stop_recording"] = True
            self.events["exit_early"] = True

    def reset_episode_flags(self) -> None:
        with self._lock:
            self.events["exit_early"] = False
            self.events["rerecord_episode"] = False

    def prepare_episode_start(self) -> None:
        with self._lock:
            self.events["start_episode"] = False
            self.stage = "waiting_to_record"

    def consume_episode_start(self) -> bool:
        with self._lock:
            if not self.events["start_episode"]:
                return False
            self.events["start_episode"] = False
            return True


def _read_commands(control: CaptureControl) -> None:
    for line in sys.stdin:
        control.request(line.strip())


def _load_spec(path: Path) -> dict[str, Any]:
    allowed_root = AppPaths.from_environment().capture_specs.resolve(strict=False)
    resolved = path.resolve(strict=True)
    if resolved.parent != allowed_root or resolved.suffix != ".json":
        raise ValueError("采集任务配置文件不在 ArmCanvas 隔离目录中")
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("采集任务配置格式不正确")
    return value


def _camera_configs(raw_cameras: list[Mapping[str, object]]) -> dict[str, object]:
    from lerobot.cameras.opencv import OpenCVCameraConfig

    configs: dict[str, object] = {}
    for index, camera in enumerate(raw_cameras, start=1):
        rotation = int(camera.get("rotation", 0))
        backend = str(camera.get("backend", "opencv"))
        if backend == "realsense":
            from lerobot.cameras.realsense import RealSenseCameraConfig

            configs[f"camera_{index}"] = RealSenseCameraConfig(
                serial_number_or_name=str(camera["device_id"]),
                fps=int(camera["fps"]),
                width=int(camera["width"]),
                height=int(camera["height"]),
                use_depth=bool(camera.get("use_depth", False)),
                rotation=-90 if rotation == 270 else rotation,
            )
        else:
            if backend == "orbbec" and bool(camera.get("use_depth", False)):
                raise ValueError("LeRobot v0.6 暂不支持 Orbbec 深度数据写入")
            configs[f"camera_{index}"] = OpenCVCameraConfig(
                index_or_path=Path(str(camera["path"])),
                fps=int(camera["fps"]),
                width=int(camera["width"]),
                height=int(camera["height"]),
                rotation=-90 if rotation == 270 else rotation,
                fourcc=str(camera["fourcc"]) if camera.get("fourcc") else None,
            )
    return configs


def _update_manifest(index: DatasetIndex, dataset_id: str, **changes: object) -> None:
    index.update(dataset_id, **changes)


def _countdown(control: CaptureControl, episode_number: int) -> bool:
    control.set_stage("countdown")
    for remaining in (3, 2, 1):
        if control.events["stop_recording"]:
            return False
        _emit("countdown", episode=episode_number, remaining=remaining)
        time.sleep(1)
    return not control.events["stop_recording"]


def _wait_for_episode_start(
    *,
    control: CaptureControl,
    episode_number: int,
    follower: Any,
    leader: Any,
    fps: int,
    teleop_processor: Any,
    robot_processor: Any,
    observation_processor: Any,
    task: str,
    record_loop: Callable[..., None],
) -> bool:
    """Keep teleoperation active without writing frames until the user starts."""

    control.reset_episode_flags()
    control.prepare_episode_start()
    _emit("waiting_to_record", episode=episode_number)
    while not control.events["stop_recording"]:
        if control.consume_episode_start():
            return True
        record_loop(
            robot=follower,
            events=control.events,
            fps=fps,
            teleop_action_processor=teleop_processor,
            robot_action_processor=robot_processor,
            robot_observation_processor=observation_processor,
            teleop=leader,
            control_time_s=0.25,
            single_task=task,
        )
    return False


def _capture(spec: Mapping[str, Any], control: CaptureControl) -> None:
    assert_safe_lerobot_installation()
    from lerobot.common.control_utils import sanity_check_dataset_robot_compatibility
    from lerobot.datasets import (
        LeRobotDataset,
        VideoEncodingManager,
        aggregate_pipeline_dataset_features,
        create_initial_features,
    )
    from lerobot.processor import make_default_processors
    from lerobot.robots.so_follower.config_so_follower import SO101FollowerConfig
    from lerobot.robots.so_follower.so_follower import SO101Follower
    from lerobot.scripts.lerobot_record import record_loop
    from lerobot.teleoperators.so_leader.config_so_leader import SO101LeaderConfig
    from lerobot.teleoperators.so_leader.so_leader import SO101Leader
    from lerobot.utils.feature_utils import combine_feature_dicts

    dataset_id = str(spec["dataset_id"])
    profile = spec["profile"]
    recipe = spec["recipe"]
    cameras = spec["cameras"]
    root = Path(str(spec["dataset_root"]))
    paths = AppPaths.from_environment()
    expected_root = (paths.datasets / dataset_id / "dataset").resolve(strict=False)
    if root.resolve(strict=False) != expected_root:
        raise ValueError("数据集目录不在 ArmCanvas 数据目录中")

    index = DatasetIndex(paths)
    camera_configs = _camera_configs(cameras)
    follower = SO101Follower(
        SO101FollowerConfig(
            port=str(profile["follower_port"]),
            id=f"armcanvas-{profile['id']}-follower",
            cameras=camera_configs,
            max_relative_target=5.0,
            disable_torque_on_disconnect=True,
        )
    )
    leader = SO101Leader(
        SO101LeaderConfig(
            port=str(profile["leader_port"]),
            id=f"armcanvas-{profile['id']}-leader",
        )
    )
    teleop_processor, robot_processor, observation_processor = make_default_processors()
    features = combine_feature_dicts(
        aggregate_pipeline_dataset_features(
            pipeline=teleop_processor,
            initial_features=create_initial_features(action=follower.action_features),
            use_videos=True,
        ),
        aggregate_pipeline_dataset_features(
            pipeline=observation_processor,
            initial_features=create_initial_features(observation=follower.observation_features),
            use_videos=True,
        ),
    )

    dataset = None
    cleanup_errors: list[str] = []
    saved_this_session = 0
    try:
        if spec["mode"] == "resume":
            dataset = LeRobotDataset.resume(
                str(recipe["repo_id"]),
                root=root,
                image_writer_threads=4 * len(cameras),
            )
            sanity_check_dataset_robot_compatibility(
                dataset,
                follower,
                int(recipe["fps"]),
                features,
            )
        else:
            dataset = LeRobotDataset.create(
                str(recipe["repo_id"]),
                int(recipe["fps"]),
                root=root,
                robot_type=follower.name,
                features=features,
                use_videos=True,
                image_writer_threads=4 * len(cameras),
            )
        _emit("connecting", cameras=len(cameras))
        follower.connect()
        leader.connect()
        _update_manifest(
            index,
            dataset_id,
            status="recording",
            num_episodes=dataset.num_episodes,
            num_frames=dataset.num_frames,
            last_error=None,
        )
        with VideoEncodingManager(dataset):
            target = int(recipe["episode_count"])
            while saved_this_session < target and not control.events["stop_recording"]:
                episode_number = dataset.num_episodes + 1
                if not _wait_for_episode_start(
                    control=control,
                    episode_number=episode_number,
                    follower=follower,
                    leader=leader,
                    fps=int(recipe["fps"]),
                    teleop_processor=teleop_processor,
                    robot_processor=robot_processor,
                    observation_processor=observation_processor,
                    task=str(recipe["task"]),
                    record_loop=record_loop,
                ):
                    break
                if not _countdown(control, episode_number):
                    break
                control.reset_episode_flags()
                control.set_stage("recording")
                _emit(
                    "recording",
                    episode=episode_number,
                    saved_this_session=saved_this_session,
                    target=target,
                    duration_s=int(recipe["episode_duration_s"]),
                )
                record_loop(
                    robot=follower,
                    events=control.events,
                    fps=int(recipe["fps"]),
                    teleop_action_processor=teleop_processor,
                    robot_action_processor=robot_processor,
                    robot_observation_processor=observation_processor,
                    teleop=leader,
                    dataset=dataset,
                    control_time_s=int(recipe["episode_duration_s"]),
                    single_task=str(recipe["task"]),
                )
                if control.events["stop_recording"]:
                    if dataset.has_pending_frames():
                        dataset.clear_episode_buffer()
                    _emit("partial_episode_discarded", episode=episode_number)
                    break
                if control.events["rerecord_episode"]:
                    if dataset.has_pending_frames():
                        dataset.clear_episode_buffer()
                    control.reset_episode_flags()
                    _emit("episode_discarded", episode=episode_number)
                    continue
                if not dataset.has_pending_frames():
                    raise RuntimeError("当前 episode 没有采集到任何帧，未写入数据集")
                control.set_stage("saving")
                _emit("saving", episode=episode_number)
                dataset.save_episode()
                saved_this_session += 1
                _update_manifest(
                    index,
                    dataset_id,
                    status="recording",
                    num_episodes=dataset.num_episodes,
                    num_frames=dataset.num_frames,
                    last_session_saved_episodes=saved_this_session,
                )
                _emit(
                    "episode_saved",
                    episode=episode_number,
                    total_episodes=dataset.num_episodes,
                    saved_this_session=saved_this_session,
                    target=target,
                )
                if saved_this_session >= target:
                    break
                control.reset_episode_flags()
                control.set_stage("resetting")
                _emit("resetting", next_episode=dataset.num_episodes + 1)
        control.set_stage("finalizing")
        status = "interrupted" if control.signal_stop else "ready"
        _update_manifest(
            index,
            dataset_id,
            status=status,
            num_episodes=dataset.num_episodes,
            num_frames=dataset.num_frames,
            last_session_saved_episodes=saved_this_session,
        )
        _emit(
            "finalized",
            status=status,
            total_episodes=dataset.num_episodes,
            saved_this_session=saved_this_session,
            normal_stop=control.normal_stop,
        )
    except Exception as exc:
        if dataset is not None and dataset.has_pending_frames():
            with contextlib.suppress(Exception):
                dataset.clear_episode_buffer()
        _update_manifest(index, dataset_id, status="failed", last_error=repr(exc))
        raise
    finally:
        try:
            if follower.is_connected:
                follower.disconnect()
        except Exception as exc:  # noqa: BLE001 - always attempt both devices
            cleanup_errors.append(f"Follower 断开失败：{exc!r}")
        try:
            if leader.is_connected:
                leader.disconnect()
        except Exception as exc:  # noqa: BLE001 - report after both attempts
            cleanup_errors.append(f"Leader 断开失败：{exc!r}")
        if dataset is not None:
            try:
                dataset.finalize()
            except Exception as exc:  # noqa: BLE001 - include finalization failure
                cleanup_errors.append(f"数据集 finalize 失败：{exc!r}")
        if cleanup_errors:
            _update_manifest(
                index,
                dataset_id,
                status="failed",
                last_error="；".join(cleanup_errors),
            )
            raise RuntimeError("；".join(cleanup_errors))

    if bool(recipe["push_to_hub"]) and not control.signal_stop and not control.normal_stop:
        from huggingface_hub import get_token

        try:
            if not get_token():
                raise RuntimeError("采集配方要求上传，但当前没有 Hugging Face 登录凭据")
            _update_manifest(index, dataset_id, status="uploading")
            _emit("uploading", repo_id=recipe["repo_id"])
            assert dataset is not None
            dataset.push_to_hub(private=bool(recipe["hub_private"]))
            hub_url = f"https://huggingface.co/datasets/{recipe['repo_id']}"
            _update_manifest(index, dataset_id, status="uploaded", hub_url=hub_url)
            _emit("uploaded", hub_url=hub_url)
        except Exception as exc:
            _update_manifest(index, dataset_id, status="failed", last_error=repr(exc))
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas supervised LeRobot capture worker")
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    control = CaptureControl()

    def stop(_signum, _frame) -> None:
        control.stop_from_signal()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    threading.Thread(target=_read_commands, args=(control,), daemon=True).start()
    _capture(_load_spec(args.spec), control)


if __name__ == "__main__":
    main()
