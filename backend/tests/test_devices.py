from __future__ import annotations

from armcanvas.devices import DeviceProbe


def test_read_only_device_enumeration_returns_tuples() -> None:
    probe = DeviceProbe()

    assert isinstance(probe.serial_ports(), tuple)
    assert isinstance(probe.cameras(), tuple)


def test_serial_filter_hides_irrelevant_onboard_ports() -> None:
    probe = DeviceProbe()

    assert probe._is_external_serial_port("/dev/ttyS0", None) is False
    assert probe._is_external_serial_port("/dev/ttyACM0", 0x1A86) is True
    assert probe._is_external_serial_port("/dev/ttyUSB0", None) is True
