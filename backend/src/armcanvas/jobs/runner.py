from __future__ import annotations

import contextlib
import json
import sys
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from armcanvas.adapters.base import AdapterEvent
from armcanvas.adapters.lerobot import UnsupportedLeRobotInstallationError
from armcanvas.adapters.mock import MockRobotAdapter, WorkflowCancelledError
from armcanvas.adapters.so101 import (
    ArmRole,
    HardwareOperation,
    HardwarePreflightError,
    SO101CommandAdapter,
)
from armcanvas.cameras.preview import CameraPreviewService
from armcanvas.compat.guard import UnsafeLeRobotInstallationError
from armcanvas.datasets.index import DatasetIndex
from armcanvas.domain.jobs import TERMINAL_JOB_STATES, JobNotFoundError
from armcanvas.hardware.supervision import supervised_hardware_command
from armcanvas.inference.index import InferenceIndex
from armcanvas.jobs.process import ManagedSubprocess
from armcanvas.paths import AppPaths, isolated_subprocess_environment
from armcanvas.persistence.repository import JobRepository
from armcanvas.training.model_index import ModelIndex


@dataclass(slots=True)
class _RunningJob:
    thread: threading.Thread
    cancel_event: threading.Event
    process: ManagedSubprocess | None = None
    camera_paths: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class _NumericCalibrationTelemetry:
    sequence: int
    sampled_at_ms: int
    received_at: float
    positions: dict[str, int]


class JobCoordinator:
    """执行持久化 Mock 任务和受控的 LeRobot 硬件子进程。"""

    def __init__(
        self,
        repository: JobRepository,
        *,
        dataset_index: DatasetIndex | None = None,
        camera_preview: CameraPreviewService | None = None,
        model_index: ModelIndex | None = None,
        inference_index: InferenceIndex | None = None,
    ) -> None:
        self.repository = repository
        self.dataset_index = dataset_index or DatasetIndex()
        self.camera_preview = camera_preview
        self.model_index = model_index or ModelIndex()
        self.inference_index = inference_index or InferenceIndex()
        self._jobs: dict[str, _RunningJob] = {}
        self._numeric_calibration_live: dict[str, _NumericCalibrationTelemetry] = {}
        self._lock = threading.RLock()
        self._shutting_down = threading.Event()
        self._so101 = SO101CommandAdapter()

    def create_mock_job(self, *, title: str, step_delay_ms: int) -> dict[str, object]:
        delay_ms = min(max(step_delay_ms, 25), 2000)
        job = self.repository.create_job(
            kind="mock_full_workflow",
            title=title,
            resource_keys=("mock:so101",),
            parameters={"step_delay_ms": delay_ms, "hardware_access": False},
        )
        job_id = str(job["id"])
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_mock,
            args=(job_id, delay_ms / 1000, cancel_event),
            name=f"armcanvas-job-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event)
        thread.start()
        return job

    def create_capture_job(
        self,
        *,
        profile: Mapping[str, object],
        recipe: Mapping[str, object],
        cameras: list[Mapping[str, object]],
        dataset: Mapping[str, object],
        mode: str,
    ) -> dict[str, object]:
        try:
            self._so101.lerobot.assert_compatible_installation()
        except (
            FileNotFoundError,
            UnsafeLeRobotInstallationError,
            UnsupportedLeRobotInstallationError,
        ) as exc:
            raise HardwarePreflightError(str(exc)) from exc

        resources = (
            f"serial:{profile['leader_port']}",
            f"serial:{profile['follower_port']}",
            *(f"camera:{camera['path']}" for camera in cameras),
            f"dataset:{dataset['id']}",
        )
        job = self.repository.create_job(
            kind="so101_capture",
            title=f"采集数据：{recipe['name']}",
            resource_keys=resources,
            parameters={
                "profile_id": profile["id"],
                "recipe_id": recipe["id"],
                "dataset_id": dataset["id"],
                "mode": mode,
                "episode_count": recipe["episode_count"],
                "hardware_access": True,
                "interactive": True,
            },
        )
        job_id = str(job["id"])
        camera_paths = tuple(str(camera["path"]) for camera in cameras)
        try:
            if self.camera_preview is not None:
                self.camera_preview.reserve(camera_paths, job_id)
            spec_path = self._write_capture_spec(
                job_id,
                {
                    "schema_version": 1,
                    "dataset_id": dataset["id"],
                    "dataset_root": dataset["root"],
                    "mode": mode,
                    "profile": dict(profile),
                    "recipe": dict(recipe),
                    "cameras": [dict(camera) for camera in cameras],
                },
            )
            command = self._so101.capture(spec_path)
            self.dataset_index.update(str(dataset["id"]), last_job_id=job_id, status="preparing")
        except Exception as exc:
            if self.camera_preview is not None:
                self.camera_preview.release_reservation(camera_paths, job_id)
            self.repository.transition(
                job_id,
                "failed",
                message="采集任务准备失败",
                level="error",
                error_code="capture_prepare_failed",
                error_message=repr(exc),
            )
            self.repository.release_resources(job_id)
            self.dataset_index.update(str(dataset["id"]), status="failed", last_error=repr(exc))
            raise
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_hardware,
            args=(job_id, command, True, cancel_event),
            name=f"armcanvas-capture-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event, camera_paths=camera_paths)
        thread.start()
        return job

    def create_derived_dataset_job(
        self,
        *,
        source: Mapping[str, object],
        target: Mapping[str, object],
        kept_episodes: list[int],
        excluded_episodes: list[int],
    ) -> dict[str, object]:
        try:
            self._so101.lerobot.assert_compatible_installation()
        except (
            FileNotFoundError,
            UnsafeLeRobotInstallationError,
            UnsupportedLeRobotInstallationError,
        ) as exc:
            raise HardwarePreflightError(str(exc)) from exc
        job = self.repository.create_job(
            kind="dataset_derive",
            title=f"创建派生数据集：{target['repo_id']}",
            resource_keys=(f"dataset:{source['id']}", f"dataset:{target['id']}"),
            parameters={
                "source_dataset_id": source["id"],
                "dataset_id": target["id"],
                "kept_episodes": kept_episodes,
                "excluded_episodes": excluded_episodes,
                "hardware_access": False,
                "interactive": False,
            },
        )
        job_id = str(job["id"])
        try:
            spec_path = self._write_capture_spec(
                job_id,
                {
                    "schema_version": 1,
                    "source_dataset_id": source["id"],
                    "source_repo_id": source["repo_id"],
                    "source_root": source["root"],
                    "target_dataset_id": target["id"],
                    "target_repo_id": target["repo_id"],
                    "target_root": target["root"],
                    "kept_episodes": kept_episodes,
                    "excluded_episodes": excluded_episodes,
                },
            )
            command = (
                str(Path(sys.executable).resolve(strict=False)),
                "-m",
                "armcanvas.datasets.derive_worker",
                f"--spec={spec_path}",
            )
            self.dataset_index.update(str(target["id"]), last_job_id=job_id, status="preparing")
        except Exception as exc:
            self.repository.transition(
                job_id,
                "failed",
                message="派生数据集任务准备失败",
                level="error",
                error_code="derive_prepare_failed",
                error_message=repr(exc),
            )
            self.repository.release_resources(job_id)
            self.dataset_index.update(str(target["id"]), status="failed", last_error=repr(exc))
            raise
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_hardware,
            args=(job_id, command, False, cancel_event),
            name=f"armcanvas-derive-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event)
        thread.start()
        return job

    def create_replay_job(
        self,
        *,
        profile: Mapping[str, object],
        dataset: Mapping[str, object],
        episode_index: int,
    ) -> dict[str, object]:
        try:
            self._so101.lerobot.assert_compatible_installation()
        except (
            FileNotFoundError,
            UnsafeLeRobotInstallationError,
            UnsupportedLeRobotInstallationError,
        ) as exc:
            raise HardwarePreflightError(str(exc)) from exc
        job = self.repository.create_job(
            kind="so101_replay",
            title=f"真机回放：{dataset['repo_id']} / episode {episode_index}",
            resource_keys=(
                f"serial:{profile['follower_port']}",
                f"dataset:{dataset['id']}",
            ),
            parameters={
                "profile_id": profile["id"],
                "dataset_id": dataset["id"],
                "episode_index": episode_index,
                "hardware_access": True,
                "interactive": True,
            },
        )
        job_id = str(job["id"])
        try:
            spec_path = self._write_capture_spec(
                job_id,
                {
                    "schema_version": 1,
                    "profile_id": profile["id"],
                    "follower_port": profile["follower_port"],
                    "dataset_id": dataset["id"],
                    "dataset_root": dataset["root"],
                    "repo_id": dataset["repo_id"],
                    "episode_index": episode_index,
                },
            )
            command = (
                str(Path(sys.executable).resolve(strict=False)),
                "-m",
                "armcanvas.hardware.replay_worker",
                f"--spec={spec_path}",
            )
        except Exception as exc:
            self.repository.transition(
                job_id,
                "failed",
                message="回放任务准备失败",
                level="error",
                error_code="replay_prepare_failed",
                error_message=repr(exc),
            )
            self.repository.release_resources(job_id)
            raise
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_hardware,
            args=(job_id, command, True, cancel_event),
            name=f"armcanvas-replay-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event)
        thread.start()
        return job

    def create_training_job(
        self,
        *,
        recipe: Mapping[str, object],
        dataset: Mapping[str, object],
        model: Mapping[str, object],
        resume_config: str | None = None,
    ) -> dict[str, object]:
        try:
            self._so101.lerobot.assert_compatible_installation()
        except (
            FileNotFoundError,
            UnsafeLeRobotInstallationError,
            UnsupportedLeRobotInstallationError,
        ) as exc:
            raise HardwarePreflightError(str(exc)) from exc
        device_resource = "gpu:cuda:0" if recipe["device"] == "cuda" else "cpu:training"
        job = self.repository.create_job(
            kind="policy_training",
            title=f"训练 {str(recipe['policy_type']).upper()}：{recipe['name']}",
            resource_keys=(
                f"dataset:{dataset['id']}",
                f"model:{model['id']}",
                device_resource,
            ),
            parameters={
                "training_recipe_id": recipe["id"],
                "dataset_id": dataset["id"],
                "model_id": model["id"],
                "policy_type": recipe["policy_type"],
                "steps": recipe["steps"],
                "device": recipe["device"],
                "resume": bool(resume_config),
                "hardware_access": False,
                "interactive": False,
            },
        )
        job_id = str(job["id"])
        try:
            spec_path = self._write_capture_spec(
                job_id,
                {
                    "schema_version": 1,
                    "model_id": model["id"],
                    "output_dir": model["output_dir"],
                    "dataset_id": dataset["id"],
                    "dataset_repo_id": dataset["repo_id"],
                    "dataset_root": dataset["root"],
                    "recipe": dict(recipe),
                    "resume_config": resume_config,
                },
            )
            command = (
                str(Path(sys.executable).resolve(strict=False)),
                "-m",
                "armcanvas.training.worker",
                f"--spec={spec_path}",
            )
            self.model_index.update(str(model["id"]), status="training", last_job_id=job_id, last_error=None)
        except Exception as exc:
            self.repository.transition(
                job_id,
                "failed",
                message="训练任务准备失败",
                level="error",
                error_code="training_prepare_failed",
                error_message=repr(exc),
            )
            self.repository.release_resources(job_id)
            self.model_index.update(str(model["id"]), status="failed", last_error=repr(exc))
            raise
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_hardware,
            args=(job_id, command, False, cancel_event),
            name=f"armcanvas-training-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event)
        thread.start()
        return job

    def create_inference_job(
        self,
        *,
        inference: Mapping[str, object],
        model: Mapping[str, object],
        profile: Mapping[str, object],
        cameras: list[Mapping[str, object]],
        dataset: Mapping[str, object],
        checkpoint: Path,
    ) -> dict[str, object]:
        try:
            self._so101.lerobot.assert_compatible_installation()
        except (
            FileNotFoundError,
            UnsafeLeRobotInstallationError,
            UnsupportedLeRobotInstallationError,
        ) as exc:
            raise HardwarePreflightError(str(exc)) from exc
        resources = (
            f"serial:{profile['follower_port']}",
            *(f"camera:{camera['path']}" for camera in cameras),
            f"model:{model['id']}",
            f"dataset:{dataset['id']}",
            "gpu:inference:0",
        )
        job = self.repository.create_job(
            kind="policy_inference",
            title=f"模型推理：{model['name']}",
            resource_keys=resources,
            parameters={
                "inference_id": inference["id"],
                "model_id": model["id"],
                "profile_id": profile["id"],
                "dataset_id": dataset["id"],
                "episode_count": inference["num_episodes"],
                "hardware_access": True,
                "interactive": True,
            },
        )
        job_id = str(job["id"])
        camera_paths = tuple(str(camera["path"]) for camera in cameras)
        try:
            if self.camera_preview is not None:
                self.camera_preview.reserve(camera_paths, job_id)
            spec_path = self._write_capture_spec(
                job_id,
                {
                    "schema_version": 1,
                    "inference_id": inference["id"],
                    "model_id": model["id"],
                    "checkpoint": str(checkpoint),
                    "profile_id": profile["id"],
                    "follower_port": profile["follower_port"],
                    "dataset_id": dataset["id"],
                    "dataset_root": dataset["root"],
                    "repo_id": dataset["repo_id"],
                    "task": inference["task"],
                    "num_episodes": inference["num_episodes"],
                    "episode_duration_s": inference["episode_duration_s"],
                    "reset_duration_s": inference["reset_duration_s"],
                    "fps": 30,
                    "cameras": [dict(camera) for camera in cameras],
                },
            )
            command = (
                str(Path(sys.executable).resolve(strict=False)),
                "-m",
                "armcanvas.inference.worker",
                f"--spec={spec_path}",
            )
            self.inference_index.update(str(inference["id"]), status="waiting_for_user", last_job_id=job_id)
            self.dataset_index.update(str(dataset["id"]), status="preparing", last_job_id=job_id)
        except Exception as exc:
            if self.camera_preview is not None:
                self.camera_preview.release_reservation(camera_paths, job_id)
            self.repository.transition(
                job_id,
                "failed",
                message="推理任务准备失败",
                level="error",
                error_code="inference_prepare_failed",
                error_message=repr(exc),
            )
            self.repository.release_resources(job_id)
            self.inference_index.update(str(inference["id"]), status="failed", last_error=repr(exc))
            self.dataset_index.update(str(dataset["id"]), status="failed", last_error=repr(exc))
            raise
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_hardware,
            args=(job_id, command, True, cancel_event),
            name=f"armcanvas-inference-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event, camera_paths=camera_paths)
        thread.start()
        return job

    @staticmethod
    def _write_capture_spec(job_id: str, value: Mapping[str, object]) -> Path:
        paths = AppPaths.from_environment()
        paths.ensure()
        destination = paths.capture_specs / f"{job_id}.json"
        temporary = destination.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(destination)
        return destination

    def _record_capture_event(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(line.removeprefix("__ARMCANVAS_CAPTURE__"))
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        snapshot = self.repository.get_job(job_id)
        if snapshot["state"] in TERMINAL_JOB_STATES:
            return
        event = str(payload.get("event", "capture"))
        target = max(int(payload.get("target", snapshot["parameters"].get("episode_count", 1))), 1)
        saved = int(payload.get("saved_this_session", 0))
        progress = min(95, 5 + int(saved / target * 90))
        messages = {
            "connecting": "正在连接双臂和相机",
            "waiting_to_record": f"遥操作已就绪，按空格开始第 {payload.get('episode')} 个 episode",
            "countdown": f"第 {payload.get('episode')} 个 episode 将在 {payload.get('remaining')} 秒后开始",
            "recording": f"正在录制第 {payload.get('episode')} 个 episode",
            "saving": f"正在保存第 {payload.get('episode')} 个 episode",
            "episode_saved": f"第 {payload.get('episode')} 个 episode 已保存",
            "episode_discarded": f"第 {payload.get('episode')} 个 episode 已丢弃，准备重录",
            "partial_episode_discarded": "未完成的 episode 已丢弃",
            "resetting": "请将场景恢复到下一次采集的起始状态",
            "finalized": "正在完成数据集索引和视频写入",
            "uploading": "本地数据已完成，正在上传 Hugging Face",
            "uploaded": "数据集已上传 Hugging Face",
            "command_received": "已收到采集控制指令",
            "command_rejected": str(payload.get("reason", "当前无法执行这个操作")),
        }
        if event == "episode_saved":
            progress = min(95, 5 + int(saved / target * 90))
        state = "finalizing" if event in {"finalized", "uploading", "uploaded"} else str(snapshot["state"])
        running_events = {
            "waiting_to_record",
            "recording",
            "countdown",
            "resetting",
            "saving",
            "episode_saved",
            "episode_discarded",
        }
        if event in running_events:
            state = "running"
        self.repository.transition(
            job_id,
            state,  # type: ignore[arg-type]
            message=messages.get(event, "采集任务正在运行"),
            progress=98 if event in {"finalized", "uploading", "uploaded"} else progress,
            event_kind="capture_state",
            level=(
                "warning"
                if event in {"episode_discarded", "partial_episode_discarded", "command_rejected"}
                else "info"
            ),
            payload=payload,
        )

    def _record_derive_event(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(line.removeprefix("__ARMCANVAS_DERIVE__"))
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        snapshot = self.repository.get_job(job_id)
        if snapshot["state"] in TERMINAL_JOB_STATES:
            return
        event = str(payload.get("event", "deriving"))
        messages = {
            "loading": "正在读取来源数据集",
            "deriving": "正在复制、重编号并校验保留的 episode",
            "completed": "派生数据集已经生成",
        }
        state = "finalizing" if event == "completed" else "running"
        progress = 98 if event == "completed" else 10 if event == "loading" else 45
        self.repository.transition(
            job_id,
            state,
            message=messages.get(event, "派生数据集任务正在运行"),
            progress=progress,
            event_kind="derive_state",
            payload=payload,
        )

    def _record_replay_event(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(line.removeprefix("__ARMCANVAS_REPLAY__"))
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        snapshot = self.repository.get_job(job_id)
        if snapshot["state"] in TERMINAL_JOB_STATES:
            return
        event = str(payload.get("event", "replay"))
        frames = max(int(payload.get("frames", 1)), 1)
        frame = int(payload.get("frame", 0))
        progress = min(98, 5 + int(frame / frames * 90))
        messages = {
            "connecting": "正在连接 Follower，不会立即发送 episode 动作",
            "ready": "起始姿态检查通过，等待你确认开始回放",
            "start_pose_blocked": "起始姿态差异过大，已阻止回放",
            "replaying": "真机回放正在运行",
            "progress": f"正在回放第 {frame} / {frames} 帧",
            "stopped": "回放已按请求停止",
            "completed": "episode 回放完成，正在释放 Follower",
        }
        if event == "ready":
            state = "waiting_for_user"
        elif event in {"completed", "stopped"}:
            state = "finalizing"
        else:
            state = "running"
        self.repository.transition(
            job_id,
            state,
            message=messages.get(event, "回放任务正在运行"),
            progress=progress,
            event_kind="replay_state",
            level="error" if event == "start_pose_blocked" else "info",
            payload=payload,
        )

    def _record_training_event(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(line.removeprefix("__ARMCANVAS_TRAINING__"))
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        snapshot = self.repository.get_job(job_id)
        if snapshot["state"] in TERMINAL_JOB_STATES:
            return
        event = str(payload.get("event", "training"))
        step = int(payload.get("step", 0) or 0)
        steps = max(int(payload.get("steps", snapshot["parameters"].get("steps", 1))), 1)
        progress = min(98, 3 + int(step / steps * 94))
        messages = {
            "starting": "正在加载数据集、策略和训练设备",
            "metrics": f"已训练 {step} / {steps} 步",
            "checkpoint": f"正在保存第 {step} 步检查点",
            "completed": "训练完成，正在登记最终检查点",
        }
        state = "finalizing" if event == "completed" else "running"
        self.repository.transition(
            job_id,
            state,
            message=messages.get(event, "模型训练正在运行"),
            progress=98 if event == "completed" else progress,
            event_kind="training_state",
            payload=payload,
        )
        model_id = str(snapshot["parameters"]["model_id"])
        if event == "metrics":
            self.model_index.update(
                model_id,
                metrics={
                    "step": step,
                    "steps": steps,
                    "loss": payload.get("loss"),
                    "grad_norm": payload.get("grad_norm"),
                    "learning_rate": payload.get("learning_rate"),
                },
            )
        elif event == "completed":
            self.model_index.update(
                model_id,
                status="ready",
                latest_checkpoint=str(payload["checkpoint"]),
                last_error=None,
            )

    def _record_inference_event(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(line.removeprefix("__ARMCANVAS_INFERENCE__"))
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        snapshot = self.repository.get_job(job_id)
        if snapshot["state"] in TERMINAL_JOB_STATES:
            return
        event = str(payload.get("event", "inference"))
        episode = int(payload.get("episode", 0) or 0)
        episodes = max(int(payload.get("episodes", snapshot["parameters"].get("episode_count", 1))), 1)
        progress = min(98, 5 + int(episode / episodes * 90))
        messages = {
            "ready": "推理配置已锁定，等待你确认真实运动",
            "starting": "正在加载模型并连接 Follower 与相机",
            "episode": f"模型正在执行第 {episode} / {episodes} 次任务",
            "resetting": "请清理并复位任务场景",
            "stopped": "推理已停止，正在保存已完成的数据",
            "completed": "推理任务已完成，正在写入执行记录",
        }
        if event == "ready":
            state = "waiting_for_user"
        elif event in {"stopped", "completed"}:
            state = "finalizing"
        else:
            state = "running"
        self.repository.transition(
            job_id,
            state,
            message=messages.get(event, "模型正在驱动机械臂执行任务"),
            progress=98 if event in {"stopped", "completed"} else progress,
            event_kind="inference_state",
            level="warning" if event == "stopped" else "info",
            payload=payload,
        )
        inference_id = str(snapshot["parameters"]["inference_id"])
        dataset_id = str(snapshot["parameters"]["dataset_id"])
        if event == "starting":
            self.inference_index.update(inference_id, status="running")
            self.dataset_index.update(dataset_id, status="recording")
        elif event == "completed":
            self.inference_index.update(inference_id, status="awaiting_review", last_error=None)
            self.dataset_index.update(
                dataset_id,
                status="ready",
                repo_id=str(payload.get("repo_id") or self.dataset_index.get(dataset_id)["repo_id"]),
                num_episodes=int(payload.get("episodes", 0)),
                num_frames=int(payload.get("frames", 0)),
                last_session_saved_episodes=int(payload.get("episodes", 0)),
                last_error=None,
            )
        elif event == "stopped":
            self.inference_index.update(inference_id, status="interrupted")
            self.dataset_index.update(dataset_id, status="interrupted")

    def _record_numeric_calibration_event(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(line.removeprefix("__ARMCANVAS_NUMERIC_CALIBRATION__"))
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        snapshot = self.repository.get_job(job_id)
        if snapshot["state"] in TERMINAL_JOB_STATES:
            return
        event = str(payload.get("event", "state"))
        messages = {
            "ready": "舵机已连接并释放扭矩，已记录环形编码参考姿态",
            "state": "请按页面步骤填写或采集数值",
            "reference_captured": "当前姿态已设为新的中间参考，原端点记录已清空",
            "endpoint_captured": "端点读数已记录",
            "ranges_locked": "五个限位轴的端点已确认，中心值已经自动计算",
            "saved": "数值校准已保存，可以进行小幅低速点动验证",
            "jog_completed": "点动完成，舵机扭矩已自动释放",
            "finished": "数值校准完成，正在关闭串口",
            "restored": "未保存的修改已撤销，原校准值已恢复",
            "command_error": str(payload.get("message", "页面命令未执行")),
        }
        progress = {
            "ready": 10,
            "state": 20,
            "reference_captured": 20,
            "endpoint_captured": 35,
            "ranges_locked": 45,
            "saved": 85,
            "jog_completed": 92,
            "finished": 98,
            "restored": 95,
            "command_error": int(snapshot["progress"]),
        }.get(event, int(snapshot["progress"]))
        state = "finalizing" if event == "finished" else "running"
        self.repository.transition(
            job_id,
            state,
            message=messages.get(event, "数值校准会话正在运行"),
            progress=max(int(snapshot["progress"]), progress),
            event_kind="numeric_calibration_state",
            level="warning" if event in {"command_error", "restored"} else "info",
            payload=payload,
        )

    def _record_numeric_calibration_live(self, job_id: str, line: str) -> None:
        try:
            payload = json.loads(
                line.removeprefix("__ARMCANVAS_NUMERIC_CALIBRATION_LIVE__")
            )
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict):
            return
        positions = payload.get("positions")
        if not isinstance(positions, dict):
            return
        expected_motors = {
            "shoulder_pan",
            "shoulder_lift",
            "elbow_flex",
            "wrist_flex",
            "wrist_roll",
            "gripper",
        }
        if set(positions) != expected_motors:
            return
        try:
            normalized_positions = {
                motor: int(positions[motor]) for motor in expected_motors
            }
            sequence = int(payload["sequence"])
            sampled_at_ms = int(payload["sampled_at_ms"])
        except (KeyError, TypeError, ValueError):
            return
        if sequence < 1 or sampled_at_ms < 1:
            return
        with self._lock:
            previous = self._numeric_calibration_live.get(job_id)
            if previous is not None and previous.sequence >= sequence:
                return
            self._numeric_calibration_live[job_id] = _NumericCalibrationTelemetry(
                sequence=sequence,
                sampled_at_ms=sampled_at_ms,
                received_at=time.monotonic(),
                positions=normalized_positions,
            )

    def get_numeric_calibration_live(self, job_id: str) -> dict[str, object]:
        snapshot = self.repository.get_job(job_id)
        if snapshot["kind"] != "so101_numeric_calibrate":
            raise HardwarePreflightError("这个任务不是数值校准会话")
        with self._lock:
            telemetry = self._numeric_calibration_live.get(job_id)
        if telemetry is None:
            return {
                "job_id": job_id,
                "available": False,
                "sequence": 0,
                "sampled_at_ms": None,
                "age_ms": None,
                "positions": {},
            }
        age_ms = max(0, int((time.monotonic() - telemetry.received_at) * 1000))
        return {
            "job_id": job_id,
            "available": (
                snapshot["state"] in {"preparing", "running"} and age_ms <= 1_000
            ),
            "sequence": telemetry.sequence,
            "sampled_at_ms": telemetry.sampled_at_ms,
            "age_ms": age_ms,
            "positions": telemetry.positions,
        }

    def _run_mock(self, job_id: str, delay_s: float, cancel_event: threading.Event) -> None:
        try:
            self.repository.transition(
                job_id,
                "preparing",
                message="正在准备隔离的 Mock Robot",
                progress=1,
            )
            if cancel_event.wait(min(delay_s, 0.2)):
                raise WorkflowCancelledError("任务在准备阶段取消")
            self.repository.transition(
                job_id,
                "running",
                message="Mock Robot 已就绪，开始运行中文教学流程",
                progress=2,
            )

            def record(event: AdapterEvent) -> None:
                if cancel_event.is_set():
                    raise WorkflowCancelledError("Mock 流程已按用户请求取消")
                self.repository.transition(
                    job_id,
                    "running",
                    message=event.message,
                    progress=event.progress,
                    event_kind="progress",
                    payload={"step": event.step, **(event.payload or {})},
                )

            MockRobotAdapter().run_mockable_workflow(
                record,
                cancel_event=cancel_event,
                delay_s=delay_s,
            )
            self.repository.transition(
                job_id,
                "finalizing",
                message="正在保存运行摘要并释放模拟资源",
                progress=100,
            )
            time.sleep(min(delay_s, 0.1))
            self.repository.transition(
                job_id,
                "succeeded",
                message="Mock 全流程已完成，没有访问真实硬件",
                progress=100,
                payload={"hardware_access": False},
            )
        except WorkflowCancelledError:
            state = "interrupted" if self._shutting_down.is_set() else "cancelled"
            message = (
                "后端停止时任务仍在运行，已安全标记为中断"
                if state == "interrupted"
                else "Mock 任务已按用户请求停止"
            )
            try:
                snapshot = self.repository.get_job(job_id)
                if snapshot["state"] not in TERMINAL_JOB_STATES:
                    self.repository.transition(
                        job_id,
                        state,
                        message=message,
                        progress=int(snapshot["progress"]),
                        level="warning",
                    )
            except JobNotFoundError:
                pass
        except Exception as exc:  # noqa: BLE001 - 后台线程必须把异常收敛到持久化状态
            try:
                snapshot = self.repository.get_job(job_id)
                if snapshot["state"] not in TERMINAL_JOB_STATES:
                    self.repository.transition(
                        job_id,
                        "failed",
                        message="Mock 任务执行失败，请查看任务日志",
                        progress=int(snapshot["progress"]),
                        level="error",
                        error_code="mock_job_failed",
                        error_message=repr(exc),
                    )
            except JobNotFoundError:
                pass
        finally:
            self.repository.release_resources(job_id)
            with self._lock:
                self._jobs.pop(job_id, None)

    def create_hardware_job(
        self,
        *,
        operation: HardwareOperation,
        profile: Mapping[str, object],
        role: ArmRole | None = None,
    ) -> dict[str, object]:
        if operation in {"setup_motors", "calibrate", "numeric_calibrate"} and role is None:
            raise ValueError("舵机初始化和校准必须指定 Leader 或 Follower")
        try:
            if operation == "teleoperate":
                command = self._so101.teleoperate(profile)
            else:
                assert role is not None
                if operation == "setup_motors":
                    command = self._so101.setup_motors(profile, role)
                elif operation == "numeric_calibrate":
                    command = self._so101.numeric_calibrate(profile, role)
                else:
                    command = self._so101.calibrate(profile, role)
        except (
            FileNotFoundError,
            UnsafeLeRobotInstallationError,
            UnsupportedLeRobotInstallationError,
        ) as exc:
            raise HardwarePreflightError(str(exc)) from exc

        if operation == "teleoperate":
            resources = (
                f"serial:{profile['leader_port']}",
                f"serial:{profile['follower_port']}",
            )
            title = "SO-101 Leader/Follower 遥操作"
            interactive = False
        else:
            assert role is not None
            resources = (f"serial:{profile[f'{role}_port']}",)
            operation_title = {
                "setup_motors": "舵机初始化",
                "calibrate": "整臂校准",
                "numeric_calibrate": "数值辅助校准",
            }[operation]
            title = f"{role.title()} {operation_title}"
            interactive = True

        job = self.repository.create_job(
            kind=f"so101_{operation}",
            title=title,
            resource_keys=resources,
            parameters={
                "profile_id": profile["id"],
                "role": role,
                "hardware_access": True,
                "interactive": interactive,
            },
        )
        job_id = str(job["id"])
        cancel_event = threading.Event()
        thread = threading.Thread(
            target=self._run_hardware,
            args=(job_id, command, interactive, cancel_event),
            name=f"armcanvas-hardware-{job_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._jobs[job_id] = _RunningJob(thread, cancel_event)
        thread.start()
        return job

    def _run_hardware(
        self,
        job_id: str,
        command: tuple[str, ...],
        interactive: bool,
        cancel_event: threading.Event,
    ) -> None:
        process: ManagedSubprocess | None = None
        initial = self.repository.get_job(job_id)
        is_capture = initial["kind"] == "so101_capture"
        is_derive = initial["kind"] == "dataset_derive"
        is_replay = initial["kind"] == "so101_replay"
        is_training = initial["kind"] == "policy_training"
        is_inference = initial["kind"] == "policy_inference"
        is_dataset_write = is_capture or is_derive or is_inference
        dataset_id = str(initial["parameters"].get("dataset_id", ""))
        model_id = str(initial["parameters"].get("model_id", ""))
        inference_id = str(initial["parameters"].get("inference_id", ""))
        last_log_at = 0.0
        last_telemetry_at = 0.0

        def record_log(line: str) -> None:
            nonlocal last_log_at, last_telemetry_at
            if not line.strip():
                return
            if line.startswith("__ARMCANVAS_CAPTURE__"):
                self._record_capture_event(job_id, line)
                return
            if line.startswith("__ARMCANVAS_DERIVE__"):
                self._record_derive_event(job_id, line)
                return
            if line.startswith("__ARMCANVAS_REPLAY__"):
                self._record_replay_event(job_id, line)
                return
            if line.startswith("__ARMCANVAS_TRAINING__"):
                self._record_training_event(job_id, line)
                return
            if line.startswith("__ARMCANVAS_INFERENCE__"):
                self._record_inference_event(job_id, line)
                return
            if line.startswith("__ARMCANVAS_NUMERIC_CALIBRATION_LIVE__"):
                self._record_numeric_calibration_live(job_id, line)
                return
            if line.startswith("__ARMCANVAS_NUMERIC_CALIBRATION__"):
                self._record_numeric_calibration_event(job_id, line)
                return
            if line.startswith("__ARMCANVAS_TELEMETRY__"):
                now = time.monotonic()
                if now - last_telemetry_at < 0.2:
                    return
                last_telemetry_at = now
                snapshot = self.repository.get_job(job_id)
                try:
                    payload = json.loads(line.removeprefix("__ARMCANVAS_TELEMETRY__"))
                except json.JSONDecodeError:
                    return
                if not isinstance(payload, dict):
                    return
                self.repository.transition(
                    job_id,
                    "running",
                    message="遥操作运行中",
                    progress=max(int(snapshot["progress"]), 10),
                    event_kind="telemetry",
                    payload=payload,
                )
                return
            if is_capture or is_derive or is_replay or is_training or is_inference:
                now = time.monotonic()
                if now - last_log_at < 1.0:
                    return
                last_log_at = now
                snapshot = self.repository.get_job(job_id)
                if snapshot["state"] in TERMINAL_JOB_STATES:
                    return
                self.repository.transition(
                    job_id,
                    snapshot["state"],
                    message=str(snapshot["message"]),
                    progress=int(snapshot["progress"]),
                    event_kind=(
                        "training_log"
                        if is_training
                        else "inference_log"
                        if is_inference
                        else "capture_log"
                    ),
                    payload={"raw": line[:2000]},
                )
                return
            lowered = line.lower()
            prompt_markers = ("press enter", "connect the controller", "move ")
            is_prompt = any(marker in lowered for marker in prompt_markers)
            now = time.monotonic()
            if "teleop loop time:" in lowered and now - last_log_at < 1.0:
                return
            last_log_at = now
            snapshot = self.repository.get_job(job_id)
            if snapshot["state"] in TERMINAL_JOB_STATES:
                return
            prompt_message = "等待你完成页面提示后继续"
            prompt_progress = int(snapshot["progress"])
            if "connect the controller" in lowered:
                motor = next(
                    (
                        label
                        for name, label in (
                            ("gripper", "6 号夹爪（gripper）"),
                            ("wrist_roll", "5 号腕部旋转（wrist_roll）"),
                            ("wrist_flex", "4 号腕部俯仰（wrist_flex）"),
                            ("elbow_flex", "3 号肘关节（elbow_flex）"),
                            ("shoulder_lift", "2 号肩部抬升（shoulder_lift）"),
                            ("shoulder_pan", "1 号底座旋转（shoulder_pan）"),
                        )
                        if name in lowered
                    ),
                    "当前提示的",
                )
                prompt_message = f"只连接 {motor} 舵机，确认后继续"
                prompt_progress = min(max(prompt_progress + 12, 10), 85)
            elif "middle of its range" in lowered:
                prompt_message = "用手把所有关节放到行程中间，扶稳后继续"
                prompt_progress = 30
            elif "entire ranges of motion" in lowered or "press enter to stop" in lowered:
                prompt_message = "依次缓慢移动各关节到完整行程，全部完成后继续"
                prompt_progress = 65
            elif "provided calibration file" in lowered:
                prompt_message = "发现已有校准：可继续使用，或选择重新校准"
                prompt_progress = 15
            remains_waiting = snapshot["state"] == "waiting_for_user" and not is_prompt
            self.repository.transition(
                job_id,
                "waiting_for_user" if is_prompt or remains_waiting else "running",
                message=(
                    prompt_message
                    if is_prompt
                    else str(snapshot["message"])
                    if remains_waiting
                    else line[:500]
                ),
                progress=prompt_progress if is_prompt else int(snapshot["progress"]),
                event_kind="user_prompt" if is_prompt else "hardware_log",
                payload={"raw": line[:2000], "requires_input": is_prompt},
            )

        try:
            self.repository.transition(
                job_id,
                "preparing",
                message=(
                    "正在启动隔离的模型训练任务"
                    if is_training
                    else "正在启动隔离的数据处理任务"
                    if is_derive
                    else "正在启动隔离的 LeRobot 硬件任务"
                ),
                progress=1,
            )
            if cancel_event.is_set():
                self.repository.transition(
                    job_id,
                    "cancelled",
                    message="任务在硬件进程启动前已取消",
                    level="warning",
                )
                return
            process = ManagedSubprocess(
                supervised_hardware_command(command),
                env=isolated_subprocess_environment(),
                on_log=record_log,
                interactive=interactive,
            )
            process.start()
            with self._lock:
                running = self._jobs.get(job_id)
                if running is not None:
                    running.process = process
            if cancel_event.is_set():
                process.cancel(grace_s=1.0)
            started_snapshot = self.repository.get_job(job_id)
            if started_snapshot["state"] == "preparing" and not cancel_event.is_set():
                self.repository.transition(
                    job_id,
                    "running",
                    message=(
                        "模型训练任务已启动"
                        if is_training
                        else "数据处理任务已启动"
                        if is_derive
                        else "LeRobot 硬件任务已启动"
                    ),
                    progress=5,
                )
            result = process.wait()
            if result.state == "cancelled" or cancel_event.is_set():
                terminal = "interrupted" if self._shutting_down.is_set() else "cancelled"
                message = "后端停止，硬件任务已中断" if terminal == "interrupted" else "硬件任务已安全停止"
                self.repository.transition(job_id, terminal, message=message, level="warning")
                if is_dataset_write:
                    self.dataset_index.update(dataset_id, status="interrupted")
                if is_training:
                    latest_checkpoint: str | None = None
                    with contextlib.suppress(Exception):
                        latest_checkpoint = str(self.model_index.discover_checkpoint(model_id))
                    self.model_index.update(
                        model_id,
                        status="interrupted",
                        latest_checkpoint=latest_checkpoint,
                        last_error="训练任务被中断",
                    )
                if is_inference:
                    self.inference_index.update(
                        inference_id, status="interrupted", last_error="推理任务被中断"
                    )
            elif result.state == "succeeded":
                self.repository.transition(
                    job_id,
                    "finalizing",
                    message=(
                        "正在确认模型检查点和可复现配置"
                        if is_training
                        else "正在确认派生数据集已经完整写入"
                        if is_derive
                        else "正在确认子进程已释放硬件"
                    ),
                    progress=99,
                )
                self.repository.transition(
                    job_id,
                    "succeeded",
                    message=(
                        "派生数据集任务已完成"
                        if is_derive
                        else "模型训练已完成，检查点可以用于推理"
                        if is_training
                        else "模型推理任务已结束并释放资源"
                        if is_inference
                        else "采集任务已完成并释放资源"
                        if is_capture
                        else "硬件任务已完成并释放资源"
                    ),
                    progress=100,
                )
            else:
                self.repository.transition(
                    job_id,
                    "failed",
                    message=(
                        "模型训练任务返回错误"
                        if is_training
                        else "派生数据集任务返回错误"
                        if is_derive
                        else "模型推理任务返回错误"
                        if is_inference
                        else "LeRobot 硬件任务返回错误"
                    ),
                    level="error",
                    error_code="hardware_process_failed",
                    error_message=f"return_code={result.return_code}",
                )
                if is_dataset_write:
                    self.dataset_index.update(
                        dataset_id,
                        status="failed",
                        last_error=f"数据写入进程退出码 {result.return_code}",
                    )
                if is_training:
                    self.model_index.update(
                        model_id,
                        status="failed",
                        last_error=f"训练进程退出码 {result.return_code}",
                    )
                if is_inference:
                    self.inference_index.update(
                        inference_id,
                        status="failed",
                        last_error=f"推理进程退出码 {result.return_code}",
                    )
        except Exception as exc:  # noqa: BLE001 - 硬件线程必须收敛为持久化终态
            snapshot = self.repository.get_job(job_id)
            if snapshot["state"] not in TERMINAL_JOB_STATES:
                self.repository.transition(
                    job_id,
                    "failed",
                    message=(
                        "模型训练任务启动或执行失败"
                        if is_training
                        else "数据处理任务启动或执行失败"
                        if is_derive
                        else "硬件任务启动或执行失败"
                    ),
                    progress=int(snapshot["progress"]),
                    level="error",
                    error_code="hardware_job_failed",
                    error_message=repr(exc),
                )
                if is_dataset_write:
                    self.dataset_index.update(dataset_id, status="failed", last_error=repr(exc))
                if is_training:
                    self.model_index.update(model_id, status="failed", last_error=repr(exc))
                if is_inference:
                    self.inference_index.update(inference_id, status="failed", last_error=repr(exc))
        finally:
            if process is not None and process.poll().state in {"running", "cancelling"}:
                process.cancel(grace_s=1.0)
            self.repository.release_resources(job_id)
            with self._lock:
                running = self._jobs.get(job_id)
            if self.camera_preview is not None and running is not None:
                self.camera_preview.release_reservation(running.camera_paths, job_id)
            spec_path = AppPaths.from_environment().capture_specs / f"{job_id}.json"
            spec_path.unlink(missing_ok=True)
            with self._lock:
                self._jobs.pop(job_id, None)
                self._numeric_calibration_live.pop(job_id, None)

    def send_input(self, job_id: str, action: str) -> dict[str, object]:
        allowed = {
            "continue": "",
            "recalibrate": "c",
            "begin_episode": "begin_episode",
            "finish_episode": "finish_episode",
            "discard_episode": "discard_episode",
            "stop_session": "stop_session",
            "begin_replay": "begin_replay",
            "stop_replay": "stop_replay",
            "begin_inference": "begin_inference",
            "stop_inference": "stop_inference",
        }
        if action not in allowed:
            raise HardwarePreflightError("不支持的交互动作")
        snapshot = self.repository.get_job(job_id)
        is_capture = snapshot["kind"] == "so101_capture"
        is_replay = snapshot["kind"] == "so101_replay"
        is_inference = snapshot["kind"] == "policy_inference"
        capture_actions = {"begin_episode", "finish_episode", "discard_episode", "stop_session"}
        replay_actions = {"begin_replay", "stop_replay"}
        inference_actions = {"begin_inference", "stop_inference"}
        if is_capture and action not in capture_actions:
            raise HardwarePreflightError("采集任务不支持这个交互动作")
        if is_replay and action not in replay_actions:
            raise HardwarePreflightError("回放任务不支持这个交互动作")
        if not is_capture and action in capture_actions:
            raise HardwarePreflightError("这个任务不是数据采集任务")
        if not is_replay and action in replay_actions:
            raise HardwarePreflightError("这个任务不是真机回放任务")
        if is_inference and action not in inference_actions:
            raise HardwarePreflightError("推理任务不支持这个交互动作")
        if not is_inference and action in inference_actions:
            raise HardwarePreflightError("这个任务不是模型推理任务")
        if not is_capture and not is_replay and not is_inference and snapshot["state"] != "waiting_for_user":
            raise HardwarePreflightError("当前任务没有等待交互确认")
        if is_capture and snapshot["state"] not in {"preparing", "running"}:
            raise HardwarePreflightError("当前采集任务不能再接收控制指令")
        if is_replay:
            if action == "begin_replay" and snapshot["state"] != "waiting_for_user":
                raise HardwarePreflightError("回放尚未完成起始姿态检查")
            if action == "stop_replay" and snapshot["state"] not in {
                "preparing",
                "waiting_for_user",
                "running",
            }:
                raise HardwarePreflightError("当前回放任务不能再接收停止指令")
        if is_inference:
            if action == "begin_inference" and snapshot["state"] != "waiting_for_user":
                raise HardwarePreflightError("推理任务尚未等待最终安全确认")
            if action == "stop_inference" and snapshot["state"] not in {
                "preparing",
                "waiting_for_user",
                "running",
            }:
                raise HardwarePreflightError("当前推理任务不能再接收停止指令")
        if action == "recalibrate":
            events = self.repository.list_events(job_id, after=0)
            latest_prompt = next(
                (event for event in reversed(events) if event["kind"] == "user_prompt"),
                None,
            )
            raw = str(latest_prompt["payload"].get("raw", "")) if latest_prompt else ""
            if "provided calibration file" not in raw.lower():
                raise HardwarePreflightError("当前提示不支持重新校准选项")
        with self._lock:
            running = self._jobs.get(job_id)
            process = running.process if running else None
        if process is None:
            raise HardwarePreflightError("任务尚未准备好或已经结束")
        try:
            process.send_input(allowed[action])
            next_state = "running" if action in {"begin_replay", "begin_inference"} else snapshot["state"]
            return self.repository.transition(
                job_id,
                next_state,
                message=(
                    "已发送采集控制指令"
                    if is_capture
                    else "已确认起始姿态，开始真机回放"
                    if action == "begin_replay"
                    else "已发送停止回放指令"
                    if action == "stop_replay"
                    else "已确认工作区安全，模型开始驱动机械臂"
                    if action == "begin_inference"
                    else "已发送停止推理指令"
                    if action == "stop_inference"
                    else "已收到你的确认，任务继续执行"
                ),
                progress=int(snapshot["progress"]),
                event_kind="user_input",
                payload={"action": action},
            )
        except (OSError, RuntimeError) as exc:
            current = self.repository.get_job(job_id)
            if current["state"] in TERMINAL_JOB_STATES or current["state"] == "finalizing":
                return current
            raise HardwarePreflightError("交互输入发送失败，请查看任务状态") from exc

    def send_numeric_calibration_command(
        self, job_id: str, command: Mapping[str, object]
    ) -> dict[str, object]:
        snapshot = self.repository.get_job(job_id)
        if snapshot["kind"] != "so101_numeric_calibrate":
            raise HardwarePreflightError("这个任务不是数值校准会话")
        if snapshot["state"] not in {"preparing", "running"}:
            raise HardwarePreflightError("当前数值校准会话不能接收操作")
        action = str(command.get("action", ""))
        if action not in {
            "snapshot",
            "capture_reference",
            "capture_endpoint",
            "capture_all_endpoints",
            "set_ranges",
            "save",
            "jog",
            "finish",
        }:
            raise HardwarePreflightError("不支持的数值校准操作")
        with self._lock:
            running = self._jobs.get(job_id)
            process = running.process if running else None
        if process is None:
            raise HardwarePreflightError("数值校准进程仍在连接舵机，请稍后重试")
        try:
            process.send_input(
                json.dumps(command, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            )
        except (OSError, RuntimeError) as exc:
            current = self.repository.get_job(job_id)
            if current["state"] in TERMINAL_JOB_STATES or current["state"] == "finalizing":
                return current
            raise HardwarePreflightError("数值校准命令发送失败，请查看任务状态") from exc
        return self.repository.transition(
            job_id,
            snapshot["state"],
            message="已发送数值校准操作，正在等待舵机响应",
            progress=int(snapshot["progress"]),
            event_kind="numeric_calibration_command",
            payload={"action": action},
        )

    def request_cancel(self, job_id: str) -> dict[str, object]:
        snapshot = self.repository.request_cancel(job_id)
        with self._lock:
            running = self._jobs.get(job_id)
        if running is not None:
            running.cancel_event.set()
            if running.process is not None:
                running.process.cancel(grace_s=1.0)
        return snapshot

    def shutdown(self, *, timeout_s: float = 3.0) -> None:
        self._shutting_down.set()
        with self._lock:
            running = tuple(self._jobs.values())
        for item in running:
            item.cancel_event.set()
            if item.process is not None:
                item.process.cancel(grace_s=1.0)
        deadline = time.monotonic() + max(timeout_s, 0.1)
        for item in running:
            item.thread.join(timeout=max(0, deadline - time.monotonic()))

    def is_running(self, job_id: str) -> bool:
        with self._lock:
            item = self._jobs.get(job_id)
            return bool(item and item.thread.is_alive())
