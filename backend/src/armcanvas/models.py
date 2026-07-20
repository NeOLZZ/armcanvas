from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CheckStatus = Literal["pass", "warning", "fail", "info"]


@dataclass(frozen=True, slots=True)
class CheckResult:
    """给前端消费的稳定诊断结构，显示文本默认使用中文。"""

    code: str
    title: str
    status: CheckStatus
    summary: str
    details: dict[str, Any] = field(default_factory=dict)
    suggested_actions: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
