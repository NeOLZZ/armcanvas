from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from threading import Event
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AdapterEvent:
    step: str
    progress: int
    message: str
    payload: dict[str, object] | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


EventCallback = Callable[[AdapterEvent], None]


class RobotAdapter(Protocol):
    name: str

    def capabilities(self) -> dict[str, object]: ...

    def run_mockable_workflow(
        self,
        callback: EventCallback,
        cancel_event: Event | None = None,
        delay_s: float = 0.0,
    ) -> Sequence[AdapterEvent]: ...
