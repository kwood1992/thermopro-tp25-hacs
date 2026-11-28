"""Tests for the TP25 options flow and persisted desired settings."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry
from thermopro_tp25_ble import ProbeConfig, ProbeMode, TemperatureUnit

from .conftest import FakeTP25


def _empty_options() -> dict[str, object]:
    """Build a complete options form with every probe left device-owned."""
    options: dict[str, object] = {
        "unit": "CELSIUS",
        "beeper_enabled": True,
    }
    for index in range(1, 5):
        options[f"probe_{index}_mode"] = "NONE"
        options[f"probe_{index}_target"] = None
        options[f"probe_{index}_high"] = None
        options[f"probe_{index}_low"] = None
    return options


async def test_saved_options_are_pushed_on_connect_and_reconnect(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The options store drives every write after each connect."""
    entry, fake = setup
    options = _empty_options()
    options.update(unit="FAHRENHEIT", beeper_enabled=False, pre_alarm_offset=5.0)
    options.update(probe_1_mode="MEAT", probe_1_target=95.0)
    options.update(probe_2_mode="AMBIENT", probe_2_high=180.0, probe_2_low=30.0)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], options
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.options["unit"] == "FAHRENHEIT"
    assert entry.options["pre_alarm_offset"] == 5.0
    assert fake.display_unit_calls == [TemperatureUnit.FAHRENHEIT]
    assert fake.alarm_enabled_calls == [False]
    assert (1, ProbeConfig(mode=ProbeMode.MEAT, target=95.0)) in (
        fake.probe_config_calls
    )
    assert (2, ProbeConfig(mode=ProbeMode.AMBIENT, high=180.0, low=30.0)) in (
        fake.probe_config_calls
    )

    fake.display_unit_calls.clear()
    fake.alarm_enabled_calls.clear()
    fake.probe_config_calls.clear()
    fake.fire_connected()
    await hass.async_block_till_done()

    assert fake.display_unit_calls == [TemperatureUnit.FAHRENHEIT]
    assert fake.alarm_enabled_calls == [False]
    assert len(fake.probe_config_calls) == 4


async def test_empty_options_leave_the_hub_device_owned(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """No re-push happens until the user saves desired settings."""
    _entry, fake = setup

    fake.fire_connected()
    await hass.async_block_till_done()

    assert fake.display_unit_calls == []
    assert fake.alarm_enabled_calls == []
    assert fake.probe_config_calls == []


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        (
            {"probe_1_mode": "MEAT", "probe_1_target": 95.0, "probe_1_low": 30.0},
            "meat_rejects_band",
        ),
        ({"probe_1_mode": "AMBIENT"}, "ambient_requires_band"),
        (
            {
                "probe_1_mode": "AMBIENT",
                "probe_1_high": 180.0,
                "probe_1_low": 30.0,
                "probe_1_target": 95.0,
            },
            "ambient_rejects_target",
        ),
        ({"probe_1_high": 180.0}, "none_rejects_thresholds"),
    ],
)
async def test_incompatible_probe_settings_are_rejected(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
    changes: dict[str, object],
    error: str,
) -> None:
    """Invalid mode/threshold combinations cannot be saved."""
    entry, _fake = setup
    options = _empty_options()
    options.update(changes)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], options
    )

    assert result["type"] is FlowResultType.FORM
    assert error in result["errors"].values()
    assert entry.options == {}


async def test_saved_options_survive_a_reload(
    hass: HomeAssistant,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A restart re-pushes the persisted desired state."""
    entry, fake = setup
    options = _empty_options()
    options.update(unit="FAHRENHEIT", probe_1_mode="MEAT", probe_1_target=95.0)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], options
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    fake.display_unit_calls.clear()
    fake.probe_config_calls.clear()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    fake.fire_connected()
    await hass.async_block_till_done()

    assert fake.display_unit_calls == [TemperatureUnit.FAHRENHEIT]
    assert (1, ProbeConfig(mode=ProbeMode.MEAT, target=95.0)) in (
        fake.probe_config_calls
    )
