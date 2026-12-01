"""Ventmatika Ventik Modbus protocol definitions and typed register models."""

from __future__ import annotations

from collections.abc import Callable
from enum import IntEnum, StrEnum

from modbus_connection import (
    IllegalDataAddressError,
    IllegalDataValueError,
    IllegalFunctionError,
)
from modbus_connection.model import (
    Component,
    UpdateReport,
    coil,
    discrete_input,
    enum,
    gauge,
    integer,
)

__all__ = [
    "ALL_VARIANTS",
    "ELECTRIC",
    "MAX_TARGET_TEMPERATURE",
    "MIN_TARGET_TEMPERATURE",
    "REFUSALS",
    "RESET_COIL_ADDRESS",
    "WATER",
    "Control",
    "ElectricAlarms",
    "ElectricSettings",
    "ElectricStatus",
    "FanSpeed",
    "FanSpeedLevels",
    "FanType",
    "HeaterPiSettings",
    "Measurements",
    "ModbusSettings",
    "MotorSettings",
    "UpdateReport",
    "VentikComponent",
    "VentikVariant",
    "WaterAlarms",
    "WaterMeasurements",
    "WaterSettings",
    "WaterStatus",
    "model_name",
]

REFUSALS = (IllegalFunctionError, IllegalDataAddressError, IllegalDataValueError)
"""Exceptions a Ventik controller returns for an unserved register or function."""

MIN_TARGET_TEMPERATURE = 0
MAX_TARGET_TEMPERATURE = 30

# Write-only coil triggering a controller restart (manual address 18 / 0x12).
RESET_COIL_ADDRESS = 17


class VentikVariant(StrEnum):
    """Controller heater variant selected during configuration."""

    ELECTRIC = "electric"
    WATER = "water"


ELECTRIC = frozenset({VentikVariant.ELECTRIC})
WATER = frozenset({VentikVariant.WATER})
ALL_VARIANTS = ELECTRIC | WATER


def model_name(variant: VentikVariant) -> str:
    """Return a human-readable controller model name for ``variant``."""
    if variant is VentikVariant.WATER:
        return "Ventik-W"
    return "Ventik"


class FanSpeed(IntEnum):
    """Fan speed setpoint and actual operating speed (registers 3x0001 / 4x0000)."""

    OFF = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class FanType(IntEnum):
    """Fan motor type configuration on Ventik-W controllers (register 4x0329)."""

    AC = 0
    EC = 1


def _int_range(low: int, high: int, label: str) -> Callable[[int | float], int]:
    """Build a validator enforcing an inclusive integer range."""

    def _validate(value: int | float) -> int:
        coerced = round(value)
        if not low <= coerced <= high:
            raise ValueError(f"{label} {value} is outside {low}..{high}")
        return coerced

    return _validate


def _float_range(low: float, high: float, label: str) -> Callable[[int | float], float]:
    """Build a validator enforcing an inclusive floating-point range."""

    def _validate(value: int | float) -> float:
        coerced = float(value)
        if not low <= coerced <= high:
            raise ValueError(f"{label} {value} is outside {low}..{high}")
        return coerced

    return _validate


def _validate_fan_speed(value: FanSpeed | int) -> int:
    """Validate and coerce a fan speed value to ``0..3``."""
    try:
        speed = FanSpeed(int(value))
    except ValueError:
        raise ValueError(f"fan speed {value!r} is outside 0..3") from None
    return int(speed)


def _validate_fan_type(value: FanType | int) -> int:
    """Validate and coerce ``FanType`` (0=AC, 1=EC)."""
    try:
        motor = FanType(int(value))
    except ValueError:
        raise ValueError(f"fan type {value!r} is outside 0..1") from None
    return int(motor)


class VentikComponent(Component):
    """Base component polled when the controller's variant is in ``applies_to``."""

    applies_to: frozenset[VentikVariant] = ALL_VARIANTS


# -- Input registers (FC 04) --------------------------------------------------


class Measurements(VentikComponent):
    """Supply air temperature, fan speed, active setpoint, and heater output."""

    applies_to = ELECTRIC | WATER
    register_space = "input"

    supply_temperature = gauge(0, 0.1, signed=True, unit="°C")
    actual_fan_speed = enum(1, FanSpeed, signed=False)
    actual_target_temperature = integer(2, signed=False, unit="°C")
    heater_output = integer(4, signed=False, unit="%")


class WaterMeasurements(VentikComponent):
    """Ventik-W input registers: EC motor output, outdoor and return water temps."""

    applies_to = WATER
    register_space = "input"

    fan_speed_output = integer(8, signed=False, unit="%")
    outdoor_temperature = gauge(9, 0.1, signed=True, unit="°C")
    return_water_temperature = gauge(12, 0.1, signed=True, unit="°C")


# -- Primary holding setpoints (FC 03/06) -------------------------------------


class Control(VentikComponent):
    """Writable operating setpoints: fan speed and target supply air temperature."""

    applies_to = ELECTRIC | WATER
    register_space = "holding"

    fan_speed = enum(0, FanSpeed, signed=False, writable=_validate_fan_speed)
    target_temperature = integer(
        1,
        signed=False,
        unit="°C",
        writable=_int_range(
            MIN_TARGET_TEMPERATURE, MAX_TARGET_TEMPERATURE, "target temperature"
        ),
    )


# -- Discrete inputs (FC 02) --------------------------------------------------


class _BaseStatus(VentikComponent):
    """Discrete inputs shared across Ventik electric and water controllers."""

    supply_temp_sensor_alarm = discrete_input(2)
    return_water_temp_sensor_alarm = discrete_input(4)
    outdoor_temp_sensor_alarm = discrete_input(5)
    fire_alarm = discrete_input(9)
    cold_spell_alarm = discrete_input(10)
    fan_overheat_alarm = discrete_input(12)
    any_sensor_alarm = discrete_input(13)
    water_freeze_alarm = discrete_input(18)
    low_voltage_alarm = discrete_input(19)
    filter_dirty = discrete_input(23)
    supply_damper_open = discrete_input(24)
    fan_speed_1_active = discrete_input(25)
    fan_speed_2_active = discrete_input(26)
    fan_speed_3_active = discrete_input(27)
    water_pump_active = discrete_input(28)
    supply_overheat_alarm = discrete_input(30)
    any_alarm = discrete_input(31)


class ElectricStatus(_BaseStatus):
    """Discrete inputs for Ventik-6 / Ventik-15 electric heater controllers."""

    applies_to = ELECTRIC

    heater_overheat_alarm = discrete_input(22)


class WaterStatus(_BaseStatus):
    """Discrete inputs for Ventik-W water heater and DX cooling controllers."""

    applies_to = WATER

    dx_cooling_active = discrete_input(29)
    fan_low_active = discrete_input(32)


# -- Coils (FC 01/05, 0-based wire address = manual address - 1) --------------


class ElectricAlarms(VentikComponent):
    """Coil alarm bits for Ventik-6 / Ventik-15 electric heater controllers."""

    applies_to = ELECTRIC

    fire_alarm = coil(0)
    filter_dirty = coil(1)
    fan_overheat_alarm = coil(2)
    low_voltage_alarm = coil(4)
    supply_temp_sensor_alarm = coil(7)
    overheat_alarm = coil(43)


class WaterAlarms(ElectricAlarms):
    """Coil alarm bits and Fan_low control for Ventik-W water controllers."""

    applies_to = WATER

    return_water_temp_sensor_alarm = coil(9)
    outdoor_temp_sensor_alarm = coil(10)
    fan_low_enabled = coil(40, writable=True)


# -- Configuration holding clusters (FC 03/06/10) -----------------------------


class ElectricSettings(VentikComponent):
    """Post-shutdown fan cooldown delay for electric heater controllers (holding 8)."""

    applies_to = ELECTRIC
    register_space = "holding"

    stop_delay = integer(
        8,
        signed=False,
        unit="s",
        writable=_int_range(0, 120, "stop delay"),
    )


class WaterSettings(VentikComponent):
    """Water-heater freeze protection and EC fan PI parameters (holdings 12..15)."""

    applies_to = WATER
    register_space = "holding"

    water_critical_temperature = integer(
        12,
        signed=True,
        unit="°C",
        writable=_int_range(-10, 5, "water critical temperature"),
    )
    antifrost_p_band = integer(
        13,
        signed=False,
        unit="°C",
        writable=_int_range(5, 10, "antifrost P-band"),
    )
    speed_pi_kp = gauge(
        14,
        0.1,
        signed=False,
        writable=_float_range(1.0, 10.0, "speed PI Kp"),
    )
    speed_pi_ki = gauge(
        15,
        0.01,
        signed=False,
        writable=_float_range(0.01, 2.0, "speed PI Ki"),
    )


class FanSpeedLevels(VentikComponent):
    """Analog 0-10 V output levels for speeds 1..3 (holdings 280..282)."""

    applies_to = ELECTRIC | WATER
    register_space = "holding"

    saf_low = integer(
        280,
        signed=False,
        unit="%",
        writable=_int_range(20, 100, "SAF Low"),
    )
    saf_medium = integer(
        281,
        signed=False,
        unit="%",
        writable=_int_range(20, 100, "SAF Medium"),
    )
    saf_high = integer(
        282,
        signed=False,
        unit="%",
        writable=_int_range(20, 100, "SAF High"),
    )

    async def async_write_levels(self, low: int, medium: int, high: int) -> None:
        """Validate ``20 <= low <= medium <= high <= 100`` and write 280..282."""
        if not (20 <= low <= medium <= high <= 100):
            raise ValueError(
                f"fan speed levels ({low}, {medium}, {high}) must satisfy "
                "20 <= low <= medium <= high <= 100"
            )
        await self.modbus_unit.write_registers(
            FanSpeedLevels.saf_low.address,
            [low, medium, high],
        )


class ModbusSettings(VentikComponent):
    """Controller Modbus RTU station address (holding 301)."""

    applies_to = ELECTRIC | WATER
    register_space = "holding"

    modbus_address = integer(
        301,
        signed=False,
        writable=_int_range(1, 247, "Modbus address"),
    )


class HeaterPiSettings(VentikComponent):
    """Heater PI controller coefficients (holdings 310..311)."""

    applies_to = ELECTRIC | WATER
    register_space = "holding"

    heater_pi_kp = gauge(
        310,
        0.1,
        signed=False,
        writable=_float_range(0.1, 10.0, "heater PI Kp"),
    )
    heater_pi_ki = gauge(
        311,
        0.01,
        signed=False,
        writable=_float_range(0.01, 2.0, "heater PI Ki"),
    )


class MotorSettings(VentikComponent):
    """Fan motor type selection on Ventik-W controllers (holding 329)."""

    applies_to = WATER
    register_space = "holding"

    fan_type = enum(329, FanType, signed=False, writable=_validate_fan_type)
