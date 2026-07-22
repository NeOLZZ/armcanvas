from __future__ import annotations

import json
from pathlib import Path

import pytest

from armcanvas.datasets.index import DatasetIndex
from armcanvas.datasets.inspection import DatasetInspectionService
from armcanvas.domain.capture import DatasetInspectionError
from armcanvas.paths import AppPaths


def _dataset(tmp_path: Path) -> tuple[DatasetIndex, dict[str, object], Path]:
    paths = AppPaths(
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        config=tmp_path / "config",
        logs=tmp_path / "data/logs",
        outputs=tmp_path / "data/outputs",
    )
    index = DatasetIndex(paths)
    dataset = index.create(
        recipe={
            "id": "recipe-id",
            "repo_id": "tester/review-source",
            "task": "抓起方块",
            "profile_id": "profile-id",
        }
    )
    root = Path(str(dataset["root"]))
    (root / "meta").mkdir(parents=True)
    (root / "meta/info.json").write_text(
        json.dumps(
            {
                "codebase_version": "v3.0",
                "robot_type": "so_follower",
                "fps": 30,
                "video_path": "videos/{video_key}/chunk-{chunk_index:03d}/file-{file_index:03d}.mp4",
                "features": {
                    "observation.state": {
                        "names": [
                            "shoulder_pan.pos",
                            "shoulder_lift.pos",
                            "elbow_flex.pos",
                            "wrist_flex.pos",
                            "wrist_roll.pos",
                            "gripper.pos",
                        ]
                    },
                    "action": {
                        "names": [
                            "shoulder_pan.pos",
                            "shoulder_lift.pos",
                            "elbow_flex.pos",
                            "wrist_flex.pos",
                            "wrist_roll.pos",
                            "gripper.pos",
                        ]
                    },
                    "observation.images.camera_0": {"dtype": "video"},
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "meta/episodes").mkdir()
    index.update(
        str(dataset["id"]),
        status="ready",
        num_episodes=2,
        camera_bindings=[
            {
                "config_id": "camera-id",
                "feature_key": "observation.images.camera_0",
                "name": "前视相机",
                "path": "/dev/video0",
                "width": 640,
                "height": 480,
                "fps": 30,
            }
        ],
    )
    return index, index.get(str(dataset["id"])), root


def _rows() -> list[dict[str, object]]:
    return [
        {
            "episode_index": index,
            "tasks": ["抓起方块"],
            "length": 90,
            "videos/observation.images.camera_0/chunk_index": 0,
            "videos/observation.images.camera_0/file_index": 0,
            "videos/observation.images.camera_0/from_timestamp": float(index * 3),
            "videos/observation.images.camera_0/to_timestamp": float((index + 1) * 3),
        }
        for index in range(2)
    ]


def test_review_labels_are_atomic_and_do_not_modify_source_dataset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index, dataset, root = _dataset(tmp_path)
    inspection = DatasetInspectionService(index)
    monkeypatch.setattr(inspection, "_episode_rows", lambda _root: _rows())

    reviewed = inspection.review_episode(str(dataset["id"]), 0, label="keep", note="动作完整")
    listing = inspection.list_episodes(str(dataset["id"]))

    assert reviewed["label"] == "keep"
    assert listing["review_counts"] == {"keep": 1, "discard": 0, "pending": 1}
    assert (root.parent / "armcanvas-reviews.json").is_file()
    assert not list(root.parent.glob("*.tmp"))
    assert not (root / "armcanvas-reviews.json").exists()


def test_schema_report_blocks_wrong_action_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    index, dataset, root = _dataset(tmp_path)
    info_path = root / "meta/info.json"
    info = json.loads(info_path.read_text(encoding="utf-8"))
    info["features"]["action"]["names"] = list(reversed(info["features"]["action"]["names"]))
    info_path.write_text(json.dumps(info), encoding="utf-8")
    inspection = DatasetInspectionService(index)
    monkeypatch.setattr(inspection, "_episode_rows", lambda _root: _rows())

    report = inspection.schema_report(str(dataset["id"]))

    assert report["compatible"] is False
    assert next(check for check in report["checks"] if check["code"] == "action.schema")["passed"] is False


def test_video_path_must_stay_inside_dataset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    index, dataset, root = _dataset(tmp_path)
    inspection = DatasetInspectionService(index)
    rows = _rows()
    rows[0]["videos/observation.images.camera_0/chunk_index"] = -999
    monkeypatch.setattr(inspection, "_episode_rows", lambda _root: rows)

    with pytest.raises((DatasetInspectionError, FileNotFoundError)):
        inspection.video_file(str(dataset["id"]), 0, "observation.images.camera_0")
