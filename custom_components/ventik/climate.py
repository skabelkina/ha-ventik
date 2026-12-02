"""Climate platform for Ventik HVAC controllers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    FAN_OFF,
    ClimateEntity,
    ClimateEntityDescription,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .entity import VentikEntity, VentikEntityDescription
from .protocol import (
    MAX_TARGET_TEMPERATURE,
    MIN_TARGET_TEMPERATURE,
    FanSpeed,
    WaterStatus,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import VentikConfigEntry, VentikRuntimeData

PARALLEL_UPDATES = 1

_SPEED_TO_FAN_MODE: dict[FanSpeed, str] = {
    FanSpeed.OFF: FAN_OFF,
    FanSpeed.LOW: FAN_LOW,
    FanSpeed.MEDIUM: FAN_MEDIUM,
    FanSpeed.HIGH: FAN_HIGH,
}

_FAN_MODE_TO_SPEED: dict[str, FanSpeed] = {
    mode: speed for speed, mode in _SPEED_TO_FAN_MODE.items()
}


@dataclass(frozen=True, kw_only=True)
class VentikClimateEntityDescription(ClimateEntityDescription, VentikEntityDescription):
    """Describe the primary Ventik climate entity."""


CLIMATE_DESCRIPTION = VentikClimateEntityDescription(
    key="hvac",
    component="control",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentikConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Ventik climate entity."""
    async_add_entities([VentikClimate(entry.runtime_data, CLIMATE_DESCRIPTION)])


class VentikClimate(VentikEntity, ClimateEntity):
    """Representation of a Ventik supply-air HVAC controller."""

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = float(MIN_TARGET_TEMPERATURE)
    _attr_max_temp = float(MAX_TARGET_TEMPERATURE)
    _attr_target_temperature_step = 1.0
    _attr_hvac_modes: ClassVar[list[HVACMode]] = [HVACMode.OFF, HVACMode.AUTO]
    _attr_fan_modes: ClassVar[list[str]] = [FAN_OFF, FAN_LOW, FAN_MEDIUM, FAN_HIGH]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(
        self,
        runtime_data: VentikRuntimeData,
        entity_description: VentikClimateEntityDescription,
    ) -> None:
        """Initialize the climate entity."""
        super().__init__(runtime_data, entity_description)
        initial_speed = runtime_data.device.control.fan_speed
        self._last_active_speed: FanSpeed = (
            initial_speed
            if initial_speed is not None and initial_speed is not FanSpeed.OFF
            else FanSpeed.LOW
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Track the latest active fan speed before writing updated state."""
        speed = self.coordinator.device.control.fan_speed
        if speed is not None and speed is not FanSpeed.OFF:
            self._last_active_speed = speed
        super()._handle_coordinator_update()

    @property
    def native_current_temperature(self) -> float | None:
        """Return the measured supply air temperature."""
        return self.coordinator.device.measurements.supply_temperature

    @property
    def native_target_temperature(self) -> float | None:
        """Return the configured target supply air temperature."""
        target = self.coordinator.device.control.target_temperature
        return float(target) if target is not None else None

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return ``OFF`` when fan speed is 0, otherwise ``AUTO``."""
        speed = self.coordinator.device.control.fan_speed
        if speed is None:
            return None
        if speed is FanSpeed.OFF:
            return HVACMode.OFF
        return HVACMode.AUTO

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return the live operating action derived from fan, heater, and DX state."""
        device = self.coordinator.device
        speed = device.control.fan_speed
        if speed is None:
            return None
        if speed is FanSpeed.OFF:
            return HVACAction.OFF
        status = device.status
        if isinstance(status, WaterStatus) and status.dx_cooling_active:
            return HVACAction.COOLING
        if (device.measurements.heater_output or 0) > 0:
            return HVACAction.HEATING
        return HVACAction.FAN

    @property
    def fan_mode(self) -> str | None:
        """Return the active fan speed mode."""
        speed = self.coordinator.device.control.fan_speed
        if speed is None:
            return None
        return _SPEED_TO_FAN_MODE.get(speed)

    def _resolve_hvac_speed(self, hvac_mode: HVACMode) -> FanSpeed:
        """Validate an HVAC mode and map it to a Ventik fan speed."""
        if hvac_mode not in self._attr_hvac_modes:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_hvac_mode",
                translation_placeholders={"hvac_mode": str(hvac_mode)},
            )
        return FanSpeed.OFF if hvac_mode == HVACMode.OFF else self._last_active_speed

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn the unit off (speed 0) or on (restore last active fan speed)."""
        target_speed = self._resolve_hvac_speed(hvac_mode)
        await self._async_write(
            self.coordinator.device.control.write("fan_speed", target_speed)
        )

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set the fan speed step (``off``, ``low``, ``medium``, or ``high``)."""
        if (speed := _FAN_MODE_TO_SPEED.get(fan_mode)) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_fan_mode",
                translation_placeholders={"fan_mode": fan_mode},
            )
        if speed is not FanSpeed.OFF:
            self._last_active_speed = speed
        await self._async_write(
            self.coordinator.device.control.write("fan_speed", speed)
        )

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Write a new target supply air temperature (0..30 °C) and/or HVAC mode."""
        hvac_mode: HVACMode | None = kwargs.get(ATTR_HVAC_MODE)
        temperature = kwargs.get(ATTR_TEMPERATURE)

        target_speed = (
            self._resolve_hvac_speed(hvac_mode) if hvac_mode is not None else None
        )
        target_temp = round(float(temperature)) if temperature is not None else None
        if target_speed is None and target_temp is None:
            return

        async def _async_apply() -> None:
            control = self.coordinator.device.control
            if target_temp is not None:
                await control.write("target_temperature", target_temp)
            if target_speed is not None:
                await control.write("fan_speed", target_speed)

        await self._async_write(_async_apply())

    async def async_turn_on(self) -> None:
        """Turn the Ventik unit on."""
        await self.async_set_hvac_mode(HVACMode.AUTO)

    async def async_turn_off(self) -> None:
        """Turn the Ventik unit off."""
        await self.async_set_hvac_mode(HVACMode.OFF)
