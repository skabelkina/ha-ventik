"""Binary sensor platform for Ventik operational outputs and alarm flags."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .device import VentikDevice
from .entity import VentikEntity, VentikEntityDescription

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class VentikBinarySensorEntityDescription(
    BinarySensorEntityDescription, VentikEntityDescription
):
    """Describe a binary sensor backed by a Ventik coil or discrete input."""

    is_on_fn: Callable[[VentikDevice], bool | None]


def _build_descriptions(
    device: VentikDevice,
) -> tuple[VentikBinarySensorEntityDescription, ...]:
    """Return binary sensor descriptions matched to this controller's active components."""
    status_comp = (
        "water_status"
        if "water_status" in device.readings_components
        else "electric_status"
    )
    alarms_comp = (
        "water_alarms"
        if "water_alarms" in device.readings_components
        else "electric_alarms"
    )

    descriptions: list[VentikBinarySensorEntityDescription] = [
        # Operational outputs (discrete inputs)
        VentikBinarySensorEntityDescription(
            key="supply_damper_open",
            translation_key="supply_damper_open",
            device_class=BinarySensorDeviceClass.OPENING,
            component=status_comp,
            is_on_fn=lambda d: d.status.supply_damper_open,
        ),
        # Hardware-verified coil alarms (matching existing Ventik Modbus setups)
        VentikBinarySensorEntityDescription(
            key="fire_alarm",
            translation_key="fire_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=alarms_comp,
            is_on_fn=lambda d: d.alarms.fire_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="filter_dirty",
            translation_key="filter_dirty",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=alarms_comp,
            is_on_fn=lambda d: d.alarms.filter_dirty,
        ),
        VentikBinarySensorEntityDescription(
            key="fan_overheat_alarm",
            translation_key="fan_overheat_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=alarms_comp,
            is_on_fn=lambda d: d.alarms.fan_overheat_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="low_voltage_alarm",
            translation_key="low_voltage_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=alarms_comp,
            is_on_fn=lambda d: d.alarms.low_voltage_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="overheat_alarm",
            translation_key="overheat_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=alarms_comp,
            is_on_fn=lambda d: d.alarms.overheat_alarm,
        ),
        # Additional diagnostic alarms (discrete inputs)
        VentikBinarySensorEntityDescription(
            key="any_alarm",
            translation_key="any_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=status_comp,
            is_on_fn=lambda d: d.status.any_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="cold_spell_alarm",
            translation_key="cold_spell_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=status_comp,
            is_on_fn=lambda d: d.status.cold_spell_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="supply_overheat_alarm",
            translation_key="supply_overheat_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=status_comp,
            is_on_fn=lambda d: d.status.supply_overheat_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="any_sensor_alarm",
            translation_key="any_sensor_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=status_comp,
            is_on_fn=lambda d: d.status.any_sensor_alarm,
        ),
        VentikBinarySensorEntityDescription(
            key="supply_temp_sensor_alarm",
            translation_key="supply_temp_sensor_alarm",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            component=alarms_comp,
            is_on_fn=lambda d: d.alarms.supply_temp_sensor_alarm,
        ),
    ]

    if status_comp == "water_status":
        descriptions.extend(
            [
                VentikBinarySensorEntityDescription(
                    key="water_pump_active",
                    translation_key="water_pump_active",
                    device_class=BinarySensorDeviceClass.RUNNING,
                    component="water_status",
                    is_on_fn=lambda d: d.water_status.water_pump_active,
                ),
                VentikBinarySensorEntityDescription(
                    key="dx_cooling_active",
                    translation_key="dx_cooling_active",
                    device_class=BinarySensorDeviceClass.COLD,
                    component="water_status",
                    is_on_fn=lambda d: d.water_status.dx_cooling_active,
                ),
                VentikBinarySensorEntityDescription(
                    key="fan_low_active",
                    translation_key="fan_low_active",
                    device_class=BinarySensorDeviceClass.RUNNING,
                    entity_category=EntityCategory.DIAGNOSTIC,
                    component="water_status",
                    is_on_fn=lambda d: d.water_status.fan_low_active,
                ),
                VentikBinarySensorEntityDescription(
                    key="water_freeze_alarm",
                    translation_key="water_freeze_alarm",
                    device_class=BinarySensorDeviceClass.PROBLEM,
                    entity_category=EntityCategory.DIAGNOSTIC,
                    component="water_status",
                    is_on_fn=lambda d: d.water_status.water_freeze_alarm,
                ),
                VentikBinarySensorEntityDescription(
                    key="return_water_temp_sensor_alarm",
                    translation_key="return_water_temp_sensor_alarm",
                    device_class=BinarySensorDeviceClass.PROBLEM,
                    entity_category=EntityCategory.DIAGNOSTIC,
                    component="water_alarms",
                    is_on_fn=lambda d: d.water_alarms.return_water_temp_sensor_alarm,
                ),
                VentikBinarySensorEntityDescription(
                    key="outdoor_temp_sensor_alarm",
                    translation_key="outdoor_temp_sensor_alarm",
                    device_class=BinarySensorDeviceClass.PROBLEM,
                    entity_category=EntityCategory.DIAGNOSTIC,
                    component="water_alarms",
                    is_on_fn=lambda d: d.water_alarms.outdoor_temp_sensor_alarm,
                ),
            ]
        )

    return tuple(descriptions)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Ventik binary sensors."""
    runtime_data = entry.runtime_data
    async_add_entities(
        VentikBinarySensor(runtime_data, description)
        for description in _build_descriptions(runtime_data.device)
    )


class VentikBinarySensor(VentikEntity, BinarySensorEntity):
    """Representation of a Ventik binary status or alarm flag."""

    entity_description: VentikBinarySensorEntityDescription

    @property
    def is_on(self) -> bool | None:
        """Return the current boolean state."""
        return self.entity_description.is_on_fn(self.coordinator.device)
