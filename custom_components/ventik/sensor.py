"""Sensor platform for Ventik HVAC controllers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature

from .device import VentikDevice
from .entity import VentikEntity, VentikEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class VentikSensorEntityDescription(SensorEntityDescription, VentikEntityDescription):
    """Describe a sensor backed by a Ventik device attribute."""

    value_fn: Callable[[VentikDevice], float | int | None]


SENSOR_DESCRIPTIONS: tuple[VentikSensorEntityDescription, ...] = (
    VentikSensorEntityDescription(
        key="supply_temperature",
        translation_key="supply_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        component="measurements",
        value_fn=lambda d: d.measurements.supply_temperature,
    ),
    VentikSensorEntityDescription(
        key="heater_output",
        translation_key="heater_output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        component="measurements",
        value_fn=lambda d: d.measurements.heater_output,
    ),
    VentikSensorEntityDescription(
        key="fan_speed_output",
        translation_key="fan_speed_output",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        component="water_measurements",
        value_fn=lambda d: d.water_measurements.fan_speed_output,
    ),
    VentikSensorEntityDescription(
        key="outdoor_temperature",
        translation_key="outdoor_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        component="water_measurements",
        value_fn=lambda d: d.water_measurements.outdoor_temperature,
    ),
    VentikSensorEntityDescription(
        key="return_water_temperature",
        translation_key="return_water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        component="water_measurements",
        value_fn=lambda d: d.water_measurements.return_water_temperature,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Ventik sensors served by this controller's variant."""
    runtime_data = entry.runtime_data
    served = runtime_data.served_components
    async_add_entities(
        VentikSensor(runtime_data, description)
        for description in SENSOR_DESCRIPTIONS
        if description.component in served
    )


class VentikSensor(VentikEntity, SensorEntity):
    """Representation of a Ventik measurement sensor."""

    entity_description: VentikSensorEntityDescription

    @property
    def native_value(self) -> float | int | None:
        """Return the current sensor reading."""
        return self.entity_description.value_fn(self.coordinator.device)
