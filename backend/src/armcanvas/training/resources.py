from __future__ import annotations

import importlib.util
import shutil

from armcanvas.domain.training import policy_definition
from armcanvas.paths import AppPaths


def training_resource_report(policy_type: str, device: str) -> dict[str, object]:
    definition = policy_definition(policy_type)
    checks: list[dict[str, object]] = []

    def add(code: str, title: str, passed: bool, summary: str) -> None:
        checks.append({"code": code, "title": title, "passed": passed, "summary": summary})

    add(
        "training.accelerate",
        "训练运行器",
        importlib.util.find_spec("accelerate") is not None,
        "Accelerate 已安装" if importlib.util.find_spec("accelerate") else "缺少 accelerate 训练依赖",
    )
    paths = AppPaths.from_environment()
    free_gb = shutil.disk_usage(paths.models).free / (1024**3)
    add(
        "training.disk",
        "模型磁盘空间",
        free_gb >= 10,
        f"模型目录剩余 {free_gb:.1f} GiB" + ("" if free_gb >= 10 else "，建议至少预留 10 GiB"),
    )
    cuda_available = False
    gpu_name: str | None = None
    total_gb = 0.0
    free_gpu_gb = 0.0
    try:
        import torch

        cuda_available = bool(torch.cuda.is_available())
        if cuda_available:
            gpu_name = torch.cuda.get_device_name(0)
            free_bytes, total_bytes = torch.cuda.mem_get_info(0)
            free_gpu_gb = free_bytes / (1024**3)
            total_gb = total_bytes / (1024**3)
    except Exception:  # noqa: BLE001 - 资源探针必须收敛为结构化检查
        cuda_available = False
    if device == "cuda":
        add(
            "training.cuda",
            "CUDA 设备",
            cuda_available,
            f"{gpu_name}，空闲 {free_gpu_gb:.1f} / {total_gb:.1f} GiB"
            if cuda_available
            else "PyTorch 当前不能使用 CUDA",
        )
        add(
            "training.vram",
            "策略显存建议",
            cuda_available and total_gb >= definition.minimum_vram_gb,
            f"{definition.name} 建议至少 {definition.minimum_vram_gb} GiB，当前总显存 {total_gb:.1f} GiB",
        )
    else:
        add(
            "training.cpu",
            "CPU 体验模式",
            definition.type in {"act", "diffusion"},
            "可启动但速度可能非常慢，不建议用于正式训练",
        )
    return {
        "policy_type": policy_type,
        "device": device,
        "ready": all(bool(check["passed"]) for check in checks),
        "checks": checks,
    }
