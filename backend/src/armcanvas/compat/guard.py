from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

from armcanvas.paths import default_forbidden_lerobot_roots


class UnsafeLeRobotInstallationError(RuntimeError):
    """LeRobot 被解析到用户已有源码目录时抛出。"""


@dataclass(frozen=True, slots=True)
class LeRobotInstallation:
    installed: bool
    safe: bool
    version: str | None
    origin: Path | None
    editable_source: Path | None
    violations: tuple[str, ...]


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except ValueError:
        return False


def _file_url_to_path(url: str | None) -> Path | None:
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme != "file":
        return None
    return Path(unquote(parsed.path)).resolve(strict=False)


def _editable_source() -> Path | None:
    try:
        raw = importlib.metadata.distribution("lerobot").read_text("direct_url.json")
    except importlib.metadata.PackageNotFoundError:
        return None
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not payload.get("dir_info", {}).get("editable"):
        return None
    return _file_url_to_path(payload.get("url"))


def inspect_lerobot_installation(
    forbidden_roots: tuple[Path, ...] | None = None,
) -> LeRobotInstallation:
    forbidden = forbidden_roots or default_forbidden_lerobot_roots()
    try:
        spec = importlib.util.find_spec("lerobot")
    except (ImportError, AttributeError, ValueError):
        spec = None

    if spec is None:
        return LeRobotInstallation(False, True, None, None, None, ())

    origin = Path(spec.origin).resolve(strict=False) if spec.origin else None
    editable = _editable_source()
    violations: list[str] = []

    for root in forbidden:
        if origin is not None and _is_within(origin, root):
            violations.append(f"LeRobot 导入路径位于禁止目录：{origin}")
        if editable is not None and _is_within(editable, root):
            violations.append(f"LeRobot editable install 指向禁止目录：{editable}")
        for entry in sys.path:
            if not entry:
                continue
            candidate = Path(entry).resolve(strict=False)
            if candidate == root or candidate == root / "src":
                violations.append(f"sys.path 包含禁止目录：{candidate}")

    try:
        version = importlib.metadata.version("lerobot")
    except importlib.metadata.PackageNotFoundError:
        version = None

    return LeRobotInstallation(
        installed=True,
        safe=not violations,
        version=version,
        origin=origin,
        editable_source=editable,
        violations=tuple(dict.fromkeys(violations)),
    )


def assert_safe_lerobot_installation(
    forbidden_roots: tuple[Path, ...] | None = None,
) -> LeRobotInstallation:
    installation = inspect_lerobot_installation(forbidden_roots)
    if not installation.safe:
        detail = "；".join(installation.violations)
        raise UnsafeLeRobotInstallationError(
            f"ArmCanvas 拒绝使用现有本地 LeRobot 源码。{detail}。"
            "请激活 ArmCanvas 专属环境，并从官方发布版本重新安装 LeRobot。"
        )
    return installation
