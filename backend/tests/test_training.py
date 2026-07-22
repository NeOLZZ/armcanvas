from __future__ import annotations

from pathlib import Path

from armcanvas.domain.training import policy_catalog
from armcanvas.evaluation.index import EvaluationIndex
from armcanvas.paths import AppPaths
from armcanvas.training.model_index import ModelIndex
from armcanvas.training.worker import _number


def _paths(tmp_path: Path) -> AppPaths:
    return AppPaths(
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        config=tmp_path / "config",
        logs=tmp_path / "data/logs",
        outputs=tmp_path / "data/outputs",
    )


def test_policy_catalog_recommends_act_and_explains_missing_dependencies() -> None:
    catalog = policy_catalog()
    act = next(item for item in catalog if item["type"] == "act")
    groot = next(item for item in catalog if item["type"] == "groot")

    assert act["beginner_recommended"] is True
    assert act["supports_fresh_training"] is True
    assert isinstance(groot["missing_dependencies"], list)


def test_training_metric_number_parser_handles_compact_steps() -> None:
    assert _number("999") == 999
    assert _number("1K") == 1_000
    assert _number("1.5M") == 1_500_000


def test_model_manifest_tracks_dataset_config_and_checkpoint(tmp_path: Path) -> None:
    index = ModelIndex(_paths(tmp_path))
    model = index.create(
        recipe={
            "id": "recipe-id",
            "name": "ACT 基线",
            "policy_type": "act",
            "push_to_hub": False,
        },
        dataset={
            "id": "dataset-id",
            "repo_id": "tester/pick-reviewed",
            "profile_id": "profile-id",
        },
    )
    checkpoint = Path(str(model["output_dir"])) / "checkpoints" / "000100" / "pretrained_model"
    checkpoint.mkdir(parents=True)
    (checkpoint / "config.json").write_text("{}", encoding="utf-8")

    discovered = index.discover_checkpoint(str(model["id"]))
    updated = index.update(
        str(model["id"]),
        status="ready",
        latest_checkpoint=str(discovered),
        metrics={"step": 100, "loss": 0.2},
    )

    assert updated["dataset_id"] == "dataset-id"
    assert updated["metrics"] == {"step": 100, "loss": 0.2}
    assert index.latest_checkpoint(str(model["id"])) == checkpoint.resolve()


def test_evaluation_results_compute_success_rate_without_overwriting_notes(tmp_path: Path) -> None:
    index = EvaluationIndex(_paths(tmp_path))
    evaluation = index.create(
        model={"id": "model-id"},
        profile_id="profile-id",
        dataset_id="dataset-id",
        task="抓起方块",
        num_episodes=2,
        episode_duration_s=30,
        reset_duration_s=10,
    )

    index.record_result(str(evaluation["id"]), 0, success=True, note="完整完成")
    result = index.record_result(str(evaluation["id"]), 1, success=False, note="未夹稳")

    assert result["success_rate"] == 0.5
    assert result["results"][1]["note"] == "未夹稳"


def test_training_catalog_and_integration_status_are_read_only(app_client) -> None:
    catalog = app_client.get("/api/v1/policies")
    wandb = app_client.get("/api/v1/training/integrations/wandb")

    assert catalog.status_code == 200
    assert any(item["type"] == "act" for item in catalog.json()["items"])
    assert wandb.status_code == 200
    assert "authenticated" in wandb.json()
