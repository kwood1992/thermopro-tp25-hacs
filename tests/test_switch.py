"""Tests for the TP25 hub buzzer switch."""

from __future__ import annotations

import pytest
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import TP25CommandError

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state


async def test_buzzer_switch_writes_and_confirms_by_read(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The switch writes 0x21 and shows the state from the following 0x26 read."""
    entry, fake = setup
    entity_id = entity_id_for(hass, f"{ADDRESS}_buzzer", domain="switch")
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(alarm_enabled=None))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "on"
    assert fake.status_calls == 1

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": entity_id}, blocking=True
    )
    await hass.async_block_till_done()

    assert fake.alarm_enabled_calls == [False]
    assert fake.status_calls == 2
    assert hass.states.get(entity_id).state == "off"
    assert entry.options["beeper_enabled"] is False


async def test_buzzer_mute_does_not_clear_the_alarm_flag(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A muted hub can still report a ringing alarm."""
    _entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    switch = entity_id_for(hass, f"{ADDRESS}_buzzer", domain="switch")
    alarm = entity_id_for(hass, f"{ADDRESS}_alarm_ringing", domain="binary_sensor")

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": switch}, blocking=True
    )
    await hass.async_block_till_done()
    fake.push(make_state(alarm_enabled=False, alarm_ringing=True))
    await hass.async_block_till_done()

    assert hass.states.get(switch).state == "off"
    assert hass.states.get(alarm).state == "on"


async def test_failed_buzzer_write_leaves_state_alone(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A dropped echo does not change the switch or the saved options."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(alarm_enabled=None))
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_buzzer", domain="switch")
    assert hass.states.get(entity_id).state == "on"
    fake.alarm_enabled_error = TP25CommandError("no echo for opcode 0x21")

    with pytest.raises(HomeAssistantError, match="buzzer"):
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": entity_id}, blocking=True
        )

    assert hass.states.get(entity_id).state == "on"
    assert entry.options == {}


async def test_failed_status_read_leaves_switch_unknown(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A failed status read is logged; connectivity still reports the live link."""
    _entry, fake = setup
    fake.status_error = TP25CommandError("no reply for opcode 0x26")
    entity_id = entity_id_for(hass, f"{ADDRESS}_buzzer", domain="switch")
    connected = entity_id_for(hass, f"{ADDRESS}_connected", domain="binary_sensor")

    fake.fire_connected()
    await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == STATE_UNKNOWN
    assert hass.states.get(connected).state == "on"
