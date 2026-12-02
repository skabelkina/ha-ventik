"""Tests for Ventik setup, unload, and device registry registration."""

from __future__ import annotations

import logging
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ventik.const import DOMAIN

from .conftest import assert_no_deprecations, patch_modbus_unit


async def test_setup_and_unload_electric(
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

    assert mock_config_entry.state is ConfigEntryState.LOADED
    device_reg = dr.async_get(hass)
    device = device_reg.async_get_device_by_identifier(
        (DOMAIN, mock_config_entry.entry_id),
        mock_config_entry.entry_id,
    )
    assert device is not None
    assert device.name == "Ventik"
    assert device.manufacturer == "Ventmatika"
    assert device.model == "Ventik"

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    assert_no_deprecations(caplog)


async def test_unload_failure_enters_failed_unload(
    hass: HomeAssistant,
    mock_electric_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_electric_unit)
    with unit_patch:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    with patch.object(
        hass.config_entries,
        "async_unload_platforms",
        return_value=False,
    ):
        assert not await hass.config_entries.async_unload(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.FAILED_UNLOAD


async def test_setup_retries_on_connection_error(
    hass: HomeAssistant,
    mock_electric_unit: MockModbusUnit,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_electric_unit.fail_requests(ModbusConnectionError("offline"))
    mock_config_entry.add_to_hass(hass)
    unit_patch, _ = patch_modbus_unit(mock_electric_unit)
    with unit_patch:
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_conflict_enters_setup_error(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    with patch(
        "custom_components.ventik.async_get_unit",
        side_effect=HomeAssistantError("different link settings"),
    ):
        assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
