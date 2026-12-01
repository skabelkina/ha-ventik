"""Select platform for Ventik-W motor type configuration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .entity import VentikEntity, VentikEntityDescription
from .protocol import FanType

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry

PARALLEL_UPDATES = 1

_OPTION_TO_FAN_TYPE: dict[str, FanType] = {
    "ac": FanType.AC,
    "ec": FanType.EC,
}
_FAN_TYPE_TO_OPTION: dict[FanType, str] = {
    motor: option for option, motor in _OPTION_TO_FAN_TYPE.items()
}


@dataclass(frozen=True, kw_only=True)
class VentikSelectEntityDescription(SelectEntityDescription, VentikEntityDescription):
    """Describe a Ventik select entity."""


FAN_TYPE_SELECT = VentikSelectEntityDescription(
    key="fan_type",
    translation_key="fan_type",
    entity_category=EntityCategory.CONFIG,
    options=list(_OPTION_TO_FAN_TYPE),
    component="motor_settings",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Ventik select entities supported by this controller variant."""
    runtime_data = entry.runtime_data
    if FAN_TYPE_SELECT.component in runtime_data.served_components:
        async_add_entities([VentikFanTypeSelect(runtime_data, FAN_TYPE_SELECT)])


class VentikFanTypeSelect(VentikEntity, SelectEntity):
    """Select AC or EC fan motor control mode on Ventik-W controllers."""

    entity_description: VentikSelectEntityDescription

    @property
    def current_option(self) -> str | None:
        """Return the active motor type option."""
        motor = self.coordinator.device.motor_settings.fan_type
        if motor is None:
            return None
        return _FAN_TYPE_TO_OPTION.get(motor)

    async def async_select_option(self, option: str) -> None:
        """Write the selected motor type to holding register 329."""
        if (motor := _OPTION_TO_FAN_TYPE.get(option)) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_fan_type",
                translation_placeholders={"option": option},
            )
        await self._async_write(
            self.coordinator.device.motor_settings.write("fan_type", motor)
        )
