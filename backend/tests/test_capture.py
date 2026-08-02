from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from armcanvas.capture.worker import CaptureControl
from armcanvas.datasets.index import DatasetIndex
from armcanvas.domain.capture import estimate_capture_bytes
from armcanvas.paths import AppPaths


def _profile(client: TestClient) -> dict[str, object]:
    return client.post(
        "/api/v1/hardware/profiles",
        json={
            "name": "采集测试机械臂",
            "model": "so101",
            "kit_variant": "pro",
            "leader_port": "/dev/ttyACM0",
            "follower_port": "/dev/ttyACM1",
            "leader_voltage": 5,
            "follower_voltage": 12,
            "safety_confirmations": {
                "workspace_clear": True,
                "power_wiring_checked": True,
                "voltage_checked": True,
                "emergency_stop_ready": True,
            },
        },
    ).json()


def test_capture_recipe_and_estimate_are_persisted(app_client: TestClient) -> None:
    profile = _profile(app_client)
    camera = app_client.post(
        "/api/v1/hardware/cameras",
        json={
            "profile_id": profile["id"],
            "name": "前视相机",
            "path": "/dev/video0",
            "width": 640,
            "height": 480,
            "fps": 30,
            "fourcc": "MJPG",
            "rotation": 0,
        },
    ).json()
    response = app_client.post(
        "/api/v1/capture/recipes",
        json={
            "name": "抓取方块",
            "profile_id": profile["id"],
            "repo_id": "tester/pick-cube",
            "task": "抓起方块并放入盒子",
            "episode_count": 5,
            "episode_duration_s": 30,
            "reset_duration_s": 10,
            "fps": 30,
            "camera_ids": [camera["id"]],
            "push_to_hub": False,
            "hub_private": True,
        },
    )

    assert response.status_code == 201
    recipe = response.json()
    assert recipe["camera_ids"] == [camera["id"]]
    estimate = app_client.get(f"/api/v1/capture/recipes/{recipe['id']}/estimate")
    assert estimate.status_code == 200
    assert estimate.json()["estimated_bytes"] > 0
    assert estimate.json()["basis"]


def test_dataset_index_writes_an_atomic_armcanvas_manifest(tmp_path: Path) -> None:
    paths = AppPaths(
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        config=tmp_path / "config",
        logs=tmp_path / "data/logs",
        outputs=tmp_path / "data/outputs",
    )
    index = DatasetIndex(paths)
    created = index.create(
        recipe={
            "id": "recipe-id",
            "repo_id": "tester/pick-cube",
            "task": "抓起方块",
            "profile_id": "profile-id",
        }
    )
    updated = index.update(str(created["id"]), status="ready", num_episodes=2, num_frames=1800)

    assert updated["status"] == "ready"
    assert updated["num_episodes"] == 2
    container = Path(str(updated["root"])).parent
    assert (container / "armcanvas-manifest.json").is_file()
    assert not list(container.glob("*.tmp"))


def test_capture_controls_only_finish_or_discard_during_recording() -> None:
    control = CaptureControl()
    control.request("begin_episode")
    assert control.events["start_episode"] is False

    control.prepare_episode_start()
    control.request("begin_episode")
    assert control.consume_episode_start() is True

    control.request("finish_episode")
    assert control.events["exit_early"] is False

    control.set_stage("recording")
    control.request("discard_episode")
    assert control.events["rerecord_episode"] is True
    assert control.events["exit_early"] is True


def test_capture_estimate_grows_with_episode_count() -> None:
    cameras = [{"width": 640, "height": 480, "fps": 30}]
    one = estimate_capture_bytes(cameras=cameras, episode_count=1, episode_duration_s=30, fps=30)
    five = estimate_capture_bytes(cameras=cameras, episode_count=5, episode_duration_s=30, fps=30)
    assert five == one * 5
