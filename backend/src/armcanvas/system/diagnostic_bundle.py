from __future__ import annotations

import json
import re
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from armcanvas.paths import AppPaths

_SECRET_KEY = re.compile(
    r"token|password|passwd|secret|authorization|cookie|serial_number|device_id|hardware_id|repo_id|task",
    re.IGNORECASE,
)
_SECRET_TEXT = re.compile(
    r"(?i)(hf_[a-z0-9]{12,}|wandb[_-]?(?:api[_-]?)?key\s*[:=]\s*\S+|bearer\s+\S+|"
    r"/dev/(?:v4l/)?by-id/\S+|realsense:\S+)"
)


def _sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]" if _SECRET_KEY.search(str(key)) else _sanitize(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitize(item) for item in value]
    if isinstance(value, str):
        value = value.replace(str(Path.home()), "~")
        return _SECRET_TEXT.sub("[REDACTED]", value)
    return value


class DiagnosticBundleService:
    def __init__(self, paths: AppPaths) -> None:
        self.paths = paths
        self.paths.ensure()

    def create(self, *, reports: dict[str, Any], jobs: list[dict[str, Any]]) -> dict[str, Any]:
        bundle_id = str(uuid.uuid4())
        destination = self.paths.diagnostics / f"armcanvas-diagnostics-{bundle_id}.zip"
        generated_at = datetime.now(UTC)
        with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, value in reports.items():
                archive.writestr(
                    f"reports/{name}.json",
                    json.dumps(_sanitize(value), ensure_ascii=False, indent=2, default=str),
                )
            sanitized_jobs = _sanitize(jobs)
            archive.writestr(
                "jobs/index.json",
                json.dumps(sanitized_jobs, ensure_ascii=False, indent=2, default=str),
            )
            for job in jobs[:20]:
                raw_path = Path(str(job.get("log_path", ""))).resolve(strict=False)
                allowed = (self.paths.logs / "jobs").resolve(strict=False)
                if allowed not in raw_path.parents or not raw_path.is_file():
                    continue
                try:
                    with raw_path.open("rb") as stream:
                        stream.seek(0, 2)
                        stream.seek(max(stream.tell() - 512 * 1024, 0))
                        lines = stream.read().decode("utf-8", errors="replace").splitlines()[-500:]
                except OSError:
                    continue
                archive.writestr(
                    f"logs/{job.get('id', 'unknown')}.log",
                    _SECRET_TEXT.sub(
                        "[REDACTED]",
                        "\n".join(lines).replace(str(Path.home()), "~"),
                    ),
                )
            archive.writestr(
                "README.txt",
                "ArmCanvas 脱敏诊断包。请在分享前再次检查内容；包内不包含数据库、令牌或完整数据集。\n",
            )
        self._prune(keep=10)
        return {
            "id": bundle_id,
            "created_at": generated_at,
            "filename": destination.name,
            "size_bytes": destination.stat().st_size,
            "redacted": True,
        }

    def _prune(self, *, keep: int) -> None:
        candidates = sorted(
            self.paths.diagnostics.glob("armcanvas-diagnostics-*.zip"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for stale in candidates[max(keep, 1) :]:
            try:
                stale.unlink()
            except OSError:
                continue

    def resolve(self, bundle_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f-]{36}", bundle_id):
            raise FileNotFoundError(bundle_id)
        path = (self.paths.diagnostics / f"armcanvas-diagnostics-{bundle_id}.zip").resolve(strict=True)
        if path.parent != self.paths.diagnostics.resolve(strict=False):
            raise FileNotFoundError(bundle_id)
        return path
