"""Number platform for writable Ventik controller configuration registers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)

from .device import VentikDevice
from .entity import VentikEntity, VentikEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class VentikNumberEntityDescription(NumberEntityDescription, VentikEntityDescription):
    """Describe a writable numeric setting on a Ventik component."""

    field: str
    value_fn: Callable[[VentikDevice], float | int | None]


NUMBER_DESCRIPTIONS: tuple[VentikNumberEntityDescription, ...] = (
    VentikNumberEntityDescription(
        key="heater_pi_kp",
        translation_key="heater_pi_kp",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_min_value=0.1,
        native_max_value=10.0,
        native_step=0.1,
        component="heater_pi_settings",
        field="heater_pi_kp",
        value_fn=lambda d: d.heater_pi_settings.heater_pi_kp,
    ),
    VentikNumberEntityDescription(
        key="heater_pi_ki",
        translation_key="heater_pi_ki",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_min_value=0.01,
        native_max_value=2.0,
        native_step=0.01,
        component="heater_pi_settings",
        field="heater_pi_ki",
        value_fn=lambda d: d.heater_pi_settings.heater_pi_ki,
    ),
    VentikNumberEntityDescription(
        key="stop_delay",
        translation_key="stop_delay",
        device_class=NumberDeviceClass.DURATION,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        native_min_value=0,
        native_max_value=120,
        native_step=1,
        component="electric_settings",
        field="stop_delay",
        value_fn=lambda d: d.electric_settings.stop_delay,
    ),
    VentikNumberEntityDescription(
        key="water_critical_temperature",
        translation_key="water_critical_temperature",
        device_class=NumberDeviceClass.TEMPERATURE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=-10,
        native_max_value=5,
        native_step=1,
        component="water_settings",
        field="water_critical_temperature",
        value_fn=lambda d: d.water_settings.water_critical_temperature,
    ),
    VentikNumberEntityDescription(
        key="antifrost_p_band",
        translation_key="antifrost_p_band",
        device_class=NumberDeviceClass.TEMPERATURE_DELTA,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=5,
        native_max_value=10,
        native_step=1,
        component="water_settings",
        field="antifrost_p_band",
        value_fn=lambda d: d.water_settings.antifrost_p_band,
    ),
    VentikNumberEntityDescription(
        key="speed_pi_kp",
        translation_key="speed_pi_kp",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_min_value=1.0,
        native_max_value=10.0,
        native_step=0.1,
        component="water_settings",
        field="speed_pi_kp",
        value_fn=lambda d: d.water_settings.speed_pi_kp,
    ),
    VentikNumberEntityDescription(
        key="speed_pi_ki",
        translation_key="speed_pi_ki",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        native_min_value=0.01,
        native_max_value=2.0,
        native_step=0.01,
        component="water_settings",
        field="speed_pi_ki",
        value_fn=lambda d: d.water_settings.speed_pi_ki,
    ),
    VentikNumberEntityDescription(
        key="saf_low",
        translation_key="saf_low",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        mode=NumberMode.BOX,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=20,
        native_max_value=100,
        native_step=1,
        component="fan_speed_levels",
        field="saf_low",
        value_fn=lambda d: d.fan_speed_levels.saf_low,
    ),
    VentikNumberEntityDescription(
        key="saf_medium",
        translation_key="saf_medium",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        mode=NumberMode.BOX,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=20,
        native_max_value=100,
        native_step=1,
        component="fan_speed_levels",
        field="saf_medium",
        value_fn=lambda d: d.fan_speed_levels.saf_medium,
    ),
    VentikNumberEntityDescription(
        key="saf_high",
        translation_key="saf_high",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        mode=NumberMode.BOX,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=20,
        native_max_value=100,
        native_step=1,
        component="fan_speed_levels",
        field="saf_high",
        value_fn=lambda d: d.fan_speed_levels.saf_high,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up writable Ventik configuration numbers."""
    runtime_data = entry.runtime_data
    served = runtime_data.served_components
    async_add_entities(
        VentikNumber(runtime_data, description)
        for description in NUMBER_DESCRIPTIONS
        if description.component in served
    )


class VentikNumber(VentikEntity, NumberEntity):
    """Representation of a writable Ventik numeric configuration register."""

    entity_description: VentikNumberEntityDescription

    @property
    def native_value(self) -> float | None:
        """Return the current setting value."""
        value = self.entity_description.value_fn(self.coordinator.device)
        return float(value) if value is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Write a new setting value to the controller."""
        component = getattr(self.coordinator.device, self.entity_description.component)
        await self._async_write(component.write(self.entity_description.field, value))
