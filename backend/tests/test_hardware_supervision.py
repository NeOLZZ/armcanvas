from __future__ import annotations

from armcanvas.hardware.supervision import supervised_hardware_command


def test_hardware_command_is_wrapped_without_a_shell() -> None:
    command = supervised_hardware_command(("/opt/armcanvas/bin/lerobot-calibrate", "--robot.id=x"))

    assert command[1:4] == ("-m", "armcanvas.hardware.exec_guard", "--")
    assert command[-2:] == ("/opt/armcanvas/bin/lerobot-calibrate", "--robot.id=x")
