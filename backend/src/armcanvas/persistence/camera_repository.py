from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from armcanvas.domain.hardware import HardwareProfileNotFoundError
from armcanvas.persistence.database import Database
from armcanvas.persistence.models import CameraConfigModel, HardwareProfileModel


class CameraConfigNotFoundError(LookupError):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


class CameraConfigRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _to_dict(config: CameraConfigModel) -> dict[str, object]:
        return {
            "id": config.id,
            "profile_id": config.profile_id,
            "name": config.name,
            "backend": config.backend,
            "path": config.path,
            "device_id": config.device_id,
            "use_depth": config.use_depth,
            "width": config.width,
            "height": config.height,
            "fps": config.fps,
            "fourcc": config.fourcc,
            "rotation": config.rotation,
            "created_at": config.created_at,
            "updated_at": config.updated_at,
        }

    def create(self, **values: object) -> dict[str, object]:
        profile_id = str(values["profile_id"])
        now = _now()
        with self.database.sessions.begin() as session:
            if session.get(HardwareProfileModel, profile_id) is None:
                raise HardwareProfileNotFoundError(profile_id)
            config = CameraConfigModel(
                id=str(uuid.uuid4()),
                profile_id=profile_id,
                name=str(values["name"]),
                backend=str(values.get("backend", "opencv")),
                path=str(values["path"]),
                device_id=str(values["device_id"]) if values.get("device_id") else None,
                use_depth=bool(values.get("use_depth", False)),
                width=int(values["width"]),
                height=int(values["height"]),
                fps=int(values["fps"]),
                fourcc=str(values["fourcc"]) if values.get("fourcc") else None,
                rotation=int(values["rotation"]),
                created_at=now,
                updated_at=now,
            )
            session.add(config)
            session.flush()
            return self._to_dict(config)

    def list(self, profile_id: str | None = None) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            statement = select(CameraConfigModel).order_by(CameraConfigModel.created_at)
            if profile_id:
                statement = statement.where(CameraConfigModel.profile_id == profile_id)
            return [self._to_dict(item) for item in session.scalars(statement).all()]

    def get(self, config_id: str) -> dict[str, object]:
        with self.database.sessions() as session:
            config = session.get(CameraConfigModel, config_id)
            if config is None:
                raise CameraConfigNotFoundError(config_id)
            return self._to_dict(config)
