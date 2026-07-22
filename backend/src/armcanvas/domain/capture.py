from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

REPO_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")


class CaptureRecipeNotFoundError(LookupError):
    pass


class DatasetNotFoundError(LookupError):
    pass


class UnsafeCaptureConfigurationError(ValueError):
    pass


class DatasetInspectionError(RuntimeError):
    pass


def validate_capture_recipe(values: Mapping[str, object]) -> None:
    repo_id = str(values.get("repo_id", ""))
    if not REPO_ID_PATTERN.fullmatch(repo_id):
        raise UnsafeCaptureConfigurationError(
            "数据集标识必须是“用户名/数据集名”，只能包含字母、数字、点、短横线和下划线"
        )
    camera_ids = values.get("camera_ids")
    if not isinstance(camera_ids, Sequence) or isinstance(camera_ids, str) or not camera_ids:
        raise UnsafeCaptureConfigurationError("至少选择一个已验证的相机配置")
    if len(set(str(item) for item in camera_ids)) != len(camera_ids):
        raise UnsafeCaptureConfigurationError("同一个相机不能在采集配方中重复出现")


def estimate_capture_bytes(
    *,
    cameras: Sequence[Mapping[str, object]],
    episode_count: int,
    episode_duration_s: int,
    fps: int,
) -> int:
    """Return a conservative planning estimate, not an encoder guarantee."""

    total_video_bits_per_second = 0.0
    for camera in cameras:
        width = int(camera["width"])
        height = int(camera["height"])
        camera_fps = min(int(camera["fps"]), fps)
        color_bits = max(width * height * camera_fps * 0.16, 1_000_000)
        depth_bits = width * height * camera_fps * 16 if camera.get("use_depth") else 0
        total_video_bits_per_second += color_bits + depth_bits
    telemetry_bytes_per_second = fps * 12 * 8
    estimated = (
        (total_video_bits_per_second / 8 + telemetry_bytes_per_second) * episode_duration_s * episode_count
    )
    return max(int(estimated * 1.5), 1)
