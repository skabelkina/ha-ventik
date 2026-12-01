"""Top-level Ventik Modbus device object over ``modbus-connection``."""

from __future__ import annotations

from collections.abc import Iterable
import logging
from typing import TYPE_CHECKING

from modbus_connection import ModbusConnectionError, ModbusError
from modbus_connection.model import Device, Raw, UpdateReport

from .protocol import (
    REFUSALS,
    RESET_COIL_ADDRESS,
    Control,
    ElectricAlarms,
    ElectricSettings,
    ElectricStatus,
    FanSpeedLevels,
    HeaterPiSettings,
    Measurements,
    ModbusSettings,
    MotorSettings,
    VentikComponent,
    VentikVariant,
    WaterAlarms,
    WaterMeasurements,
    WaterSettings,
    WaterStatus,
    model_name,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

_LOGGER = logging.getLogger(__name__)

READING_COMPONENTS: tuple[str, ...] = (
    "measurements",
    "water_measurements",
    "control",
    "electric_status",
    "water_status",
    "electric_alarms",
    "water_alarms",
)

SETTING_COMPONENTS: tuple[str, ...] = (
    "electric_settings",
    "water_settings",
    "fan_speed_levels",
    "heater_pi_settings",
    "motor_settings",
)

DIAGNOSTIC_ONLY_COMPONENTS: tuple[str, ...] = ("modbus_settings",)


class VentikDevice(Device):
    """Ventmatika Ventik HVAC controller reached through a ``ModbusUnit``."""

    def __init__(
        self,
        unit: ModbusUnit,
        variant: VentikVariant = VentikVariant.ELECTRIC,
    ) -> None:
        """Initialize component instances for a Ventik controller."""
        super().__init__(unit)
        self._variant = variant

        # Readings components
        self.measurements = Measurements(unit)
        self.water_measurements = WaterMeasurements(unit)
        self.control = Control(unit)
        self.electric_status = ElectricStatus(unit)
        self.water_status = WaterStatus(unit)
        self.electric_alarms = ElectricAlarms(unit)
        self.water_alarms = WaterAlarms(unit)

        # Settings components
        self.electric_settings = ElectricSettings(unit)
        self.water_settings = WaterSettings(unit)
        self.fan_speed_levels = FanSpeedLevels(unit)
        self.modbus_settings = ModbusSettings(unit)
        self.heater_pi_settings = HeaterPiSettings(unit)
        self.motor_settings = MotorSettings(unit)

        self._readings: tuple[str, ...] = tuple(
            name
            for name in READING_COMPONENTS
            if self._component_applies(getattr(self, name))
        )
        self._settings: tuple[str, ...] = tuple(
            name
            for name in SETTING_COMPONENTS
            if self._component_applies(getattr(self, name))
        )
        _LOGGER.debug(
            "Ventik variant %s (%s): readings=%s settings=%s",
            self._variant.value,
            self.model,
            self._readings,
            self._settings,
        )

    @property
    def variant(self) -> VentikVariant:
        """Return configured ``VentikVariant``."""
        return self._variant

    @property
    def model(self) -> str:
        """Return human-readable Ventik model string derived from ``variant``."""
        return model_name(self._variant)

    @property
    def status(self) -> ElectricStatus | WaterStatus:
        """Return active discrete-input status component for this variant."""
        if self._variant is VentikVariant.WATER:
            return self.water_status
        return self.electric_status

    @property
    def alarms(self) -> ElectricAlarms | WaterAlarms:
        """Return active coil-alarm component for this variant."""
        if self._variant is VentikVariant.WATER:
            return self.water_alarms
        return self.electric_alarms

    @property
    def readings_components(self) -> tuple[str, ...]:
        """Return component attribute names polled by ``async_update_readings()``."""
        return self._readings

    @property
    def settings_components(self) -> tuple[str, ...]:
        """Return component attribute names polled by ``async_update_settings()``."""
        return self._settings

    @property
    def connected(self) -> bool:
        """Return whether the underlying Modbus transport is currently connected."""
        return self.modbus_unit.connected

    def _component_applies(self, component: VentikComponent) -> bool:
        return self._variant in component.applies_to

    async def _async_retry_failed(self, report: UpdateReport) -> UpdateReport:
        """Retry transient per-component failures once when other components answered."""
        if not (report.failed and report.updated):
            return report
        updated: set[str] = set()
        failed: dict[str, ModbusError] = {}
        for name, first_err in report.failed.items():
            if isinstance(first_err, REFUSALS):
                failed[name] = first_err
                continue
            try:
                await getattr(self, name).async_update()
            except ModbusConnectionError:
                raise
            except ModbusError as err:
                failed[name] = err
            else:
                updated.add(name)
        return UpdateReport(report.updated | updated, failed)

    async def async_update_readings(self) -> UpdateReport:
        """Refresh live measurements, setpoints, status bits, and alarm coils."""
        report = await self.async_poll(self._readings)
        return await self._async_retry_failed(report)

    async def async_update_settings(self) -> UpdateReport:
        """Refresh controller configuration registers."""
        report = await self.async_poll(self._settings)
        return await self._async_retry_failed(report)

    async def async_update(self) -> UpdateReport:
        """Refresh both readings and settings components."""
        report = await self._async_retry_failed(await self.async_poll(self._readings))
        return await self._async_retry_failed(
            await self.async_poll(self._settings, report)
        )

    async def async_read_raw(self, names: Iterable[str] | None = None) -> Raw:
        """Read undecoded register and bit maps for all served components."""
        if names is None:
            diagnostic = tuple(
                name
                for name in DIAGNOSTIC_ONLY_COMPONENTS
                if self._component_applies(getattr(self, name))
            )
            targets = (*self._readings, *self._settings, *diagnostic)
        else:
            targets = tuple(names)
        return await super().async_read_raw(targets)

    async def async_reset(self) -> None:
        """Trigger a controller restart via write-only reset coil (wire coil 17)."""
        await self.modbus_unit.write_coil(RESET_COIL_ADDRESS, True)
