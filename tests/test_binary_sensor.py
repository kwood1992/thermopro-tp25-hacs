"""Tests for the TP25 alarm-ringing binary sensor."""

from __future__ import annotations

import pytest
from homeassistant.const import (
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import ProbeConfig, ProbeMode, TP25State

from .conftest import ADDRESS, FakeTP25, entity_id_for, make_state


@pytest.mark.parametrize("index", [1, 2, 3, 4])
async def test_pre_alarm_sensor_tracks_the_early_warning_window(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
    index: int,
) -> None:
    """HA turns on between target minus offset and the target itself."""
    _entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()

    def _reading(value: float) -> TP25State:
        return make_state(*(value if probe == index else 20.0 for probe in range(1, 5)))

    offset = entity_id_for(hass, f"{ADDRESS}_pre_alarm_offset", domain="number")
    target = entity_id_for(hass, f"{ADDRESS}_probe_{index}_target", domain="number")
    for entity_id, value in ((offset, 5.0), (target, 100.0)):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id, "value": value},
            blocking=True,
        )
    await hass.async_block_till_done()

    entity_id = entity_id_for(
        hass, f"{ADDRESS}_probe_{index}_pre_alarm", domain="binary_sensor"
    )
    assert hass.states.get(entity_id).state == STATE_UNKNOWN

    fake.push(_reading(90.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_OFF

    fake.push(_reading(95.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON

    fake.push(_reading(100.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_OFF

    fake.push(_reading(94.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_OFF

    fake.push(_reading(96.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON

    fake.fire_disconnected()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


async def test_pre_alarm_sensor_uses_the_hub_profile_with_empty_options(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """With no saved target, a read-back MEAT profile drives the warning."""
    _entry, fake = setup
    fake.push(make_state(80.0, 21.0, 22.0, 23.0))
    fake.stored_configs[1] = ProbeConfig(mode=ProbeMode.MEAT, target=88.0)
    fake.fire_connected()
    await hass.async_block_till_done()

    offset = entity_id_for(hass, f"{ADDRESS}_pre_alarm_offset", domain="number")
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": offset, "value": 5.0},
        blocking=True,
    )
    await hass.async_block_till_done()

    entity_id = entity_id_for(
        hass, f"{ADDRESS}_probe_1_pre_alarm", domain="binary_sensor"
    )
    fake.push(make_state(84.0, 21.0, 22.0, 23.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_ON


async def test_pre_alarm_sensor_is_unknown_without_offset_and_target(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The entity stays unknown until both an offset and a target are available."""
    _entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(
        hass, f"{ADDRESS}_probe_1_pre_alarm", domain="binary_sensor"
    )
    fake.push(make_state(90.0, 21.0, 22.0, 23.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNKNOWN

    offset = entity_id_for(hass, f"{ADDRESS}_pre_alarm_offset", domain="number")
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": offset, "value": 5.0},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNKNOWN


async def test_pre_alarm_sensor_is_unknown_without_a_temperature(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A configured warning cannot decide itself without a live probe reading."""
    _entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()

    for unique_suffix, value in (("pre_alarm_offset", 5.0), ("probe_1_target", 100.0)):
        entity_id = entity_id_for(hass, f"{ADDRESS}_{unique_suffix}", domain="number")
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id, "value": value},
            blocking=True,
        )
    await hass.async_block_till_done()

    entity_id = entity_id_for(
        hass, f"{ADDRESS}_probe_1_pre_alarm", domain="binary_sensor"
    )
    fake.push(make_state(None, 21.0, 22.0, 23.0))
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNKNOWN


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
