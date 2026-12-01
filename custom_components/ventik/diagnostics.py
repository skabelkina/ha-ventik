"""Diagnostics support for the Ventik integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_DEVICE, CONF_HOST
from modbus_connection import ModbusError

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .coordinator import VentikConfigEntry

TO_REDACT = {CONF_HOST, CONF_DEVICE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VentikConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a Ventik config entry, including raw register dump."""
    runtime_data = entry.runtime_data
    device = runtime_data.device
    raw = read_error = None
    try:
        raw = await device.async_read_raw()
    except ModbusError as err:
        read_error = str(err) or type(err).__name__

    return async_redact_data(
        {
            "config_entry": dict(entry.data),
            "model": device.model,
            "variant": device.variant.value,
            "readings_components": list(device.readings_components),
            "settings_components": list(device.settings_components),
            "readings_report": (
                {
                    "updated": sorted(runtime_data.readings.data.updated),
                    "failed": {
                        name: str(err)
                        for name, err in runtime_data.readings.data.failed.items()
                    },
                }
                if runtime_data.readings.data is not None
                else None
            ),
            "settings_report": (
                {
                    "updated": sorted(runtime_data.settings.data.updated),
                    "failed": {
                        name: str(err)
                        for name, err in runtime_data.settings.data.failed.items()
                    },
                }
                if runtime_data.settings.data is not None
                else None
            ),
            "connected": device.connected,
            "read_error": read_error,
            "raw": raw,
        },
        TO_REDACT,
    )
