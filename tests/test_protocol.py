"""Unit tests for Ventik Modbus protocol models and device logic."""

from __future__ import annotations

from modbus_connection import ModbusConnectionError, ModbusTimeoutError
from modbus_connection.mock import MockModbusUnit
import pytest

from custom_components.ventik.device import VentikDevice
from custom_components.ventik.protocol import (
    RESET_COIL_ADDRESS,
    FanSpeed,
    FanType,
    VentikVariant,
    model_name,
)


def test_model_names() -> None:
    assert model_name(VentikVariant.ELECTRIC) == "Ventik"
    assert model_name(VentikVariant.WATER) == "Ventik-W"


async def test_electric_read_spans_and_typed_decoding(
    mock_electric_unit: MockModbusUnit,
) -> None:
    device = VentikDevice(mock_electric_unit, VentikVariant.ELECTRIC)
    report = await device.async_update()
    assert report.complete

    spans = [
        (e.register_type, e.address, e.count) for e in mock_electric_unit.read_events
    ]
    assert spans == [
        ("input", 0, 5),
        ("holding", 0, 2),
        ("discrete", 2, 30),
        ("coil", 0, 8),
        ("coil", 43, 1),
        ("holding", 8, 1),
        ("holding", 280, 3),
        ("holding", 310, 2),
    ]
    assert device.measurements.supply_temperature == 21.5
    assert device.measurements.actual_fan_speed is FanSpeed.MEDIUM
    assert device.electric_alarms.filter_dirty is True
    assert device.electric_settings.stop_delay == 60
    assert device.heater_pi_settings.heater_pi_kp == 3.0
    assert device.heater_pi_settings.heater_pi_ki == 0.06


async def test_water_read_spans_and_signed_temperatures(
    mock_water_unit: MockModbusUnit,
) -> None:
    device = VentikDevice(mock_water_unit, VentikVariant.WATER)
    report = await device.async_update()
    assert report.complete

    spans = [(e.register_type, e.address, e.count) for e in mock_water_unit.read_events]
    assert spans == [
        ("input", 0, 5),
        ("input", 8, 5),
        ("holding", 0, 2),
        ("discrete", 2, 31),
        ("coil", 0, 11),
        ("coil", 40, 4),
        ("holding", 12, 4),
        ("holding", 280, 3),
        ("holding", 310, 2),
        ("holding", 329, 1),
    ]
    assert device.water_measurements.outdoor_temperature == -5.5
    assert device.water_measurements.return_water_temperature == 34.2
    assert device.water_settings.water_critical_temperature == -5
    assert device.motor_settings.fan_type is FanType.EC


async def test_writes_and_validators(
    mock_water_unit: MockModbusUnit,
) -> None:
    device = VentikDevice(mock_water_unit, VentikVariant.WATER)
    await device.control.write("fan_speed", FanSpeed.HIGH)
    await device.control.write("target_temperature", 24)
    await device.water_settings.write("water_critical_temperature", -10)
    await device.water_settings.write("speed_pi_kp", 4.5)
    await device.fan_speed_levels.async_write_levels(25, 55, 90)
    await device.async_reset()

    assert mock_water_unit.holding[0] == 3
    assert mock_water_unit.holding[1] == 24
    assert mock_water_unit.holding[12] == 0xFFF6
    assert mock_water_unit.holding[14] == 45
    assert [mock_water_unit.holding[a] for a in (280, 281, 282)] == [25, 55, 90]
    assert mock_water_unit.coil[RESET_COIL_ADDRESS] is True

    with pytest.raises(ValueError, match="target temperature"):
        await device.control.write("target_temperature", 31)
    with pytest.raises(ValueError, match="fan speed"):
        await device.control.write("fan_speed", 4)
    with pytest.raises(ValueError, match="fan type"):
        await device.motor_settings.write("fan_type", 2)
    with pytest.raises(ValueError, match="fan speed levels"):
        await device.fan_speed_levels.async_write_levels(70, 50, 90)
    with pytest.raises(ValueError, match="speed PI Kp"):
        await device.water_settings.write("speed_pi_kp", 0.5)
    with pytest.raises(AttributeError):
        await device.measurements.write("supply_temperature", 20.0)


async def test_partial_retry_and_error_propagation(
    mock_electric_unit: MockModbusUnit,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    device = VentikDevice(mock_electric_unit, VentikVariant.ELECTRIC)
    failed_once = False
    original = mock_electric_unit.read_holding_registers

    async def flaky_holding(address: int, count: int) -> list[int]:
        nonlocal failed_once
        if address == 0 and not failed_once:
            failed_once = True
            raise ModbusTimeoutError("transient")
        return await original(address, count)

    monkeypatch.setattr(mock_electric_unit, "read_holding_registers", flaky_holding)
    report = await device.async_update_readings()
    assert report.complete

    mock_electric_unit.fail_read(
        0, ModbusConnectionError("down"), register_type="input"
    )
    with pytest.raises(ModbusConnectionError):
        await device.async_update_readings()
