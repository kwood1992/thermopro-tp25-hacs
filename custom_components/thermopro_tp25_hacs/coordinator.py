"""Coordinator for ThermoPro TP25."""

from __future__ import annotations

import asyncio

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from thermopro_tp25_ble import ThermoProTP25, TP25State

from .commands import async_repush
from .const import _LOGGER
from .settings import desired_settings

type ThermoProConfigEntry = ConfigEntry[ThermoProUpdateCoordinator]


class ThermoProUpdateCoordinator(DataUpdateCoordinator[TP25State]):
    """Push-only coordinator: the hub streams state, so there is nothing to poll."""

    config_entry: ThermoProConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ThermoProConfigEntry,
        connection: ThermoProTP25,
    ) -> None:
        """Initialise the coordinator and subscribe to the hub."""
        self.connection = connection
        self._repush_lock = asyncio.Lock()
        # None means no connect event has arrived yet; False means the link dropped.
        self.connected: bool | None = None
        super().__init__(
            hass, _LOGGER, config_entry=config_entry, name=connection.address
        )

        self._unsub_data = connection.register_callback(self._handle_update)
        self._unsub_connected = connection.register_connected_callback(
            self._handle_connected
        )
        self._unsub_disconnected = connection.register_disconnected_callback(
            self._handle_disconnected
        )

    @callback
    def _handle_update(self, state: TP25State) -> None:
        """Push a fresh state through to listeners."""
        self.connected = True
        self.async_set_updated_data(state)

    @callback
    def _handle_connected(self) -> None:
        """Handle a successful connect and handshake."""
        self.connected = True
        self.async_update_listeners()
        self.hass.async_create_task(self.async_repush())

    async def async_repush(self) -> None:
        """Push HA's desired settings, if the user has saved any."""
        settings = desired_settings(self.config_entry.options)
        if settings is None:
            return
        unit, beeper_enabled, configs = settings
        async with self._repush_lock:
            await async_repush(self.connection.set_display_unit(unit), "display unit")
            await async_repush(
                self.connection.set_alarm_enabled(beeper_enabled), "buzzer"
            )
            for index, config in configs.items():
                await async_repush(
                    self.connection.set_probe_config(index, config),
                    f"probe {index} config",
                )

    @callback
    def _handle_disconnected(self) -> None:
        """Handle an unexpected drop of the link."""
        self.connected = False
        self.async_update_listeners()

    def unsub_all(self) -> None:
        """Detach from the hub. Called once, on unload."""
        self._unsub_data()
        self._unsub_connected()
        self._unsub_disconnected()
