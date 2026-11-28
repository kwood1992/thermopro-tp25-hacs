"""Coordinator for ThermoPro TP25."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from thermopro_tp25_ble import ThermoProTP25, TP25State

from .const import _LOGGER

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
