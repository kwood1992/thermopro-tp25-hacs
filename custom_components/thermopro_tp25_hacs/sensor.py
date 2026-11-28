"""Sensor platform for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from thermopro_tp25_ble import NUM_PROBES

from .coordinator import ThermoProConfigEntry, ThermoProUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TP25 sensors."""
    coordinator = entry.runtime_data

    async_add_entities(
        [TP25ProbeSensor(coordinator, index) for index in range(1, NUM_PROBES + 1)]
        + [TP25BatterySensor(coordinator)]
    )


class _TP25BaseSensor(CoordinatorEntity[ThermoProUpdateCoordinator], SensorEntity):
    """Common base for the TP25 sensors."""

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self.coordinator = coordinator

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return bool(self.coordinator.connected)


class TP25ProbeSensor(_TP25BaseSensor):
    """Sensor for a single temperature probe."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: ThermoProUpdateCoordinator, index: int) -> None:
        """Initialize the probe sensor."""
        super().__init__(coordinator)
        self._index = index  # 1-based, matching the library's ProbeState.index
        self._attr_unique_id = f"{coordinator.connection.address}_probe_{index}"
        self._attr_name = f"Probe {index}"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self) -> float | None:
        """Return the probe's temperature, always Celsius."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.probes[self._index - 1].temperature


class TP25BatterySensor(_TP25BaseSensor):
    """Sensor for the hub's battery level."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        """Initialize the battery sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.connection.address}_battery"
        self._attr_name = "Battery"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self) -> int | None:
        """Return the hub's battery percentage."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.battery


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
