from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from typing import Literal

PolicyType = Literal["act", "diffusion", "smolvla", "pi0", "pi05", "groot"]


class TrainingRecipeNotFoundError(LookupError):
    pass


class ModelNotFoundError(LookupError):
    pass


class InferenceNotFoundError(LookupError):
    pass


class UnsafeTrainingConfigurationError(ValueError):
    pass


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError):
        return False


@dataclass(frozen=True, slots=True)
class PolicyDefinition:
    type: PolicyType
    name: str
    family: str
    summary: str
    minimum_vram_gb: int
    supports_fresh_training: bool
    supports_peft: bool
    required_modules: tuple[str, ...]
    beginner_recommended: bool = False

    def to_dict(self) -> dict[str, object]:
        missing = [name for name in self.required_modules if not _module_available(name)]
        return {
            "type": self.type,
            "name": self.name,
            "family": self.family,
            "summary": self.summary,
            "minimum_vram_gb": self.minimum_vram_gb,
            "supports_fresh_training": self.supports_fresh_training,
            "supports_peft": self.supports_peft,
            "beginner_recommended": self.beginner_recommended,
            "available": not missing,
            "missing_dependencies": missing,
        }


POLICIES = (
    PolicyDefinition(
        "act",
        "ACT",
        "模仿学习",
        "适合 SO-101 小数据集的首选基线，配置少、训练链路最成熟。",
        4,
        True,
        False,
        ("torch", "lerobot.policies.act"),
        True,
    ),
    PolicyDefinition(
        "diffusion",
        "Diffusion Policy",
        "模仿学习",
        "通过扩散过程生成动作序列，通常比 ACT 消耗更多显存和训练时间。",
        8,
        True,
        False,
        ("torch", "diffusers", "lerobot.policies.diffusion"),
    ),
    PolicyDefinition(
        "smolvla",
        "SmolVLA",
        "视觉语言动作",
        "需要预训练权重和文本任务，适合在资源允许时做轻量 VLA 微调。",
        12,
        False,
        True,
        ("torch", "transformers", "peft", "lerobot.policies.smolvla"),
    ),
    PolicyDefinition(
        "pi0",
        "π0",
        "视觉语言动作",
        "需要兼容的预训练权重；默认隐藏不适用于当前环境的高级参数。",
        16,
        False,
        True,
        ("torch", "transformers", "peft", "lerobot.policies.pi0"),
    ),
    PolicyDefinition(
        "pi05",
        "π0.5",
        "视觉语言动作",
        "更高资源需求的 VLA 微调路线，仅在依赖和显存都满足时启用。",
        20,
        False,
        True,
        ("torch", "transformers", "peft", "lerobot.policies.pi05"),
    ),
    PolicyDefinition(
        "groot",
        "GR00T N1.7",
        "视觉语言动作",
        "面向高显存工作站的高级策略，必须从兼容预训练模型开始。",
        24,
        False,
        True,
        ("torch", "transformers", "peft", "lerobot.policies.groot"),
    ),
)


def policy_catalog() -> list[dict[str, object]]:
    return [definition.to_dict() for definition in POLICIES]


def policy_definition(policy_type: str) -> PolicyDefinition:
    definition = next((item for item in POLICIES if item.type == policy_type), None)
    if definition is None:
        raise UnsafeTrainingConfigurationError("ArmCanvas 不支持这个策略")
    status = definition.to_dict()
    if not status["available"]:
        missing = "、".join(status["missing_dependencies"])
        raise UnsafeTrainingConfigurationError(f"{definition.name} 缺少依赖：{missing}")
    return definition


def validate_training_recipe(values: dict[str, object]) -> None:
    definition = policy_definition(str(values["policy_type"]))
    pretrained = str(values.get("pretrained_model") or "").strip()
    if not definition.supports_fresh_training and not pretrained:
        raise UnsafeTrainingConfigurationError(f"{definition.name} 必须选择预训练模型")
    if bool(values.get("peft_enabled")) and not definition.supports_peft:
        raise UnsafeTrainingConfigurationError(f"{definition.name} 当前不开放 PEFT/LoRA")
    if bool(values.get("peft_enabled")) and not pretrained:
        raise UnsafeTrainingConfigurationError("PEFT/LoRA 必须从预训练模型开始")
    device = str(values["device"])
    if device == "cpu" and definition.type not in {"act", "diffusion"}:
        raise UnsafeTrainingConfigurationError("VLA 策略不允许在 CPU 模式启动")
