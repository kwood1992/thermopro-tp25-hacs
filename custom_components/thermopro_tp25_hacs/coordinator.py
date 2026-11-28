"""Coordinator for ThermoPro TP25."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from thermopro_tp25_ble import (
    NUM_PROBES,
    ProbeMode,
    TemperatureUnit,
    ThermoProTP25,
    TP25CommandError,
    TP25State,
)

from .commands import async_repush, async_write
from .const import _LOGGER
from .settings import desired_settings, merged_options

if TYPE_CHECKING:
    from collections.abc import Awaitable

type ThermoProConfigEntry = ConfigEntry[ThermoProUpdateCoordinator]


class ThermoProUpdateCoordinator(DataUpdateCoordinator[TP25State]):
    """Stream-driven coordinator that reconciles saved settings on connect."""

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
        self._last_pushed_options: dict[str, object] | None = None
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
        self.hass.async_create_task(self.async_reconcile())

    async def async_reconcile(self) -> None:
        """Read the hub, then make saved desired settings win over drift."""
        await self.async_read_configs()
        await self.async_repush(force=True)
        if desired_settings(self.config_entry.options) is not None:
            # Re-read after overwriting drift so entities show what the hub stores.
            await self.async_read_configs()
        await self.async_read_status()

    async def async_read_configs(self) -> None:
        """Read all four stored profiles; log and skip any that fail."""
        for index in range(1, NUM_PROBES + 1):
            try:
                await self.connection.read_probe_config(index)
            except TP25CommandError as exc:
                _LOGGER.warning("Reading probe %s config failed: %s", index, exc)

    async def async_read_status(self) -> None:
        """Refresh the cached hub status, including the beeper byte from 0x26."""
        try:
            await self.connection.get_status()
        except TP25CommandError as exc:
            _LOGGER.warning("Reading TP25 status failed: %s", exc)

    async def async_repush(self, *, force: bool = False) -> None:
        """Push HA's desired settings, if the user has saved any."""
        options = dict(self.config_entry.options)
        settings = desired_settings(options)
        if settings is None:
            self._last_pushed_options = options
            return
        if not force and options == self._last_pushed_options:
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
            self._last_pushed_options = options

    async def _async_apply_options(
        self,
        changes: dict[str, object],
        command: Awaitable[None],
        description: str,
    ) -> None:
        """Write first, then persist, so a failed command leaves state unchanged."""
        options = merged_options(self.config_entry.options, changes)
        await async_write(command, description)
        self._last_pushed_options = options
        self.hass.config_entries.async_update_entry(self.config_entry, options=options)
        self.async_update_listeners()

    async def async_set_probe_mode(self, index: int, mode: ProbeMode) -> None:
        """Set one probe's mode, clearing fields the new mode cannot use."""
        changes: dict[str, object] = {f"probe_{index}_mode": mode.name}
        if mode is ProbeMode.NONE:
            changes.update(
                {
                    f"probe_{index}_target": None,
                    f"probe_{index}_high": None,
                    f"probe_{index}_low": None,
                }
            )
        elif mode is ProbeMode.MEAT:
            changes.update({f"probe_{index}_high": None, f"probe_{index}_low": None})
        else:
            options = merged_options(self.config_entry.options, changes)
            changes.update(
                {
                    f"probe_{index}_target": None,
                    f"probe_{index}_high": options[f"probe_{index}_high"] or 0.0,
                    f"probe_{index}_low": options[f"probe_{index}_low"] or 0.0,
                }
            )
        config = desired_settings(merged_options(self.config_entry.options, changes))[
            2
        ][index]
        await self._async_apply_options(
            changes,
            self.connection.set_probe_config(index, config),
            f"Setting probe {index} mode",
        )

    async def async_set_probe_threshold(
        self, index: int, field: str, value: float
    ) -> None:
        """Set a Celsius target or ambient bound and select its matching mode."""
        changes: dict[str, object] = {f"probe_{index}_{field}": value}
        if field == "target":
            changes.update(
                {
                    f"probe_{index}_mode": ProbeMode.MEAT.name,
                    f"probe_{index}_high": None,
                    f"probe_{index}_low": None,
                }
            )
        else:
            options = merged_options(self.config_entry.options, changes)
            changes.update(
                {
                    f"probe_{index}_mode": ProbeMode.AMBIENT.name,
                    f"probe_{index}_target": None,
                    f"probe_{index}_high": options[f"probe_{index}_high"] or 0.0,
                    f"probe_{index}_low": options[f"probe_{index}_low"] or 0.0,
                }
            )
        config = desired_settings(merged_options(self.config_entry.options, changes))[
            2
        ][index]
        await self._async_apply_options(
            changes,
            self.connection.set_probe_config(index, config),
            f"Setting probe {index} {field}",
        )

    async def async_set_display_unit(self, unit: TemperatureUnit) -> None:
        """Set the cosmetic hub display unit."""
        await self._async_apply_options(
            {"unit": unit.name},
            self.connection.set_display_unit(unit),
            "Setting the hub display unit",
        )

    async def async_set_beeper(self, *, enabled: bool) -> None:
        """Set the hub buzzer state, then confirm it with a status read."""
        await self._async_apply_options(
            {"beeper_enabled": enabled},
            self.connection.set_alarm_enabled(enabled),
            "Setting the hub buzzer",
        )
        await self.async_read_status()

    async def async_set_pre_alarm_offset(self, value: float) -> None:
        """Persist HA's early-warning offset without touching the hub."""
        options = {**self.config_entry.options, "pre_alarm_offset": value}
        self.hass.config_entries.async_update_entry(self.config_entry, options=options)
        self._last_pushed_options = options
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
