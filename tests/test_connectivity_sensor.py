"""Tests for the TP25 connectivity binary sensor."""

from __future__ import annotations

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state


async def test_connectivity_sensor_tracks_the_link(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The entity is unknown before a connect, then on/off with the callbacks."""
    _entry, fake = setup
    entity_id = entity_id_for(hass, f"{ADDRESS}_connected", domain="binary_sensor")

    assert hass.states.get(entity_id).state == STATE_UNKNOWN

    fake.fire_connected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON

    fake.push(make_state(20.0, 21.5, 22.0, 23.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON

    fake.fire_disconnected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_OFF

    fake.fire_connected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON


async def test_reconnect_does_not_clear_probe_values(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The connectivity entity reports link state without resetting sensor values."""
    _entry, fake = setup
    connectivity = entity_id_for(hass, f"{ADDRESS}_connected", domain="binary_sensor")
    probe = entity_id_for(hass, f"{ADDRESS}_probe_1")

    fake.push(make_state(20.0, 21.5, 22.0, 23.0))
    fake.fire_connected()
    await hass.async_block_till_done()
    assert hass.states.get(connectivity).state == STATE_ON
    assert hass.states.get(probe).state == "20.0"

    fake.fire_disconnected()
    await hass.async_block_till_done()
    assert hass.states.get(connectivity).state == STATE_OFF
    assert hass.states.get(probe).state == STATE_UNAVAILABLE

    fake.fire_connected()
    await hass.async_block_till_done()
    assert hass.states.get(connectivity).state == STATE_ON
    assert hass.states.get(probe).state == "20.0"
