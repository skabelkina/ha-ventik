"""Tests for Ventik sensor, binary_sensor, number, switch, select, and button entities."""

from __future__ import annotations

import logging

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.components.number import (
    ATTR_VALUE,
    DOMAIN as NUMBER_DOMAIN,
    SERVICE_SET_VALUE,
)
from homeassistant.components.select import (
    ATTR_OPTION,
    DOMAIN as SELECT_DOMAIN,
    SERVICE_SELECT_OPTION,
)
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from modbus_connection import IllegalDataAddressError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ventik.protocol import RESET_COIL_ADDRESS

from .conftest import assert_no_deprecations, patch_modbus_unit


async def test_electric_entities_and_partial_unavailability(
    hass: HomeAssistant,
    mock_electric_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_electric_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        entry_id = mock_config_entry.entry_id

        # Sensors: electric sensors exist, water sensors do not
        supply_temp = ent_reg.async_get_entity_id(
            "sensor", "ventik", f"{entry_id}_supply_temperature"
        )
        heater_out = ent_reg.async_get_entity_id(
            "sensor", "ventik", f"{entry_id}_heater_output"
        )
        assert supply_temp is not None
        assert heater_out is not None
        assert hass.states.get(supply_temp).state == "21.5"  # type: ignore[union-attr]
        assert hass.states.get(heater_out).state == "45"  # type: ignore[union-attr]
        assert (
            ent_reg.async_get_entity_id(
                "sensor", "ventik", f"{entry_id}_outdoor_temperature"
            )
            is None
        )

        # Binary sensors
        damper = ent_reg.async_get_entity_id(
            "binary_sensor", "ventik", f"{entry_id}_supply_damper_open"
        )
        filt = ent_reg.async_get_entity_id(
            "binary_sensor", "ventik", f"{entry_id}_filter_dirty"
        )
        assert damper is not None
        assert filt is not None
        assert hass.states.get(damper).state == STATE_ON  # type: ignore[union-attr]
        assert hass.states.get(filt).state == STATE_ON  # type: ignore[union-attr]

        # Writable number (stop_delay)
        stop_delay = ent_reg.async_get_entity_id(
            "number", "ventik", f"{entry_id}_stop_delay"
        )
        assert stop_delay is not None
        assert hass.states.get(stop_delay).state == "60.0"  # type: ignore[union-attr]
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: stop_delay, ATTR_VALUE: 45},
            blocking=True,
        )
        assert mock_electric_unit.holding[8] == 45

        # Reset button
        writes: list[tuple[int, list[bool] | list[int]]] = []
        mock_electric_unit.on_write(lambda e: writes.append((e.address, e.values)))
        reset_btn = ent_reg.async_get_entity_id("button", "ventik", f"{entry_id}_reset")
        assert reset_btn is not None
        await hass.services.async_call(
            BUTTON_DOMAIN,
            SERVICE_PRESS,
            {ATTR_ENTITY_ID: reset_btn},
            blocking=True,
        )
        assert (RESET_COIL_ADDRESS, [True]) in writes

        # Partial component failure marks only that component's entities unavailable
        mock_electric_unit.fail_read(8, IllegalDataAddressError())
        await mock_config_entry.runtime_data.settings.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(stop_delay).state == STATE_UNAVAILABLE  # type: ignore[union-attr]
        kp_entity = ent_reg.async_get_entity_id(
            "number", "ventik", f"{entry_id}_heater_pi_kp"
        )
        assert kp_entity is not None
        assert hass.states.get(kp_entity).state == "3.0"  # type: ignore[union-attr]

    assert_no_deprecations(caplog)


async def test_water_specific_entities(
    hass: HomeAssistant,
    mock_water_unit: MockModbusUnit,
    mock_water_config_entry: MockConfigEntry,
) -> None:
    mock_water_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_water_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_water_config_entry.entry_id)
        await hass.async_block_till_done()

        ent_reg = er.async_get(hass)
        entry_id = mock_water_config_entry.entry_id

        outdoor = ent_reg.async_get_entity_id(
            "sensor", "ventik", f"{entry_id}_outdoor_temperature"
        )
        water_temp = ent_reg.async_get_entity_id(
            "sensor", "ventik", f"{entry_id}_return_water_temperature"
        )
        assert outdoor is not None
        assert water_temp is not None
        assert hass.states.get(outdoor).state == "-5.5"  # type: ignore[union-attr]
        assert hass.states.get(water_temp).state == "34.2"  # type: ignore[union-attr]

        # Fan_low switch
        fan_low = ent_reg.async_get_entity_id(
            "switch", "ventik", f"{entry_id}_fan_low_enabled"
        )
        assert fan_low is not None
        assert hass.states.get(fan_low).state == STATE_ON  # type: ignore[union-attr]
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_OFF,
            {ATTR_ENTITY_ID: fan_low},
            blocking=True,
        )
        assert mock_water_unit.coil[40] is False
        assert hass.states.get(fan_low).state == STATE_OFF  # type: ignore[union-attr]

        # Fan type select
        fan_type = ent_reg.async_get_entity_id(
            "select", "ventik", f"{entry_id}_fan_type"
        )
        assert fan_type is not None
        assert hass.states.get(fan_type).state == "ec"  # type: ignore[union-attr]
        await hass.services.async_call(
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_ENTITY_ID: fan_type, ATTR_OPTION: "ac"},
            blocking=True,
        )
        assert mock_water_unit.holding[329] == 0
        assert hass.states.get(fan_type).state == "ac"  # type: ignore[union-attr]
