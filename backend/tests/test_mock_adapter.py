from __future__ import annotations

from threading import Event

import pytest

from armcanvas.adapters.mock import MockRobotAdapter, WorkflowCancelledError


def test_mock_workflow_reaches_evaluation_without_hardware() -> None:
    received = []
    adapter = MockRobotAdapter()

    events = adapter.run_mockable_workflow(received.append)

    assert events == tuple(received)
    assert events[-1].step == "evaluate"
    assert events[-1].progress == 100
    assert adapter.capabilities()["hardware_access"] is False


def test_mock_workflow_honors_cancellation() -> None:
    cancel = Event()
    cancel.set()

    with pytest.raises(WorkflowCancelledError, match="取消"):
        MockRobotAdapter().run_mockable_workflow(lambda _event: None, cancel_event=cancel)
