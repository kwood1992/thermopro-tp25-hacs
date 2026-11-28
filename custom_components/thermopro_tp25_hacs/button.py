"""Button platform for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .commands import async_write
from .coordinator import ThermoProConfigEntry, ThermoProUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TP25 buttons."""
    async_add_entities([TP25SilenceAlarmButton(entry.runtime_data)])


class TP25SilenceAlarmButton(
    CoordinatorEntity[ThermoProUpdateCoordinator], ButtonEntity
):
    """Silence a currently sounding hub alarm."""

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        """Initialize the silence button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.connection.address}_silence_alarm"
        self._attr_name = "Silence alarm"
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return bool(self.coordinator.connected)

    async def async_press(self) -> None:
        """Write 0x27 to silence the hub's current alarm."""
        await async_write(
            self.coordinator.connection.silence_alarm(), "Silencing the TP25 alarm"
        )


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
