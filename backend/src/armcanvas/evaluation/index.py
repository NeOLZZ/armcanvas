from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from armcanvas.domain.training import EvaluationNotFoundError, UnsafeTrainingConfigurationError
from armcanvas.paths import AppPaths

MANIFEST_NAME = "armcanvas-evaluation.json"


def _now_text() -> str:
    return datetime.now(UTC).isoformat()


class EvaluationIndex:
    def __init__(self, paths: AppPaths | None = None) -> None:
        self.paths = paths or AppPaths.from_environment()
        self.paths.ensure()

    def _container(self, evaluation_id: str) -> Path:
        try:
            normalized = str(uuid.UUID(evaluation_id))
        except ValueError as exc:
            raise EvaluationNotFoundError(evaluation_id) from exc
        container = (self.paths.evaluations / normalized).resolve(strict=False)
        if container.parent != self.paths.evaluations.resolve(strict=False):
            raise EvaluationNotFoundError(evaluation_id)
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

    def create(
        self,
        *,
        model: Mapping[str, object],
        profile_id: str,
        dataset_id: str,
        task: str,
        num_episodes: int,
        episode_duration_s: int,
        reset_duration_s: int,
    ) -> dict[str, object]:
        evaluation_id = str(uuid.uuid4())
        now = _now_text()
        manifest: dict[str, object] = {
            "schema_version": 1,
            "id": evaluation_id,
            "model_id": model["id"],
            "profile_id": profile_id,
            "dataset_id": dataset_id,
            "task": task,
            "num_episodes": num_episodes,
            "episode_duration_s": episode_duration_s,
            "reset_duration_s": reset_duration_s,
            "status": "preparing",
            "results": [],
            "success_rate": None,
            "last_job_id": None,
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        }
        self._write(self._container(evaluation_id), manifest)
        return self.get(evaluation_id)

    def get(self, evaluation_id: str) -> dict[str, object]:
        container = self._container(evaluation_id)
        try:
            value = json.loads((container / MANIFEST_NAME).read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
            raise EvaluationNotFoundError(evaluation_id) from exc
        if not isinstance(value, dict) or value.get("id") != evaluation_id:
            raise EvaluationNotFoundError(evaluation_id)
        return value

    def list(self) -> list[dict[str, object]]:
        items = []
        for child in self.paths.evaluations.iterdir():
            if not child.is_dir() or child.is_symlink():
                continue
            try:
                items.append(self.get(child.name))
            except EvaluationNotFoundError:
                continue
        return sorted(items, key=lambda item: str(item["created_at"]), reverse=True)

    def update(self, evaluation_id: str, **changes: object) -> dict[str, object]:
        container = self._container(evaluation_id)
        manifest = self.get(evaluation_id)
        immutable = {"id", "created_at", "schema_version"}
        if immutable.intersection(changes):
            raise UnsafeTrainingConfigurationError("不能修改评估清单中的固定字段")
        manifest.update(changes)
        manifest["updated_at"] = _now_text()
        self._write(container, manifest)
        return self.get(evaluation_id)

    def record_result(
        self, evaluation_id: str, episode_index: int, *, success: bool, note: str
    ) -> dict[str, object]:
        manifest = self.get(evaluation_id)
        if episode_index < 0 or episode_index >= int(manifest["num_episodes"]):
            raise UnsafeTrainingConfigurationError("评估 episode 编号超出范围")
        results = [item for item in manifest["results"] if item["episode_index"] != episode_index]
        results.append({"episode_index": episode_index, "success": success, "note": note.strip()})
        results.sort(key=lambda item: item["episode_index"])
        successes = sum(1 for item in results if item["success"])
        return self.update(
            evaluation_id,
            results=results,
            success_rate=successes / len(results) if results else None,
        )
