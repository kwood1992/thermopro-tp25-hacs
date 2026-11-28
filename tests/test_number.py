"""Tests for TP25 ambient threshold number entities."""

from __future__ import annotations

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import ProbeConfig, ProbeMode, TP25CommandError

from .conftest import ADDRESS, FakeTP25, entity_id_for


@pytest.mark.parametrize("index", [1, 2, 3, 4])
@pytest.mark.parametrize(("field", "value"), [("high", 180.0), ("low", 30.0)])
async def test_every_bound_writes_a_whole_profile(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
    index: int,
    field: str,
    value: float,
) -> None:
    """Each of the eight Celsius bounds writes AMBIENT with both slots set."""
    _entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_probe_{index}_{field}", domain="number")
    assert hass.states.get(entity_id).state == STATE_UNKNOWN

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": entity_id, "value": value},
        blocking=True,
    )
    await hass.async_block_till_done()

    expected = ProbeConfig(
        mode=ProbeMode.AMBIENT,
        high=value if field == "high" else 0.0,
        low=value if field == "low" else 0.0,
    )
    assert (index, expected) in fake.probe_config_calls
    assert hass.states.get(entity_id).state == str(value)


async def test_ambient_bounds_preserve_the_other_slot(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Setting the second bound keeps the first one in the written profile."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    high = entity_id_for(hass, f"{ADDRESS}_probe_1_high", domain="number")
    low = entity_id_for(hass, f"{ADDRESS}_probe_1_low", domain="number")

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": high, "value": 180.0},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert (1, ProbeConfig(mode=ProbeMode.AMBIENT, high=180.0, low=0.0)) in (
        fake.probe_config_calls
    )
    assert hass.states.get(high).state == "180.0"
    assert hass.states.get(low).state == "0.0"

    fake.probe_config_calls.clear()
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": low, "value": 30.0},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake.probe_config_calls == [
        (1, ProbeConfig(mode=ProbeMode.AMBIENT, high=180.0, low=30.0))
    ]
    assert hass.states.get(low).state == "30.0"
    assert hass.states.get(high).state == "180.0"
    assert entry.options["probe_1_mode"] == "AMBIENT"


async def test_failed_bound_write_leaves_state_alone(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A dropped echo does not change the displayed bound or saved options."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_probe_1_high", domain="number")
    fake.probe_config_error = TP25CommandError("no echo for opcode 0x23")

    with pytest.raises(HomeAssistantError, match="probe 1 high"):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id, "value": 180.0},
            blocking=True,
        )

    assert hass.states.get(entity_id).state == STATE_UNKNOWN
    assert entry.options == {}
