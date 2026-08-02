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
    def _to_dict(
        profile: HardwareProfileModel, *, reused: bool = False
    ) -> dict[str, object]:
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
            "reused": reused,
            "equivalent_profile_ids": [profile.id],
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
        with self.database.sessions.begin() as session:
            existing = None
            if leader_serial_number and follower_serial_number:
                existing = session.scalars(
                    select(HardwareProfileModel)
                    .where(
                        HardwareProfileModel.model == model,
                        HardwareProfileModel.kit_variant == kit_variant,
                        HardwareProfileModel.leader_serial_number == leader_serial_number,
                        HardwareProfileModel.follower_serial_number == follower_serial_number,
                    )
                    .order_by(desc(HardwareProfileModel.updated_at))
                ).first()
            if existing is not None:
                existing.name = name
                existing.leader_port = leader_port
                existing.follower_port = follower_port
                existing.leader_voltage = leader_voltage
                existing.follower_voltage = follower_voltage
                existing.safety_confirmations_json = json.dumps(
                    safety_confirmations, sort_keys=True
                )
                existing.updated_at = now
                session.flush()
                return self._to_dict(existing, reused=True)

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

    def list_canonical(self) -> list[dict[str, object]]:
        """Return one visible profile for each physical Leader/Follower pair.

        Older ArmCanvas versions created a new UUID every time the same two USB
        controllers were saved.  Keep those rows as aliases because jobs,
        recipes and calibration files may still reference them, but do not make
        a user choose between indistinguishable copies.
        """

        visible: list[dict[str, object]] = []
        visible_index: dict[tuple[str, ...], int] = {}
        for profile in self.list():
            leader_serial = profile.get("leader_serial_number")
            follower_serial = profile.get("follower_serial_number")
            key = (
                str(profile["model"]),
                str(profile["kit_variant"]),
                str(leader_serial),
                str(follower_serial),
            ) if leader_serial and follower_serial else (str(profile["id"]),)
            if key in visible_index:
                aliases = visible[visible_index[key]]["equivalent_profile_ids"]
                if isinstance(aliases, list):
                    aliases.append(str(profile["id"]))
                continue
            visible_index[key] = len(visible)
            visible.append(profile)
        return visible

    def rename(self, profile_id: str, name: str) -> dict[str, object]:
        normalized = name.strip()
        if not normalized:
            raise ValueError("硬件配置名称不能为空")
        now = _now()
        with self.database.sessions.begin() as session:
            profile = session.get(HardwareProfileModel, profile_id)
            if profile is None or profile.kit_variant != "pro":
                raise HardwareProfileNotFoundError(profile_id)

            matches = [profile]
            if profile.leader_serial_number and profile.follower_serial_number:
                matches = list(
                    session.scalars(
                        select(HardwareProfileModel).where(
                            HardwareProfileModel.model == profile.model,
                            HardwareProfileModel.kit_variant == profile.kit_variant,
                            HardwareProfileModel.leader_serial_number
                            == profile.leader_serial_number,
                            HardwareProfileModel.follower_serial_number
                            == profile.follower_serial_number,
                        )
                    ).all()
                )
            for item in matches:
                item.name = normalized
                if item.id == profile_id:
                    item.updated_at = now
            session.flush()
            return self._to_dict(profile)

    def get(self, profile_id: str) -> dict[str, object]:
        with self.database.sessions() as session:
            profile = session.get(HardwareProfileModel, profile_id)
            if profile is None or profile.kit_variant != "pro":
                raise HardwareProfileNotFoundError(profile_id)
            return self._to_dict(profile)

    def equivalent_profiles(self, profile_id: str) -> list[dict[str, object]]:
        with self.database.sessions() as session:
            profile = session.get(HardwareProfileModel, profile_id)
            if profile is None or profile.kit_variant != "pro":
                raise HardwareProfileNotFoundError(profile_id)
            if not profile.leader_serial_number or not profile.follower_serial_number:
                return [self._to_dict(profile)]
            matches = session.scalars(
                select(HardwareProfileModel)
                .where(
                    HardwareProfileModel.model == profile.model,
                    HardwareProfileModel.kit_variant == profile.kit_variant,
                    HardwareProfileModel.leader_serial_number
                    == profile.leader_serial_number,
                    HardwareProfileModel.follower_serial_number
                    == profile.follower_serial_number,
                )
                .order_by(desc(HardwareProfileModel.updated_at))
            ).all()
            return [self._to_dict(item) for item in matches]
