"""Tests for the TP25 silence-alarm button and command failure policy."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import TP25CommandError

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state

SILENCE_ENTITY = f"{ADDRESS}_silence_alarm"
ALARM_ENTITY = f"{ADDRESS}_alarm_ringing"
CONNECTIVITY_ENTITY = f"{ADDRESS}_connected"


async def test_press_writes_silence_and_state_clears_on_next_frame(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Pressing the button writes 0x27; the stream confirms the cleared flag."""
    _entry, fake = setup
    fake.fire_connected()
    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=True))
    await hass.async_block_till_done()

    alarm = entity_id_for(hass, ALARM_ENTITY, domain="binary_sensor")
    assert hass.states.get(alarm).state == "on"

    button_entity = entity_id_for(hass, SILENCE_ENTITY, domain="button")
    await hass.services.async_call(
        "button", "press", {"entity_id": button_entity}, blocking=True
    )
    assert fake.silence_calls == 1

    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=False))
    await hass.async_block_till_done()
    assert hass.states.get(alarm).state == "off"


async def test_dropped_echo_surfaces_an_error_without_changing_state(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A failed command is reported to the caller and leaves the link alone."""
    _entry, fake = setup
    fake.fire_connected()
    fake.push(make_state(20.0, 21.5, 22.0, 23.0, alarm_ringing=True))
    fake.silence_error = TP25CommandError("no echo for opcode 0x27")
    await hass.async_block_till_done()

    alarm = entity_id_for(hass, ALARM_ENTITY, domain="binary_sensor")
    connectivity = entity_id_for(hass, CONNECTIVITY_ENTITY, domain="binary_sensor")
    button_entity = entity_id_for(hass, SILENCE_ENTITY, domain="button")

    with pytest.raises(HomeAssistantError, match="Silencing"):
        await hass.services.async_call(
            "button", "press", {"entity_id": button_entity}, blocking=True
        )

    assert fake.silence_calls == 0
    assert hass.states.get(alarm).state == "on"
    assert hass.states.get(connectivity).state == "on"
