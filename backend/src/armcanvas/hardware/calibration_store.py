from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from armcanvas.paths import AppPaths

ArmRole = Literal["leader", "follower"]

MOTOR_IDS = {
    "shoulder_pan": 1,
    "shoulder_lift": 2,
    "elbow_flex": 3,
    "wrist_flex": 4,
    "wrist_roll": 5,
    "gripper": 6,
}


@dataclass(frozen=True, slots=True)
class CalibrationFile:
    role: ArmRole
    saved_at: datetime
    source_profile_id: str
    checksum_sha256: str
    recovered_from_equivalent_profile: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "role": self.role,
            "saved_at": self.saved_at,
            "source_profile_id": self.source_profile_id,
            "checksum_sha256": self.checksum_sha256,
            "recovered_from_equivalent_profile": self.recovered_from_equivalent_profile,
        }


class CalibrationStore:
    """Validate and reuse LeRobot calibration files across equivalent profiles."""

    def __init__(self, paths: AppPaths | None = None) -> None:
        self.paths = paths or AppPaths.from_environment()

    def path_for(self, profile_id: str, role: ArmRole) -> Path:
        if role == "leader":
            directory = self.paths.data / "lerobot/calibration/teleoperators/so_leader"
        else:
            directory = self.paths.data / "lerobot/calibration/robots/so_follower"
        return directory / f"armcanvas-{profile_id}-{role}.json"

    @staticmethod
    def _is_valid(path: Path) -> bool:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return False
        if not isinstance(payload, dict) or set(payload) != set(MOTOR_IDS):
            return False
        for motor, expected_id in MOTOR_IDS.items():
            item = payload.get(motor)
            if not isinstance(item, dict):
                return False
            try:
                motor_id = int(item["id"])
                drive_mode = int(item["drive_mode"])
                homing_offset = int(item["homing_offset"])
                range_min = int(item["range_min"])
                range_max = int(item["range_max"])
            except (KeyError, TypeError, ValueError):
                return False
            if motor_id != expected_id or drive_mode not in {0, 1}:
                return False
            if not -4095 <= homing_offset <= 4095:
                return False
            if not 0 <= range_min < range_max <= 4095:
                return False
            if motor != "wrist_roll" and not range_min < 2047 < range_max:
                return False
        return True

    @staticmethod
    def _checksum(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _copy_atomically(source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            shutil.copy2(source, temporary)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    def inspect(
        self,
        profile: Mapping[str, object],
        role: ArmRole,
        equivalent_profiles: Iterable[Mapping[str, object]] = (),
        *,
        materialize: bool = True,
    ) -> CalibrationFile | None:
        profile_id = str(profile["id"])
        profiles: dict[str, Mapping[str, object]] = {profile_id: profile}
        profiles.update({str(item["id"]): item for item in equivalent_profiles})
        candidates: list[tuple[int, bool, str, Path]] = []
        for candidate_id in profiles:
            path = self.path_for(candidate_id, role)
            if self._is_valid(path):
                candidates.append(
                    (path.stat().st_mtime_ns, candidate_id == profile_id, candidate_id, path)
                )
        if not candidates:
            return None

        _, _, source_profile_id, source_path = max(candidates)
        target_path = self.path_for(profile_id, role)
        recovered = source_profile_id != profile_id
        if materialize and source_path != target_path:
            self._copy_atomically(source_path, target_path)
            if not self._is_valid(target_path):
                target_path.unlink(missing_ok=True)
                return None
        active_path = target_path if materialize else source_path
        stat = active_path.stat()
        return CalibrationFile(
            role=role,
            saved_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
            source_profile_id=source_profile_id,
            checksum_sha256=self._checksum(active_path),
            recovered_from_equivalent_profile=recovered,
        )

    def reconcile_profiles(
        self,
        profiles: Iterable[Mapping[str, object]],
        equivalent_profiles_for: Callable[[str], list[dict[str, object]]],
    ) -> None:
        for profile in profiles:
            equivalents = equivalent_profiles_for(str(profile["id"]))
            for role in ("leader", "follower"):
                self.inspect(profile, role, equivalents)
