"""Tests for the TP25 sensor entities."""

from __future__ import annotations

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state


async def test_probe_and_battery_values(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A state push lands in the matching sensors."""
    _entry, fake = setup

    fake.push(make_state(20.0, 21.5, None, None, battery=91))
    await hass.async_block_till_done()

    probe_1 = hass.states.get(entity_id_for(hass, f"{ADDRESS}_probe_1"))
    probe_2 = hass.states.get(entity_id_for(hass, f"{ADDRESS}_probe_2"))
    probe_3 = hass.states.get(entity_id_for(hass, f"{ADDRESS}_probe_3"))
    battery = hass.states.get(entity_id_for(hass, f"{ADDRESS}_battery"))

    assert probe_1 is not None
    assert probe_2 is not None
    assert probe_3 is not None
    assert battery is not None

    assert probe_1.state == "20.0"
    assert probe_2.state == "21.5"
    assert probe_3.state == STATE_UNKNOWN
    assert battery.state == "91"

    assert probe_1.attributes["unit_of_measurement"] == "°C"
    assert probe_1.attributes["device_class"] == "temperature"
    assert battery.attributes["device_class"] == "battery"
    assert battery.attributes["unit_of_measurement"] == "%"


async def test_entities_unavailable_until_first_push(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Sensors are unavailable until the coordinator reports a live link."""
    _entry, fake = setup
    probe_1 = entity_id_for(hass, f"{ADDRESS}_probe_1")

    assert hass.states.get(probe_1).state == STATE_UNAVAILABLE

    fake.fire_connected()
    await hass.async_block_till_done()

    assert hass.states.get(probe_1).state == STATE_UNKNOWN


async def test_entities_go_unavailable_on_disconnect(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A dropped link marks every sensor unavailable without clearing the value."""
    _entry, fake = setup
    fake.push(make_state(20.0, 21.5, 22.0, 23.0))
    await hass.async_block_till_done()

    probe_1 = entity_id_for(hass, f"{ADDRESS}_probe_1")
    assert hass.states.get(probe_1).state == "20.0"

    fake.fire_disconnected()
    await hass.async_block_till_done()

    assert hass.states.get(probe_1).state == STATE_UNAVAILABLE


async def test_battery_updates_on_each_push(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The battery sensor tracks successive pushes."""
    _entry, fake = setup
    battery = entity_id_for(hass, f"{ADDRESS}_battery")

    fake.push(make_state(20.0, 21.5, None, None, battery=91))
    await hass.async_block_till_done()
    assert hass.states.get(battery).state == "91"

    fake.push(make_state(20.0, 21.5, None, None, battery=88))
    await hass.async_block_till_done()
    assert hass.states.get(battery).state == "88"
