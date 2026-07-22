from __future__ import annotations

import argparse
import json
import re
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from armcanvas.compat.guard import assert_safe_lerobot_installation
from armcanvas.paths import AppPaths, isolated_subprocess_environment

MARKER = "__ARMCANVAS_TRAINING__"
METRIC_RE = re.compile(
    r"step:(?P<step>[0-9.]+[KMB]?)\s+.*?loss:(?P<loss>[-+0-9.eE]+)\s+"
    r"grdn:(?P<grad>[-+0-9.eE]+)\s+lr:(?P<lr>[-+0-9.eE]+)"
)


def _emit(event: str, **payload: object) -> None:
    print(
        MARKER + json.dumps({"event": event, **payload}, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


def _number(value: str) -> int:
    suffixes = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}
    suffix = value[-1]
    return int(float(value[:-1]) * suffixes[suffix]) if suffix in suffixes else int(float(value))


def _load_spec(path: Path) -> dict[str, Any]:
    allowed = AppPaths.from_environment().capture_specs.resolve(strict=False)
    resolved = path.resolve(strict=True)
    if resolved.parent != allowed or resolved.suffix != ".json":
        raise ValueError("训练任务配置不在 ArmCanvas 隔离目录中")
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("训练任务配置格式不正确")
    return value


def _validate_roots(spec: dict[str, Any], paths: AppPaths) -> tuple[Path, Path]:
    dataset_root = Path(str(spec["dataset_root"])).resolve(strict=True)
    expected_dataset = (paths.datasets / str(spec["dataset_id"]) / "dataset").resolve(strict=True)
    if dataset_root != expected_dataset:
        raise ValueError("训练数据不在 ArmCanvas 隔离目录中")
    output = Path(str(spec["output_dir"])).resolve(strict=False)
    model_container = (paths.models / str(spec["model_id"])).resolve(strict=False)
    if output.parent != model_container:
        raise ValueError("模型输出不在 ArmCanvas 隔离目录中")
    return dataset_root, output


def _command(spec: dict[str, Any], dataset_root: Path, output: Path) -> tuple[str, ...]:
    recipe = spec["recipe"]
    resume_config = spec.get("resume_config")
    arguments = [str(Path(sys.executable).resolve(strict=False)), "-m", "lerobot.scripts.lerobot_train"]
    if resume_config:
        config_path = Path(str(resume_config)).resolve(strict=True)
        model_container = (AppPaths.from_environment().models / str(spec["model_id"])).resolve(strict=False)
        if model_container not in config_path.parents or config_path.name != "train_config.json":
            raise ValueError("恢复配置不属于当前模型")
        arguments.extend((f"--config_path={config_path}", "--resume=true"))
    else:
        pretrained = recipe.get("pretrained_model")
        arguments.append(
            f"--policy.path={pretrained}" if pretrained else f"--policy.type={recipe['policy_type']}"
        )
        arguments.extend(
            (
                f"--dataset.repo_id={spec['dataset_repo_id']}",
                f"--dataset.root={dataset_root}",
                f"--output_dir={output}",
                f"--job_name=armcanvas-{str(spec['model_id'])[:8]}",
                "--env_eval_freq=0",
                "--save_checkpoint=true",
            )
        )
    arguments.extend(
        (
            f"--steps={recipe['steps']}",
            f"--batch_size={recipe['batch_size']}",
            f"--save_freq={recipe['save_freq']}",
            f"--log_freq={recipe['log_freq']}",
            f"--num_workers={recipe['num_workers']}",
            f"--persistent_workers={'true' if int(recipe['num_workers']) > 0 else 'false'}",
            f"--policy.device={recipe['device']}",
            f"--policy.use_amp={'true' if recipe['use_amp'] else 'false'}",
            f"--policy.push_to_hub={'true' if recipe['push_to_hub'] else 'false'}",
            f"--wandb.enable={'true' if recipe['wandb_enabled'] else 'false'}",
            f"--wandb.project={recipe['wandb_project']}",
        )
    )
    if recipe.get("model_repo_id"):
        arguments.append(f"--policy.repo_id={recipe['model_repo_id']}")
    if recipe.get("peft_enabled"):
        arguments.extend(("--peft.method_type=LORA", f"--peft.r={recipe['peft_rank']}"))
    return tuple(arguments)


def _checkpoint(output: Path) -> Path | None:
    candidates = [
        output / "checkpoints" / "last" / "pretrained_model",
        *sorted(output.glob("checkpoints/*/pretrained_model"), reverse=True),
    ]
    for candidate in candidates:
        try:
            resolved = candidate.resolve(strict=True)
        except FileNotFoundError:
            continue
        if output.resolve(strict=False) in resolved.parents and (resolved / "config.json").is_file():
            return resolved
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas supervised LeRobot training worker")
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    spec = _load_spec(args.spec)
    paths = AppPaths.from_environment()
    dataset_root, output = _validate_roots(spec, paths)
    assert_safe_lerobot_installation()
    command = _command(spec, dataset_root, output)
    resolved_config = paths.models / str(spec["model_id"]) / "resolved-config.json"
    resolved_config.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "model_id": spec["model_id"],
                "dataset_id": spec["dataset_id"],
                "dataset_repo_id": spec["dataset_repo_id"],
                "recipe": spec["recipe"],
                "argv": list(command),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    _emit("starting", steps=spec["recipe"]["steps"], policy=spec["recipe"]["policy_type"])
    process: subprocess.Popen[str] | None = None
    stopping = threading.Event()

    def stop(_signum, _frame) -> None:
        stopping.set()
        if process is not None and process.poll() is None:
            process.send_signal(signal.SIGINT)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=isolated_subprocess_environment(paths),
    )
    assert process.stdout is not None
    for raw in process.stdout:
        line = raw.rstrip()
        if line:
            print(line, flush=True)
        match = METRIC_RE.search(line)
        if match:
            _emit(
                "metrics",
                step=_number(match.group("step")),
                steps=int(spec["recipe"]["steps"]),
                loss=float(match.group("loss")),
                grad_norm=float(match.group("grad")),
                learning_rate=float(match.group("lr")),
            )
        if "Checkpoint policy after step" in line:
            step_match = re.search(r"step\s+(\d+)", line)
            _emit("checkpoint", step=int(step_match.group(1)) if step_match else None)
    return_code = process.wait()
    checkpoint = _checkpoint(output)
    if stopping.is_set():
        raise KeyboardInterrupt
    if return_code != 0:
        raise RuntimeError(f"LeRobot 训练进程退出码 {return_code}")
    if checkpoint is None:
        raise RuntimeError("训练结束但没有找到完整检查点")
    _emit("completed", checkpoint=str(checkpoint))


if __name__ == "__main__":
    main()
