"""Tests for the TP25 alarm-ringing binary sensor."""

from __future__ import annotations

from homeassistant.const import (
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state


async def test_alarm_sensor_follows_the_stream_flag(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The entity is unknown before the first frame, then on/off with the bit."""
    _entry, fake = setup
    entity_id = entity_id_for(hass, f"{ADDRESS}_alarm_ringing", domain="binary_sensor")

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    fake.fire_connected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNKNOWN

    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=True))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON

    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=False))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_OFF


async def test_alarm_sensor_keeps_last_value_across_reconnect(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A reconnect restores the last stream flag without resetting it."""
    _entry, fake = setup
    entity_id = entity_id_for(hass, f"{ADDRESS}_alarm_ringing", domain="binary_sensor")
    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=True))
    await hass.async_block_till_done()

    fake.fire_disconnected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    fake.fire_connected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON

    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=False))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_OFF
