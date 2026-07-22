from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppPaths:
    data: Path
    cache: Path
    config: Path
    logs: Path
    outputs: Path

    @property
    def datasets(self) -> Path:
        return self.data / "datasets"

    @property
    def capture_specs(self) -> Path:
        return self.outputs / "capture-specs"

    @property
    def models(self) -> Path:
        return self.data / "models"

    @property
    def evaluations(self) -> Path:
        return self.data / "evaluations"

    @property
    def diagnostics(self) -> Path:
        return self.outputs / "diagnostics"

    @classmethod
    def from_environment(cls) -> AppPaths:
        home = Path.home()
        data = Path(os.environ.get("ARMCANVAS_DATA_HOME", home / ".local/share/armcanvas")).expanduser()
        cache = Path(os.environ.get("ARMCANVAS_CACHE_HOME", home / ".cache/armcanvas")).expanduser()
        config = Path(os.environ.get("ARMCANVAS_CONFIG_HOME", home / ".config/armcanvas")).expanduser()
        return cls(data=data, cache=cache, config=config, logs=data / "logs", outputs=data / "outputs")

    def ensure(self) -> None:
        for path in (
            self.data,
            self.cache,
            self.config,
            self.logs,
            self.outputs,
            self.datasets,
            self.capture_specs,
            self.models,
            self.evaluations,
            self.diagnostics,
        ):
            path.mkdir(parents=True, exist_ok=True)


def default_forbidden_lerobot_roots() -> tuple[Path, ...]:
    """返回不允许作为运行时依赖来源的本地源码目录。"""

    configured = os.environ.get("ARMCANVAS_FORBIDDEN_LEROBOT_ROOTS")
    if configured:
        candidates = (Path(item).expanduser() for item in configured.split(os.pathsep) if item.strip())
    else:
        candidates = (Path.home() / "lerobot",)
    return tuple(path.resolve(strict=False) for path in candidates)


def isolated_subprocess_environment(paths: AppPaths | None = None) -> dict[str, str]:
    """为 LeRobot 子进程生成隔离目录，避免污染用户已有缓存。"""

    paths = paths or AppPaths.from_environment()
    paths.ensure()
    env = os.environ.copy()
    env["HF_HOME"] = str(paths.cache / "huggingface")
    env["HF_LEROBOT_HOME"] = str(paths.data / "lerobot")
    env["TORCH_HOME"] = str(paths.cache / "torch")
    env["WANDB_DIR"] = str(paths.data / "wandb")
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    env.pop("PYTHONPATH", None)
    return env
