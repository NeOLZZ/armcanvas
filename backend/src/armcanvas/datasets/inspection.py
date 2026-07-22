from __future__ import annotations

import json
import math
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from armcanvas.datasets.index import DatasetIndex
from armcanvas.domain.capture import DatasetInspectionError

ReviewLabel = Literal["keep", "discard", "pending"]
REVIEWS_NAME = "armcanvas-reviews.json"


def _safe_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, json.JSONDecodeError) as exc:
        raise DatasetInspectionError(f"无法读取 LeRobot 元数据：{path.name}") from exc
    if not isinstance(value, dict):
        raise DatasetInspectionError(f"LeRobot 元数据格式不正确：{path.name}")
    return value


def _plain(value: object) -> object:
    if hasattr(value, "tolist"):
        return value.tolist()  # type: ignore[union-attr]
    return value


class DatasetInspectionService:
    def __init__(self, index: DatasetIndex) -> None:
        self.index = index

    def _context(self, dataset_id: str) -> tuple[dict[str, object], Path, dict[str, Any]]:
        dataset = self.index.get(dataset_id)
        root = Path(str(dataset["root"])).resolve(strict=False)
        expected = (self.index.paths.datasets / dataset_id / "dataset").resolve(strict=False)
        if root != expected:
            raise DatasetInspectionError("数据集根目录不在 ArmCanvas 隔离目录中")
        info = _safe_json(root / "meta" / "info.json")
        return dataset, root, info

    @staticmethod
    def _reviews_path(root: Path) -> Path:
        return root.parent / REVIEWS_NAME

    def _reviews(self, root: Path) -> dict[str, dict[str, str]]:
        path = self._reviews_path(root)
        if not path.exists():
            return {}
        value = _safe_json(path)
        reviews = value.get("episodes", {})
        return reviews if isinstance(reviews, dict) else {}

    @staticmethod
    def _episode_rows(root: Path) -> list[dict[str, Any]]:
        try:
            import pyarrow.parquet as pq
        except ImportError as exc:
            raise DatasetInspectionError("当前环境缺少 PyArrow，不能读取 episode 索引") from exc
        rows: list[dict[str, Any]] = []
        for path in sorted((root / "meta" / "episodes").glob("*/*.parquet")):
            schema_names = pq.read_schema(path).names
            columns = [
                name
                for name in schema_names
                if name in {"episode_index", "tasks", "length", "dataset_from_index", "dataset_to_index"}
                or name.startswith("data/")
                or (name.startswith("videos/") and not name.startswith("videos/stats"))
            ]
            rows.extend(pq.read_table(path, columns=columns).to_pylist())
        if not rows:
            raise DatasetInspectionError("数据集没有可读取的 episode 元数据")
        return sorted(rows, key=lambda row: int(row["episode_index"]))

    def list_episodes(self, dataset_id: str) -> dict[str, object]:
        dataset, root, info = self._context(dataset_id)
        reviews = self._reviews(root)
        features = info.get("features", {})
        video_keys = [
            key
            for key, feature in features.items()
            if isinstance(feature, dict) and feature.get("dtype") == "video"
        ]
        bindings: dict[str, str] = {}
        for binding in dataset.get("camera_bindings", []):
            if not isinstance(binding, dict):
                continue
            bindings[str(binding.get("feature_key"))] = str(binding.get("name"))
            if binding.get("depth_feature_key"):
                bindings[str(binding["depth_feature_key"])] = f"{binding.get('name')} · 深度"
        fps = int(info.get("fps", 0))
        items: list[dict[str, object]] = []
        for row in self._episode_rows(root):
            episode_index = int(row["episode_index"])
            review = reviews.get(str(episode_index), {})
            streams = []
            for key in video_keys:
                prefix = f"videos/{key}/"
                if f"{prefix}chunk_index" not in row:
                    continue
                streams.append(
                    {
                        "key": key,
                        "name": bindings.get(key, key.removeprefix("observation.images.")),
                        "from_timestamp": float(row[f"{prefix}from_timestamp"]),
                        "to_timestamp": float(row[f"{prefix}to_timestamp"]),
                    }
                )
            length = int(row["length"])
            items.append(
                {
                    "episode_index": episode_index,
                    "length": length,
                    "duration_s": length / fps if fps else 0,
                    "tasks": [str(item) for item in row.get("tasks", [])],
                    "label": review.get("label", "pending"),
                    "note": review.get("note", ""),
                    "video_streams": streams,
                }
            )
        counts = {label: 0 for label in ("keep", "discard", "pending")}
        for item in items:
            counts[str(item["label"])] += 1
        return {"dataset_id": dataset_id, "fps": fps, "items": items, "review_counts": counts}

    def review_episode(
        self,
        dataset_id: str,
        episode_index: int,
        *,
        label: ReviewLabel,
        note: str,
    ) -> dict[str, object]:
        _, root, _ = self._context(dataset_id)
        rows = self._episode_rows(root)
        if episode_index not in {int(row["episode_index"]) for row in rows}:
            raise DatasetInspectionError("episode 编号超出数据集范围")
        reviews = self._reviews(root)
        reviews[str(episode_index)] = {"label": label, "note": note.strip()}
        path = self._reviews_path(root)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_text(
            json.dumps({"schema_version": 1, "episodes": reviews}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
        listing = self.list_episodes(dataset_id)
        items = listing.get("items")
        if not isinstance(items, list):
            raise DatasetInspectionError("episode 列表格式不正确")
        return next(
            item for item in items if isinstance(item, dict) and item.get("episode_index") == episode_index
        )

    def timeline(self, dataset_id: str, episode_index: int, max_points: int) -> dict[str, object]:
        _, root, info = self._context(dataset_id)
        rows = self._episode_rows(root)
        row = next(
            (item for item in rows if int(item["episode_index"]) == episode_index),
            None,
        )
        if row is None:
            raise DatasetInspectionError("episode 编号超出数据集范围")
        data_template = str(
            info.get("data_path", "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet")
        )
        data_path = root / data_template.format(
            chunk_index=int(row["data/chunk_index"]),
            file_index=int(row["data/file_index"]),
        )
        try:
            import pyarrow.compute as pc
            import pyarrow.parquet as pq
        except ImportError as exc:
            raise DatasetInspectionError("当前环境缺少 PyArrow，不能读取时间轴") from exc
        schema_names = pq.read_schema(data_path).names
        columns = [
            key
            for key in ("episode_index", "timestamp", "observation.state", "action")
            if key in schema_names
        ]
        table = pq.read_table(data_path, columns=columns)
        table = table.filter(pc.equal(table["episode_index"], episode_index))
        if table.num_rows == 0:
            raise DatasetInspectionError("episode 数据文件中没有对应帧")
        stride = max(1, math.ceil(table.num_rows / max(2, min(max_points, 2000))))
        selected = range(0, table.num_rows, stride)
        timestamps = table["timestamp"].to_pylist() if "timestamp" in table.column_names else []
        origin = float(timestamps[0]) if timestamps else 0.0
        state_values = (
            table["observation.state"].to_pylist()
            if "observation.state" in table.column_names
            else [None] * table.num_rows
        )
        action_values = (
            table["action"].to_pylist() if "action" in table.column_names else [None] * table.num_rows
        )
        samples = [
            {
                "t": round(
                    (float(timestamps[index]) - origin) if timestamps else index / int(info["fps"]), 6
                ),
                "state": _plain(state_values[index]),
                "action": _plain(action_values[index]),
            }
            for index in selected
        ]
        features = info.get("features", {})
        return {
            "dataset_id": dataset_id,
            "episode_index": episode_index,
            "fps": int(info["fps"]),
            "total_frames": table.num_rows,
            "sampled_frames": len(samples),
            "state_names": list(features.get("observation.state", {}).get("names", [])),
            "action_names": list(features.get("action", {}).get("names", [])),
            "samples": samples,
        }

    def video_file(self, dataset_id: str, episode_index: int, key: str) -> Path:
        _, root, info = self._context(dataset_id)
        rows = self._episode_rows(root)
        row = next(
            (item for item in rows if int(item["episode_index"]) == episode_index),
            None,
        )
        features = info.get("features", {})
        if row is None or key not in features or features[key].get("dtype") != "video":
            raise DatasetInspectionError("没有找到这个 episode 的视频流")
        template = info.get("video_path")
        if not isinstance(template, str):
            raise DatasetInspectionError("数据集没有视频路径模板")
        path = root / template.format(
            video_key=key,
            chunk_index=int(row[f"videos/{key}/chunk_index"]),
            file_index=int(row[f"videos/{key}/file_index"]),
        )
        resolved = path.resolve(strict=True)
        if root not in resolved.parents or resolved.suffix.lower() != ".mp4":
            raise DatasetInspectionError("视频路径越过了数据集目录")
        return resolved

    def schema_report(self, dataset_id: str) -> dict[str, object]:
        dataset, root, info = self._context(dataset_id)
        features = info.get("features", {})
        expected_names = [
            "shoulder_pan.pos",
            "shoulder_lift.pos",
            "elbow_flex.pos",
            "wrist_flex.pos",
            "wrist_roll.pos",
            "gripper.pos",
        ]
        checks = []

        def add(code: str, title: str, passed: bool, summary: str) -> None:
            checks.append({"code": code, "title": title, "passed": passed, "summary": summary})

        add(
            "metadata.version",
            "LeRobotDataset 版本",
            str(info.get("codebase_version", "")).startswith("v3."),
            f"数据格式 {info.get('codebase_version', '未知')}",
        )
        add(
            "robot.type",
            "机器人类型",
            info.get("robot_type") == "so_follower",
            f"记录类型 {info.get('robot_type', '未知')}，回放目标为 so_follower",
        )
        action_names = list(features.get("action", {}).get("names", []))
        add(
            "action.schema",
            "动作关节 schema",
            action_names == expected_names,
            "六关节名称和顺序一致" if action_names == expected_names else "动作关节名称或顺序不一致",
        )
        add(
            "files.metadata",
            "episode 元数据",
            (root / "meta" / "episodes").is_dir(),
            "episode 元数据目录存在" if (root / "meta" / "episodes").is_dir() else "缺少 episode 元数据",
        )
        return {
            "dataset_id": dataset_id,
            "profile_id": dataset["profile_id"],
            "compatible": all(bool(check["passed"]) for check in checks),
            "checks": checks,
        }
