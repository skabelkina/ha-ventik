"""Shared pytest fixtures for Ventik integration tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TYPE
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ventik.const import (
    CONF_UNIT_ID,
    CONF_VARIANT,
    CONNECTION_RTU_OVER_TCP,
    DOMAIN,
)
from custom_components.ventik.protocol import VentikVariant

ELECTRIC_HOLDING: dict[int, int] = {
    0: 2,  # FanSpeed.MEDIUM
    1: 21,  # 21 °C
    8: 60,  # stop_delay
    280: 30,
    281: 60,
    282: 100,
    301: 1,
    310: 30,  # Kp = 3.0
    311: 6,  # Ki = 0.06
}

ELECTRIC_INPUT: dict[int, int] = {
    0: 215,  # 21.5 °C
    1: 2,
    2: 21,
    3: 0,
    4: 45,  # 45 % heater output
}

ELECTRIC_DISCRETE: dict[int, bool] = dict.fromkeys(range(2, 32), False) | {
    24: True,  # supply_damper_open
    26: True,  # fan_speed_2_active
}

ELECTRIC_COILS: dict[int, bool] = {
    0: False,
    1: True,  # filter_dirty
    2: False,
    3: False,
    4: False,
    5: False,
    6: False,
    7: False,
    43: False,
}

WATER_HOLDING: dict[int, int] = {
    0: 1,  # FanSpeed.LOW
    1: 22,
    12: 0xFFFB,  # -5 °C
    13: 6,
    14: 50,  # speed_pi_kp = 5.0
    15: 20,  # speed_pi_ki = 0.20
    280: 25,
    281: 55,
    282: 95,
    301: 1,
    310: 50,
    311: 20,
    329: 1,  # FanType.EC
}

WATER_INPUT: dict[int, int] = {
    0: 223,  # 22.3 °C
    1: 1,
    2: 22,
    3: 0,
    4: 0,  # 0 % heater output
    8: 40,  # 40 % EC fan output
    9: 0xFFC9,  # -5.5 °C
    10: 0,
    11: 0,
    12: 342,  # 34.2 °C
}

WATER_DISCRETE: dict[int, bool] = dict.fromkeys(range(2, 33), False) | {
    24: True,  # supply_damper_open
    25: True,
    28: True,  # water_pump_active
    29: True,  # dx_cooling_active
    32: True,  # fan_low_active
}

WATER_COILS: dict[int, bool] = dict.fromkeys(range(11), False) | {
    40: True,  # fan_low_enabled
    41: False,
    42: False,
    43: False,
}


def seed_electric_unit(unit: MockModbusUnit) -> MockModbusUnit:
    unit.holding.update(ELECTRIC_HOLDING)
    unit.input.update(ELECTRIC_INPUT)
    unit.discrete.update(ELECTRIC_DISCRETE)
    unit.coil.update(ELECTRIC_COILS)
    return unit


def seed_water_unit(unit: MockModbusUnit) -> MockModbusUnit:
    unit.holding.update(WATER_HOLDING)
    unit.input.update(WATER_INPUT)
    unit.discrete.update(WATER_DISCRETE)
    unit.coil.update(WATER_COILS)
    return unit


@pytest.fixture
def mock_electric_unit(mock_modbus_unit: MockModbusUnit) -> MockModbusUnit:
    return seed_electric_unit(mock_modbus_unit)


@pytest.fixture
def mock_water_unit(mock_modbus_unit: MockModbusUnit) -> MockModbusUnit:
    return seed_water_unit(mock_modbus_unit)


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Ventik",
        data={
            CONF_TYPE: CONNECTION_RTU_OVER_TCP,
            CONF_VARIANT: VentikVariant.ELECTRIC.value,
            CONF_HOST: "10.1.0.21",
            CONF_PORT: 4002,
            CONF_UNIT_ID: 1,
        },
    )


@pytest.fixture
def mock_water_config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Ventik-W",
        data={
            CONF_TYPE: CONNECTION_RTU_OVER_TCP,
            CONF_VARIANT: VentikVariant.WATER.value,
            CONF_HOST: "10.1.0.21",
            CONF_PORT: 4002,
            CONF_UNIT_ID: 1,
        },
    )


def assert_no_deprecations(caplog: pytest.LogCaptureFixture) -> None:
    """Assert no deprecation warnings were logged."""
    assert not [
        record
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and "deprecat" in record.getMessage().lower()
    ]


def patch_modbus_unit(unit: MockModbusUnit) -> Any:
    """Patch both async_get_unit and async_get_temporary_unit to hand out ``unit``."""

    @asynccontextmanager
    async def _temp_unit(*_args: Any, **_kwargs: Any) -> AsyncIterator[MockModbusUnit]:
        yield unit

    return (
        patch("custom_components.ventik.async_get_unit", return_value=unit),
        patch(
            "custom_components.ventik.config_flow.async_get_temporary_unit",
            side_effect=_temp_unit,
        ),
    )
