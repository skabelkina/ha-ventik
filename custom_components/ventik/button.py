"""Button platform for Ventik controller commands."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory

from .entity import VentikEntity, VentikEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class VentikButtonEntityDescription(ButtonEntityDescription, VentikEntityDescription):
    """Describe a Ventik action button."""


RESET_BUTTON = VentikButtonEntityDescription(
    key="reset",
    translation_key="reset",
    device_class=ButtonDeviceClass.RESTART,
    entity_category=EntityCategory.CONFIG,
    component="control",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Ventik controller restart button."""
    async_add_entities([VentikResetButton(entry.runtime_data, RESET_BUTTON)])


class VentikResetButton(VentikEntity, ButtonEntity):
    """Trigger a controller restart via Modbus reset coil."""

    entity_description: VentikButtonEntityDescription

    async def async_press(self) -> None:
        """Send the restart command to the controller."""
        await self._async_write(self.coordinator.device.async_reset(), refresh=False)
