from __future__ import annotations

import json
import os
import shutil
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from armcanvas.domain.capture import DatasetNotFoundError, UnsafeCaptureConfigurationError
from armcanvas.paths import AppPaths

MANIFEST_NAME = "armcanvas-manifest.json"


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


class DatasetIndex:
    def __init__(self, paths: AppPaths | None = None) -> None:
        self.paths = paths or AppPaths.from_environment()
        self.paths.ensure()

    def _root_for(self, dataset_id: str) -> Path:
        try:
            normalized = str(uuid.UUID(dataset_id))
        except ValueError as exc:
            raise DatasetNotFoundError(dataset_id) from exc
        root = (self.paths.datasets / normalized).resolve(strict=False)
        if root.parent != self.paths.datasets.resolve(strict=False):
            raise DatasetNotFoundError(dataset_id)
        return root

    @staticmethod
    def _read_manifest(root: Path) -> dict[str, Any]:
        manifest_path = root / MANIFEST_NAME
        try:
            raw = manifest_path.read_text(encoding="utf-8")
            value = json.loads(raw)
        except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
            raise DatasetNotFoundError(root.name) from exc
        if not isinstance(value, dict) or value.get("id") != root.name:
            raise DatasetNotFoundError(root.name)
        return value

    @staticmethod
    def _write_manifest(root: Path, manifest: Mapping[str, object]) -> None:
        root.mkdir(parents=True, exist_ok=True)
        temporary = root / f".{MANIFEST_NAME}.{uuid.uuid4().hex}.tmp"
        temporary.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(root / MANIFEST_NAME)

    def create(self, *, recipe: Mapping[str, object]) -> dict[str, object]:
        dataset_id = str(uuid.uuid4())
        container = self._root_for(dataset_id)
        dataset_root = container / "dataset"
        now = _now_text()
        manifest: dict[str, object] = {
            "schema_version": 1,
            "id": dataset_id,
            "repo_id": recipe["repo_id"],
            "root": str(dataset_root),
            "task": recipe["task"],
            "profile_id": recipe["profile_id"],
            "recipe_id": recipe["id"],
            "status": "preparing",
            "num_episodes": 0,
            "num_frames": 0,
            "created_at": now,
            "updated_at": now,
            "last_job_id": None,
            "hub_url": None,
            "last_error": None,
            "camera_bindings": [],
            "last_session_planned_episodes": 0,
            "last_session_saved_episodes": 0,
        }
        self._write_manifest(container, manifest)
        return self.get(dataset_id)

    def create_derived(
        self,
        *,
        source: Mapping[str, object],
        repo_id: str,
        derivation: Mapping[str, object],
    ) -> dict[str, object]:
        dataset_id = str(uuid.uuid4())
        container = self._root_for(dataset_id)
        now = _now_text()
        manifest: dict[str, object] = {
            "schema_version": 1,
            "id": dataset_id,
            "repo_id": repo_id,
            "root": str(container / "dataset"),
            "task": source["task"],
            "profile_id": source["profile_id"],
            "recipe_id": source["recipe_id"],
            "status": "preparing",
            "num_episodes": 0,
            "num_frames": 0,
            "created_at": now,
            "updated_at": now,
            "last_job_id": None,
            "hub_url": None,
            "last_error": None,
            "camera_bindings": source.get("camera_bindings", []),
            "last_session_planned_episodes": 0,
            "last_session_saved_episodes": 0,
            "source_dataset_id": source["id"],
            "derivation": dict(derivation),
        }
        self._write_manifest(container, manifest)
        return self.get(dataset_id)

    def update(self, dataset_id: str, **changes: object) -> dict[str, object]:
        root = self._root_for(dataset_id)
        manifest = self._read_manifest(root)
        immutable = {"id", "root", "created_at", "schema_version"}
        if immutable.intersection(changes):
            raise UnsafeCaptureConfigurationError("不能修改数据集清单中的固定字段")
        manifest.update(changes)
        manifest["updated_at"] = _now_text()
        self._write_manifest(root, manifest)
        return self.get(dataset_id)

    def get(self, dataset_id: str) -> dict[str, object]:
        root = self._root_for(dataset_id)
        manifest = self._read_manifest(root)
        manifest["size_bytes"] = _directory_size(root)
        return manifest

    def list(self) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        for child in self.paths.datasets.iterdir():
            if not child.is_dir() or child.is_symlink():
                continue
            try:
                items.append(self.get(child.name))
            except DatasetNotFoundError:
                continue
        return sorted(items, key=lambda item: str(item["created_at"]), reverse=True)

    def disk_free_bytes(self) -> int:
        return shutil.disk_usage(self.paths.datasets).free
