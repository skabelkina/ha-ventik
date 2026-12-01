"""Tests for the Ventik climate entity."""

from __future__ import annotations

from homeassistant.components.climate import (
    ATTR_FAN_MODE,
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODE,
    DOMAIN as CLIMATE_DOMAIN,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    FAN_OFF,
    SERVICE_SET_FAN_MODE,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_TEMPERATURE,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import patch_modbus_unit


async def test_climate_electric_reads_and_writes(
    hass: HomeAssistant,
    mock_electric_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_electric_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        entity_id = "climate.ventik"
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.AUTO
        assert state.attributes["current_temperature"] == 21.5
        assert state.attributes["temperature"] == 21.0
        assert state.attributes["min_temp"] == 0.0
        assert state.attributes["max_temp"] == 30.0
        assert state.attributes[ATTR_FAN_MODE] == FAN_MEDIUM
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.HEATING

        # Change target temperature
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: 24},
            blocking=True,
        )
        assert mock_electric_unit.holding[1] == 24

        # Change fan mode to high
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_FAN_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_FAN_MODE: FAN_HIGH},
            blocking=True,
        )
        assert mock_electric_unit.holding[0] == 3

        # Turn off via HVAC mode
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_HVAC_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.OFF},
            blocking=True,
        )
        assert mock_electric_unit.holding[0] == 0
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.OFF
        assert state.attributes[ATTR_FAN_MODE] == FAN_OFF
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.OFF

        # Turn back on restores last active fan speed (HIGH = 3)
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_HVAC_MODE,
            {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.AUTO},
            blocking=True,
        )
        assert mock_electric_unit.holding[0] == 3

        # Unsupported HVAC mode and fan mode raise ServiceValidationError
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_HVAC_MODE,
                {ATTR_ENTITY_ID: entity_id, ATTR_HVAC_MODE: HVACMode.HEAT},
                blocking=True,
            )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_FAN_MODE,
                {ATTR_ENTITY_ID: entity_id, ATTR_FAN_MODE: "turbo"},
                blocking=True,
            )

        # Write error raises HomeAssistantError
        mock_electric_unit.fail_write(1, ModbusConnectionError("lost"))
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                CLIMATE_DOMAIN,
                SERVICE_SET_TEMPERATURE,
                {ATTR_ENTITY_ID: entity_id, ATTR_TEMPERATURE: 20},
                blocking=True,
            )


async def test_climate_water_cooling_and_fan_actions(
    hass: HomeAssistant,
    mock_water_unit: MockModbusUnit,
    mock_water_config_entry: MockConfigEntry,
) -> None:
    mock_water_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_water_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_water_config_entry.entry_id)
        await hass.async_block_till_done()

        entity_id = "climate.ventik_w"
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == HVACMode.AUTO
        assert state.attributes[ATTR_FAN_MODE] == FAN_LOW
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.COOLING

        # Turn off DX cooling with 0% heater output -> FAN action
        mock_water_unit.discrete[29] = False
        await mock_water_config_entry.runtime_data.readings.async_refresh()
        await hass.async_block_till_done()
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.FAN
