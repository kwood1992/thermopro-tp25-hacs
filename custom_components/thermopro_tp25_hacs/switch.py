"""Switch platform for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.switch import SwitchEntity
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
    """Set up TP25 switches."""
    async_add_entities([TP25BuzzerSwitch(entry.runtime_data)])


class TP25BuzzerSwitch(CoordinatorEntity[ThermoProUpdateCoordinator], SwitchEntity):
    """Hub alarm sound: off silences the buzzer, not alarm detection."""

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        """Initialize the hub buzzer switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.connection.address}_buzzer"
        self._attr_name = "Hub alarm sound"
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return bool(self.coordinator.connected)

    @property
    def is_on(self) -> bool | None:
        """Return the beeper state read from 0x26, or None before the first read."""
        state = self.coordinator.data
        return None if state is None else state.alarm_enabled

    async def async_turn_on(self, **kwargs: object) -> None:  # noqa: ARG002
        """Enable the hub buzzer."""
        await self.coordinator.async_set_beeper(enabled=True)

    async def async_turn_off(self, **kwargs: object) -> None:  # noqa: ARG002
        """Mute the hub buzzer without disabling the alarm flag."""
        await self.coordinator.async_set_beeper(enabled=False)


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
