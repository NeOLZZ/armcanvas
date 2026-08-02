from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from armcanvas.domain.capture import CaptureRecipeNotFoundError, UnsafeCaptureConfigurationError
from armcanvas.domain.hardware import HardwareProfileNotFoundError
from armcanvas.persistence.database import Database
from armcanvas.persistence.models import CameraConfigModel, CaptureRecipeModel, HardwareProfileModel


def _now() -> datetime:
    return datetime.now(UTC)


class CaptureRecipeRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _to_dict(recipe: CaptureRecipeModel) -> dict[str, object]:
        return {
            "id": recipe.id,
            "name": recipe.name,
            "profile_id": recipe.profile_id,
            "repo_id": recipe.repo_id,
            "task": recipe.task,
            "episode_count": recipe.episode_count,
            "episode_duration_s": recipe.episode_duration_s,
            "reset_duration_s": recipe.reset_duration_s,
            "fps": recipe.fps,
            "camera_ids": json.loads(recipe.camera_ids_json),
            "push_to_hub": recipe.push_to_hub,
            "hub_private": recipe.hub_private,
            "created_at": recipe.created_at,
            "updated_at": recipe.updated_at,
        }

    def create(
        self,
        *,
        equivalent_profile_ids: set[str] | None = None,
        **values: object,
    ) -> dict[str, object]:
        profile_id = str(values["profile_id"])
        camera_ids = [str(item) for item in values["camera_ids"]]  # type: ignore[index]
        now = _now()
        with self.database.sessions.begin() as session:
            if session.get(HardwareProfileModel, profile_id) is None:
                raise HardwareProfileNotFoundError(profile_id)
            cameras = session.scalars(
                select(CameraConfigModel).where(CameraConfigModel.id.in_(camera_ids))
            ).all()
            found = {camera.id for camera in cameras}
            if found != set(camera_ids):
                raise UnsafeCaptureConfigurationError("采集配方包含不存在的相机配置")
            allowed_profile_ids = equivalent_profile_ids or {profile_id}
            if any(camera.profile_id not in allowed_profile_ids for camera in cameras):
                raise UnsafeCaptureConfigurationError("所有相机必须属于所选硬件配置")
            recipe = CaptureRecipeModel(
                id=str(uuid.uuid4()),
                name=str(values["name"]),
                profile_id=profile_id,
                repo_id=str(values["repo_id"]),
                task=str(values["task"]),
                episode_count=int(values["episode_count"]),
                episode_duration_s=int(values["episode_duration_s"]),
                reset_duration_s=int(values["reset_duration_s"]),
                fps=int(values["fps"]),
                camera_ids_json=json.dumps(camera_ids, ensure_ascii=False),
                push_to_hub=bool(values["push_to_hub"]),
                hub_private=bool(values["hub_private"]),
                created_at=now,
                updated_at=now,
            )
            session.add(recipe)
            session.flush()
            return self._to_dict(recipe)

    def list(self, profile_id: str | None = None) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            statement = select(CaptureRecipeModel).order_by(CaptureRecipeModel.created_at)
            if profile_id:
                statement = statement.where(CaptureRecipeModel.profile_id == profile_id)
            return [self._to_dict(item) for item in session.scalars(statement).all()]

    def get(self, recipe_id: str) -> dict[str, object]:
        with self.database.sessions() as session:
            recipe = session.get(CaptureRecipeModel, recipe_id)
            if recipe is None:
                raise CaptureRecipeNotFoundError(recipe_id)
            return self._to_dict(recipe)
