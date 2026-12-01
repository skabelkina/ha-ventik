"""Base entity class for Ventik devices."""

from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from modbus_connection import ModbusError

from .const import DOMAIN
from .coordinator import VentikDataUpdateCoordinator, VentikRuntimeData


@dataclass(frozen=True, kw_only=True)
class VentikEntityDescription(EntityDescription):
    """Describe an entity backed by one Ventik Modbus component."""

    component: str


class VentikEntity(CoordinatorEntity[VentikDataUpdateCoordinator]):
    """Shared base entity for all Ventik platforms."""

    _attr_has_entity_name = True
    entity_description: VentikEntityDescription

    def __init__(
        self,
        runtime_data: VentikRuntimeData,
        entity_description: VentikEntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(runtime_data.coordinator_for(entity_description.component))
        self.entity_description = entity_description
        self._attr_unique_id = (
            f"{self.coordinator.config_entry.entry_id}_{entity_description.key}"
        )
        self._attr_device_info = self.coordinator.device_info

    @property
    def available(self) -> bool:
        """Return whether this entity's backing component refreshed successfully."""
        if not super().available or self.coordinator.data is None:
            return False
        return self.entity_description.component not in self.coordinator.data.failed

    async def _async_write(
        self, action: Awaitable[None], *, refresh: bool = True
    ) -> None:
        """Run a Modbus write, translating errors and refreshing coordinator state."""
        try:
            await action
        except (ModbusError, ValueError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err) or type(err).__name__},
            ) from err
        if refresh:
            await self.coordinator.async_refresh()
