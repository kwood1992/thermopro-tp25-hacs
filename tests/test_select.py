"""Tests for TP25 select entities."""

from __future__ import annotations

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import (
    ProbeConfig,
    ProbeMode,
    TemperatureUnit,
    TP25CommandError,
)

from .conftest import ADDRESS, FakeTP25, entity_id_for


@pytest.mark.parametrize("index", [1, 2, 3, 4])
async def test_probe_mode_select_writes_and_persists(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
    index: int,
) -> None:
    """Every probe select writes a whole profile and saves the desired mode."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_probe_{index}_mode", domain="select")
    assert hass.states.get(entity_id).state == STATE_UNKNOWN

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "MEAT"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert (index, ProbeConfig(mode=ProbeMode.MEAT)) in fake.probe_config_calls
    assert hass.states.get(entity_id).state == "MEAT"
    assert entry.options[f"probe_{index}_mode"] == "MEAT"
    assert fake.probe_config_calls == [(index, ProbeConfig(mode=ProbeMode.MEAT))], (
        "the options listener must not write the same profile twice"
    )


async def test_changing_mode_clears_incompatible_fields(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Switching a configured meat probe to NONE clears its target."""
    entry, fake = setup
    hass.config_entries.async_update_entry(
        entry,
        options={"unit": "CELSIUS", "probe_1_mode": "MEAT", "probe_1_target": 95.0},
    )
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_probe_1_mode", domain="select")
    assert hass.states.get(entity_id).state == "MEAT"

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "NONE"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert (1, ProbeConfig(mode=ProbeMode.NONE)) in fake.probe_config_calls
    assert hass.states.get(entity_id).state == "NONE"
    assert entry.options["probe_1_target"] is None


async def test_changing_mode_preserves_compatible_fields(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Selecting MEAT writes an existing target in the same whole-profile frame."""
    entry, fake = setup
    hass.config_entries.async_update_entry(
        entry,
        options={"unit": "CELSIUS", "probe_4_mode": "NONE", "probe_4_target": 95.0},
    )
    fake.fire_connected()
    await hass.async_block_till_done()
    fake.probe_config_calls.clear()
    entity_id = entity_id_for(hass, f"{ADDRESS}_probe_4_mode", domain="select")

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "MEAT"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert fake.probe_config_calls == [
        (4, ProbeConfig(mode=ProbeMode.MEAT, target=95.0))
    ]
    assert entry.options["probe_4_target"] == 95.0


async def test_display_unit_select_is_cosmetic(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """Selecting Fahrenheit writes the hub but never changes sensor units."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_display_unit", domain="select")
    probe = entity_id_for(hass, f"{ADDRESS}_probe_1")

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "FAHRENHEIT"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert fake.display_unit_calls == [TemperatureUnit.FAHRENHEIT]
    assert hass.states.get(entity_id).state == "FAHRENHEIT"
    assert entry.options["unit"] == "FAHRENHEIT"
    assert hass.states.get(probe).attributes["unit_of_measurement"] == "°C"


async def test_display_unit_is_repushed_after_reconnect(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A reconnect restores the unit chosen in the select entity."""
    _entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_display_unit", domain="select")

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "FAHRENHEIT"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake.display_unit_calls == [TemperatureUnit.FAHRENHEIT]

    fake.fire_disconnected()
    fake.fire_connected()
    await hass.async_block_till_done()

    assert fake.display_unit_calls == [
        TemperatureUnit.FAHRENHEIT,
        TemperatureUnit.FAHRENHEIT,
    ]


async def test_failed_mode_write_leaves_state_alone(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A dropped echo does not change the selected option or the saved options."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_probe_1_mode", domain="select")
    fake.probe_config_error = TP25CommandError("no echo for opcode 0x23")

    with pytest.raises(HomeAssistantError, match="probe 1 mode"):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": entity_id, "option": "MEAT"},
            blocking=True,
        )

    assert hass.states.get(entity_id).state == STATE_UNKNOWN
    assert entry.options == {}


async def test_failed_display_unit_write_leaves_state_alone(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A dropped echo does not change the displayed unit or the saved options."""
    entry, fake = setup
    fake.fire_connected()
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, f"{ADDRESS}_display_unit", domain="select")
    fake.display_unit_error = TP25CommandError("no echo for opcode 0x20")

    with pytest.raises(HomeAssistantError, match="display unit"):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": entity_id, "option": "FAHRENHEIT"},
            blocking=True,
        )

    assert hass.states.get(entity_id).state == STATE_UNKNOWN
    assert entry.options == {}
