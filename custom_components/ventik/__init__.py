"""The Ventik integration."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.components.modbus import async_get_unit
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .config_flow import connection_params
from .const import (
    CONF_UNIT_ID,
    CONF_VARIANT,
    DOMAIN,
    SCAN_INTERVAL,
    SETTINGS_SCAN_INTERVAL,
)
from .coordinator import (
    VentikConfigEntry,
    VentikDataUpdateCoordinator,
    VentikRuntimeData,
)
from .device import VentikDevice
from .protocol import VentikVariant

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(hass: HomeAssistant, entry: VentikConfigEntry) -> bool:
    """Set up Ventik from a config entry."""
    try:
        unit = async_get_unit(
            hass,
            entry,
            connection_params(entry.data),
            entry.data[CONF_UNIT_ID],
        )
    except HomeAssistantError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="connection_conflict",
            translation_placeholders={"error": str(err) or type(err).__name__},
        ) from err
    device = VentikDevice(
        unit,
        VentikVariant(entry.data.get(CONF_VARIANT, VentikVariant.ELECTRIC)),
    )

    readings = VentikDataUpdateCoordinator(
        hass,
        entry,
        device,
        device.async_update_readings,
        timedelta(seconds=SCAN_INTERVAL),
        group="readings",
    )
    settings = VentikDataUpdateCoordinator(
        hass,
        entry,
        device,
        device.async_update_settings,
        timedelta(seconds=SETTINGS_SCAN_INTERVAL),
        group="settings",
    )

    await readings.async_config_entry_first_refresh()
    await settings.async_refresh()

    entry.runtime_data = VentikRuntimeData(
        device=device,
        readings=readings,
        settings=settings,
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VentikConfigEntry) -> bool:
    """Unload a Ventik config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
