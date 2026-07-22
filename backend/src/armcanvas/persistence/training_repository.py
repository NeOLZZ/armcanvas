from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from armcanvas.domain.training import TrainingRecipeNotFoundError, validate_training_recipe
from armcanvas.persistence.database import Database
from armcanvas.persistence.models import TrainingRecipeModel


def _now() -> datetime:
    return datetime.now(UTC)


class TrainingRecipeRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _to_dict(recipe: TrainingRecipeModel) -> dict[str, object]:
        return {
            "id": recipe.id,
            "name": recipe.name,
            "dataset_id": recipe.dataset_id,
            "policy_type": recipe.policy_type,
            "steps": recipe.steps,
            "batch_size": recipe.batch_size,
            "save_freq": recipe.save_freq,
            "log_freq": recipe.log_freq,
            "num_workers": recipe.num_workers,
            "device": recipe.device,
            "use_amp": recipe.use_amp,
            "wandb_enabled": recipe.wandb_enabled,
            "wandb_project": recipe.wandb_project,
            "push_to_hub": recipe.push_to_hub,
            "model_repo_id": recipe.model_repo_id,
            "pretrained_model": recipe.pretrained_model,
            "peft_enabled": recipe.peft_enabled,
            "peft_rank": recipe.peft_rank,
            "created_at": recipe.created_at,
            "updated_at": recipe.updated_at,
        }

    def create(self, **values: object) -> dict[str, object]:
        validate_training_recipe(dict(values))
        now = _now()
        recipe = TrainingRecipeModel(
            id=str(uuid.uuid4()),
            name=str(values["name"]),
            dataset_id=str(values["dataset_id"]),
            policy_type=str(values["policy_type"]),
            steps=int(values["steps"]),
            batch_size=int(values["batch_size"]),
            save_freq=int(values["save_freq"]),
            log_freq=int(values["log_freq"]),
            num_workers=int(values["num_workers"]),
            device=str(values["device"]),
            use_amp=bool(values["use_amp"]),
            wandb_enabled=bool(values["wandb_enabled"]),
            wandb_project=str(values["wandb_project"]),
            push_to_hub=bool(values["push_to_hub"]),
            model_repo_id=str(values["model_repo_id"]) if values.get("model_repo_id") else None,
            pretrained_model=(str(values["pretrained_model"]) if values.get("pretrained_model") else None),
            peft_enabled=bool(values["peft_enabled"]),
            peft_rank=int(values["peft_rank"]),
            created_at=now,
            updated_at=now,
        )
        with self.database.sessions.begin() as session:
            session.add(recipe)
            session.flush()
            return self._to_dict(recipe)

    def list(self, dataset_id: str | None = None) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            statement = select(TrainingRecipeModel).order_by(TrainingRecipeModel.created_at)
            if dataset_id:
                statement = statement.where(TrainingRecipeModel.dataset_id == dataset_id)
            return [self._to_dict(item) for item in session.scalars(statement).all()]

    def get(self, recipe_id: str) -> dict[str, object]:
        with self.database.sessions() as session:
            recipe = session.get(TrainingRecipeModel, recipe_id)
            if recipe is None:
                raise TrainingRecipeNotFoundError(recipe_id)
            return self._to_dict(recipe)
