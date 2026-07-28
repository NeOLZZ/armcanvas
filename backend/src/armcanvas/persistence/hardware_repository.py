from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import desc, select

from armcanvas.domain.hardware import HardwareProfileNotFoundError, validate_profile_values
from armcanvas.persistence.database import Database
from armcanvas.persistence.models import HardwareProfileModel


def _now() -> datetime:
    return datetime.now(UTC)


class HardwareProfileRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _to_dict(profile: HardwareProfileModel) -> dict[str, object]:
        return {
            "id": profile.id,
            "name": profile.name,
            "model": profile.model,
            "kit_variant": profile.kit_variant,
            "leader_port": profile.leader_port,
            "follower_port": profile.follower_port,
            "leader_serial_number": profile.leader_serial_number,
            "follower_serial_number": profile.follower_serial_number,
            "leader_voltage": profile.leader_voltage,
            "follower_voltage": profile.follower_voltage,
            "safety_confirmations": json.loads(profile.safety_confirmations_json),
            "created_at": profile.created_at,
            "updated_at": profile.updated_at,
        }

    def create(
        self,
        *,
        name: str,
        model: str,
        kit_variant: str,
        leader_port: str,
        follower_port: str,
        leader_serial_number: str | None,
        follower_serial_number: str | None,
        leader_voltage: int,
        follower_voltage: int,
        safety_confirmations: dict[str, bool],
    ) -> dict[str, object]:
        validate_profile_values(
            model=model,
            kit_variant=kit_variant,
            leader_port=leader_port,
            follower_port=follower_port,
            leader_serial_number=leader_serial_number,
            follower_serial_number=follower_serial_number,
            leader_voltage=leader_voltage,
            follower_voltage=follower_voltage,
            safety_confirmations=safety_confirmations,
        )
        now = _now()
        profile = HardwareProfileModel(
            id=str(uuid.uuid4()),
            name=name,
            model=model,
            kit_variant=kit_variant,
            leader_port=leader_port,
            follower_port=follower_port,
            leader_serial_number=leader_serial_number,
            follower_serial_number=follower_serial_number,
            leader_voltage=leader_voltage,
            follower_voltage=follower_voltage,
            safety_confirmations_json=json.dumps(safety_confirmations, sort_keys=True),
            created_at=now,
            updated_at=now,
        )
        with self.database.sessions.begin() as session:
            session.add(profile)
            session.flush()
            return self._to_dict(profile)

    def list(self) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            profiles = session.scalars(
                select(HardwareProfileModel)
                .where(HardwareProfileModel.kit_variant == "pro")
                .order_by(desc(HardwareProfileModel.updated_at))
            ).all()
            return [self._to_dict(profile) for profile in profiles]

    def get(self, profile_id: str) -> dict[str, object]:
        with self.database.sessions() as session:
            profile = session.get(HardwareProfileModel, profile_id)
            if profile is None or profile.kit_variant != "pro":
                raise HardwareProfileNotFoundError(profile_id)
            return self._to_dict(profile)
