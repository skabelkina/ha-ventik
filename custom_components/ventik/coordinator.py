"""Data update coordinator and runtime data for Ventik HVAC controllers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from functools import cached_property
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from modbus_connection import ModbusError

from .const import DOMAIN, LOGGER, MANUFACTURER
from .device import VentikDevice
from .protocol import UpdateReport

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


@dataclass
class VentikRuntimeData:
    """Runtime objects owned by a loaded Ventik config entry."""

    device: VentikDevice
    readings: VentikDataUpdateCoordinator
    settings: VentikDataUpdateCoordinator

    @property
    def served_components(self) -> frozenset[str]:
        """Return every component attribute polled for this controller variant."""
        return frozenset(self.device.readings_components) | frozenset(
            self.device.settings_components
        )

    def coordinator_for(self, component: str) -> VentikDataUpdateCoordinator:
        """Return the coordinator responsible for polling ``component``."""
        if component in self.device.readings_components:
            return self.readings
        return self.settings


type VentikConfigEntry = ConfigEntry[VentikRuntimeData]


class VentikDataUpdateCoordinator(DataUpdateCoordinator[UpdateReport]):
    """Coordinate polling one component group on a Ventik controller."""

    config_entry: VentikConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: VentikConfigEntry,
        device: VentikDevice,
        poll: Callable[[], Awaitable[UpdateReport]],
        interval: timedelta,
        *,
        group: str = "",
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{entry.title} ({group})" if group else entry.title,
            update_interval=interval,
        )
        self.device = device
        self._poll = poll
        self._failed: frozenset[str] = frozenset()

    @cached_property
    def device_info(self) -> dr.DeviceInfo:
        """Return device registry metadata keyed by the immutable config entry ID."""
        return dr.DeviceInfo(
            identifiers={(DOMAIN, self.config_entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=self.device.model,
            name=self.config_entry.title,
        )

    async def _async_update_data(self) -> UpdateReport:
        """Fetch the latest register and bit state for this coordinator's group."""
        try:
            report = await self._poll()
        except ModbusError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="modbus_error",
            ) from err

        if not report.updated:
            errors = list(report.failed.values())
            if not errors:
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="no_component_answered",
                )
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="no_component_answered",
            ) from ExceptionGroup("all Ventik components failed to refresh", errors)

        for name in sorted(report.failed.keys() - self._failed):
            LOGGER.warning(
                "%s: component %s failed to refresh: %s",
                self.name,
                name,
                report.failed[name],
            )
        for name in sorted(self._failed & report.updated):
            LOGGER.info("%s: component %s is available again", self.name, name)
        self._failed = frozenset(report.failed)
        return report
