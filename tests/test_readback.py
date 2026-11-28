"""Tests for profile read-back and reconnect reconciliation."""

from __future__ import annotations

from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import ProbeConfig, ProbeMode, TP25CommandError

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state


async def test_device_profiles_are_shown_when_ha_owns_nothing(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """With empty options the hub's stored profile drives entity state."""
    _entry, fake = setup
    fake.stored_configs[2] = ProbeConfig(mode=ProbeMode.AMBIENT, high=180.0, low=30.0)

    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(None, None, None, None))
    await hass.async_block_till_done()

    mode = entity_id_for(hass, f"{ADDRESS}_probe_2_mode", domain="select")
    high = entity_id_for(hass, f"{ADDRESS}_probe_2_high", domain="number")
    low = entity_id_for(hass, f"{ADDRESS}_probe_2_low", domain="number")
    assert hass.states.get(mode).state == "AMBIENT"
    assert hass.states.get(high).state == "180.0"
    assert hass.states.get(low).state == "30.0"
    assert fake.config_read_calls == [1, 2, 3, 4]
    assert fake.probe_config_calls == [], "a device-owned profile must not be rewritten"


async def test_saved_settings_overwrite_device_drift(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A reconnect re-reads drift, restores the desired profile and confirms it."""
    entry, fake = setup
    desired = ProbeConfig(mode=ProbeMode.MEAT, target=95.0)
    hass.config_entries.async_update_entry(
        entry,
        options={"unit": "CELSIUS", "probe_1_mode": "MEAT", "probe_1_target": 95.0},
    )
    await hass.async_block_till_done()
    fake.stored_configs[1] = ProbeConfig(mode=ProbeMode.AMBIENT, high=180.0, low=30.0)
    fake.probe_config_calls.clear()
    fake.config_read_calls.clear()

    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(None, None, None, None))
    await hass.async_block_till_done()

    assert (1, desired) in fake.probe_config_calls
    assert fake.stored_configs[1] == desired
    assert fake.config_read_calls.count(1) == 2
    mode = entity_id_for(hass, f"{ADDRESS}_probe_1_mode", domain="select")
    assert hass.states.get(mode).state == "MEAT"


async def test_failed_reads_leave_entities_unknown(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A dropped read reply is logged and does not fabricate a profile."""
    _entry, fake = setup
    fake.config_read_error = TP25CommandError("no reply for opcode 0x24")

    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(None, None, None, None))
    await hass.async_block_till_done()

    mode = entity_id_for(hass, f"{ADDRESS}_probe_1_mode", domain="select")
    connected = entity_id_for(hass, f"{ADDRESS}_connected", domain="binary_sensor")
    assert hass.states.get(mode).state == STATE_UNKNOWN
    assert hass.states.get(connected).state == "on"
