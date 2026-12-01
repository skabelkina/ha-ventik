"""Tests for Ventik diagnostics download."""

from __future__ import annotations

from homeassistant.components.diagnostics import REDACTED
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ventik.diagnostics import async_get_config_entry_diagnostics

from .conftest import patch_modbus_unit


async def test_diagnostics_payload_and_redaction(
    hass: HomeAssistant,
    mock_electric_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_electric_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

        diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)
        assert diag["config_entry"][CONF_HOST] == REDACTED
        assert diag["model"] == "Ventik"
        assert diag["variant"] == "electric"
        assert diag["read_error"] is None
        assert diag["raw"]["input"][0] == 215
        assert diag["raw"]["holding"][301] == 1
        assert diag["raw"]["holding"][310] == 30
        assert diag["connected"] is True

        # Raw read error is captured instead of crashing diagnostics download
        mock_electric_unit.fail_requests(ModbusConnectionError("disconnected"))
        diag_err = await async_get_config_entry_diagnostics(hass, mock_config_entry)
        assert diag_err["raw"] is None
        assert diag_err["read_error"] == "disconnected"
