"""Binary sensor platform for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ThermoProConfigEntry, ThermoProUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TP25 binary sensors."""
    async_add_entities([TP25AlarmRingingBinarySensor(entry.runtime_data)])


class TP25AlarmRingingBinarySensor(
    CoordinatorEntity[ThermoProUpdateCoordinator], BinarySensorEntity
):
    """Report whether the hub's alarm flag is currently set."""

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        """Initialize the hub alarm-ringing entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.connection.address}_alarm_ringing"
        self._attr_name = "Alarm ringing"
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return self.coordinator.connected

    @property
    def is_on(self) -> bool | None:
        """Return the alarm bit from the latest stream frame."""
        state = self.coordinator.data
        return state.alarm_ringing if state is not None else None


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
