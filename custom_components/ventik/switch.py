"""Switch platform for Ventik-W writable coil options."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory

from .entity import VentikEntity, VentikEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class VentikSwitchEntityDescription(SwitchEntityDescription, VentikEntityDescription):
    """Describe a writable Ventik coil switch."""


FAN_LOW_SWITCH = VentikSwitchEntityDescription(
    key="fan_low_enabled",
    translation_key="fan_low_enabled",
    entity_category=EntityCategory.CONFIG,
    component="water_alarms",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Ventik switches supported by this controller variant."""
    runtime_data = entry.runtime_data
    if FAN_LOW_SWITCH.component in runtime_data.served_components:
        async_add_entities([VentikFanLowSwitch(runtime_data, FAN_LOW_SWITCH)])


class VentikFanLowSwitch(VentikEntity, SwitchEntity):
    """Enable automatic fan-speed reduction when heating capacity is low (Ventik-W)."""

    entity_description: VentikSwitchEntityDescription

    @property
    def is_on(self) -> bool | None:
        """Return whether Fan_low protection is enabled."""
        return self.coordinator.device.water_alarms.fan_low_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable Fan_low protection."""
        await self._async_set_state(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable Fan_low protection."""
        await self._async_set_state(False)

    async def _async_set_state(self, state: bool) -> None:
        await self._async_write(
            self.coordinator.device.water_alarms.write("fan_low_enabled", state)
        )
