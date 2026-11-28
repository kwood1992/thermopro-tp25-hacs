"""TP25 Home Assistant integration."""

from __future__ import annotations

from bleak_retry_connector import (
    BleakError,
    close_stale_connections_by_address,
    get_device,
)
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth.match import ADDRESS, BluetoothCallbackMatcher
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from thermopro_tp25_ble import ThermoProTP25

from .const import PLATFORMS
from .coordinator import ThermoProConfigEntry, ThermoProUpdateCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ThermoProConfigEntry) -> bool:
    """Set up ThermoPro TP25 from a config entry."""
    address: str = entry.data["address"]

    # Clear a leftover connection from a previous run -- a plausible cause of the
    # duplicate-connection symptom.
    await close_stale_connections_by_address(address)

    ble_device = bluetooth.async_ble_device_from_address(
        hass, address.upper(), connectable=True
    ) or await get_device(address)
    if not ble_device:
        diagnostics = bluetooth.async_address_reachability_diagnostics(
            hass, address, bluetooth.BluetoothReachabilityIntent.CONNECTION
        )
        msg = f"Could not find TP25 with address {address}: {diagnostics}"
        raise ConfigEntryNotReady(msg)

    connection = ThermoProTP25(ble_device)
    coordinator = ThermoProUpdateCoordinator(hass, entry, connection)

    try:
        await connection.initialise()
    except (BleakError, TimeoutError) as exc:
        msg = f"Could not initialise TP25 with address {address}"
        raise ConfigEntryNotReady(msg) from exc

    @callback
    def _async_update_ble_device(
        service_info: bluetooth.BluetoothServiceInfoBleak,
        _change: bluetooth.BluetoothChange,
    ) -> None:
        """Hand the hub a fresher BLEDevice from the scanner."""
        connection.set_ble_device(service_info.device)

    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            _async_update_ble_device,
            BluetoothCallbackMatcher({ADDRESS: address}),
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
    )

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _async_stop(_event: Event) -> None:
        """Close the connection on Home Assistant shutdown."""
        await connection.stop()

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _async_stop)
    )

    return True


async def _async_options_updated(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
) -> None:
    """Re-push settings immediately when the options flow saves new values."""
    coordinator = entry.runtime_data
    if coordinator is not None:
        await coordinator.async_repush()


async def async_unload_entry(hass: HomeAssistant, entry: ThermoProConfigEntry) -> bool:
    """Unload a config entry."""
    coordinator = entry.runtime_data
    if coordinator is not None:
        coordinator.unsub_all()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if coordinator is not None:
        await coordinator.connection.stop()

    return unload_ok
