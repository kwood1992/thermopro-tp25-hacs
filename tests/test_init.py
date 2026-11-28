"""Tests for setting up and tearing down the TP25 integration."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

from bleak.exc import BleakError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.bluetooth import generate_ble_device
from thermopro_tp25_ble import NUM_PROBES

from .conftest import ADDRESS, REACHABILITY, FakeTP25, hub_patched


async def test_setup_initialises_hub_and_creates_entities(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A good setup initialises the hub and creates the sensor and alarm entities."""
    entry, fake = setup

    assert fake.initialised
    assert entry.state is ConfigEntryState.LOADED

    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == NUM_PROBES + 27
    assert {entity.unique_id for entity in entities} == {
        *(f"{ADDRESS}_probe_{index}" for index in range(1, NUM_PROBES + 1)),
        *(f"{ADDRESS}_probe_{index}_mode" for index in range(1, NUM_PROBES + 1)),
        *(
            f"{ADDRESS}_probe_{index}_{field}"
            for index in range(1, NUM_PROBES + 1)
            for field in ("target", "high", "low")
        ),
        *(f"{ADDRESS}_probe_{index}_pre_alarm" for index in range(1, NUM_PROBES + 1)),
        f"{ADDRESS}_battery",
        f"{ADDRESS}_alarm_ringing",
        f"{ADDRESS}_connected",
        f"{ADDRESS}_silence_alarm",
        f"{ADDRESS}_display_unit",
        f"{ADDRESS}_buzzer",
        f"{ADDRESS}_pre_alarm_offset",
    }


async def test_setup_retries_when_device_is_missing(
    hass: HomeAssistant, entry: MockConfigEntry, fake_tp25: FakeTP25
) -> None:
    """A missing device raises ConfigEntryNotReady and schedules a retry."""
    with hub_patched(fake_tp25, device_available=False):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not fake_tp25.initialised
    assert REACHABILITY in entry.reason


async def test_setup_retries_when_initialise_fails(
    hass: HomeAssistant, entry: MockConfigEntry, fake_tp25: FakeTP25
) -> None:
    """A failed handshake raises ConfigEntryNotReady and schedules a retry."""
    fake_tp25.initialise = AsyncMock(side_effect=BleakError("boom"))

    with hub_patched(fake_tp25):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload_stops_hub_and_detaches_callbacks(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Unloading stops the link and removes every library callback."""
    entry, fake = setup

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert fake.stopped
    assert not fake.data_callbacks
    assert not fake.connected_callbacks
    assert not fake.disconnected_callbacks
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_scanner_callback_hands_over_a_fresh_device(
    hass: HomeAssistant, entry: MockConfigEntry, fake_tp25: FakeTP25
) -> None:
    """The bluetooth callback forwards a newer BLEDevice to the hub."""
    registered: dict[str, object] = {}

    def _register(_hass, callback, _matcher, _mode):
        registered["callback"] = callback
        return lambda: None

    with hub_patched(fake_tp25, on_register_callback=_register):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    fresh = generate_ble_device(ADDRESS, "TP25 (fresh)")
    registered["callback"](SimpleNamespace(device=fresh), None)

    assert fake_tp25.ble_device is fresh
