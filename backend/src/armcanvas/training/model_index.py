from __future__ import annotations

import json
import os
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from armcanvas.domain.training import ModelNotFoundError, UnsafeTrainingConfigurationError
from armcanvas.paths import AppPaths

MANIFEST_NAME = "armcanvas-model.json"


def _now_text() -> str:
    return datetime.now(UTC).isoformat()


def _directory_size(path: Path) -> int:
    total = 0
    for root, directories, files in os.walk(path, followlinks=False):
        directories[:] = [name for name in directories if not (Path(root) / name).is_symlink()]
        for name in files:
            candidate = Path(root) / name
            if not candidate.is_symlink():
                try:
                    total += candidate.stat().st_size
                except FileNotFoundError:
                    continue
    return total


class ModelIndex:
    def __init__(self, paths: AppPaths | None = None) -> None:
        self.paths = paths or AppPaths.from_environment()
        self.paths.ensure()

    def _container(self, model_id: str) -> Path:
        try:
            normalized = str(uuid.UUID(model_id))
        except ValueError as exc:
            raise ModelNotFoundError(model_id) from exc
        container = (self.paths.models / normalized).resolve(strict=False)
        if container.parent != self.paths.models.resolve(strict=False):
            raise ModelNotFoundError(model_id)
        return container

    @staticmethod
    def _write(container: Path, manifest: Mapping[str, object]) -> None:
        container.mkdir(parents=True, exist_ok=True)
        target = container / MANIFEST_NAME
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)

    def create(self, *, recipe: Mapping[str, object], dataset: Mapping[str, object]) -> dict[str, object]:
        model_id = str(uuid.uuid4())
        container = self._container(model_id)
        now = _now_text()
        manifest: dict[str, object] = {
            "schema_version": 1,
            "id": model_id,
            "name": recipe["name"],
            "training_recipe_id": recipe["id"],
            "dataset_id": dataset["id"],
            "dataset_repo_id": dataset["repo_id"],
            "profile_id": dataset["profile_id"],
            "policy_type": recipe["policy_type"],
            "status": "preparing",
            "output_dir": str(container / "run"),
            "resolved_config_path": str(container / "resolved-config.json"),
            "latest_checkpoint": None,
            "metrics": {},
            "hub_url": (
                f"https://huggingface.co/{recipe['model_repo_id']}"
                if recipe.get("push_to_hub") and recipe.get("model_repo_id")
                else None
            ),
            "last_job_id": None,
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        }
        self._write(container, manifest)
        return self.get(model_id)

    def get(self, model_id: str) -> dict[str, object]:
        container = self._container(model_id)
        try:
            value = json.loads((container / MANIFEST_NAME).read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
            raise ModelNotFoundError(model_id) from exc
        if not isinstance(value, dict) or value.get("id") != model_id:
            raise ModelNotFoundError(model_id)
        value["size_bytes"] = _directory_size(container)
        return value

    def list(self) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        for child in self.paths.models.iterdir():
            if not child.is_dir() or child.is_symlink():
                continue
            try:
                items.append(self.get(child.name))
            except ModelNotFoundError:
                continue
        return sorted(items, key=lambda item: str(item["created_at"]), reverse=True)

    def update(self, model_id: str, **changes: object) -> dict[str, object]:
        container = self._container(model_id)
        manifest = self.get(model_id)
        manifest.pop("size_bytes", None)
        immutable = {"id", "output_dir", "created_at", "schema_version"}
        if immutable.intersection(changes):
            raise UnsafeTrainingConfigurationError("不能修改模型清单中的固定字段")
        manifest.update(changes)
        manifest["updated_at"] = _now_text()
        self._write(container, manifest)
        return self.get(model_id)

    def latest_checkpoint(self, model_id: str) -> Path:
        model = self.get(model_id)
        candidate = model.get("latest_checkpoint")
        if not candidate:
            candidate = Path(str(model["output_dir"])) / "checkpoints" / "last" / "pretrained_model"
        path = Path(str(candidate)).resolve(strict=True)
        container = self._container(model_id)
        if container not in path.parents or not (path / "config.json").is_file():
            raise UnsafeTrainingConfigurationError("模型没有可用于推理的完整检查点")
        return path

    def discover_checkpoint(self, model_id: str) -> Path:
        model = self.get(model_id)
        output = Path(str(model["output_dir"]))
        preferred = output / "checkpoints" / "last" / "pretrained_model"
        candidates = [preferred, *sorted(output.glob("checkpoints/*/pretrained_model"), reverse=True)]
        for candidate in candidates:
            try:
                resolved = candidate.resolve(strict=True)
            except FileNotFoundError:
                continue
            if (resolved / "config.json").is_file() and self._container(model_id) in resolved.parents:
                return resolved
        raise UnsafeTrainingConfigurationError("训练输出中没有发现完整检查点")
