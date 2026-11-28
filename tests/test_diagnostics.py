"""Tests for the TP25 diagnostics dump."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator
from thermopro_tp25_ble import ProbeConfig, ProbeMode, TP25CommandError

from .conftest import FakeTP25, make_state


async def test_diagnostics_reports_desired_and_read_back_state(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The payload shows both saved HA settings and the hub's stored profiles."""
    entry, fake = setup
    hass.config_entries.async_update_entry(
        entry,
        options={
            "unit": "CELSIUS",
            "beeper_enabled": True,
            "pre_alarm_offset": 5.0,
            "probe_1_mode": "MEAT",
            "probe_1_target": 95.0,
            "probe_2_mode": "AMBIENT",
            "probe_2_high": 180.0,
            "probe_2_low": 30.0,
        },
    )
    await hass.async_block_till_done()
    fake.stored_configs[1] = ProbeConfig(mode=ProbeMode.MEAT, target=95.0)
    fake.stored_configs[2] = ProbeConfig(mode=ProbeMode.AMBIENT, high=180.0, low=30.0)
    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(20.0, 21.5, None, None, battery=88, alarm_enabled=None))
    await hass.async_block_till_done()

    data = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert data["address"] == "**REDACTED**"
    assert data["connected"] is True
    assert data["battery"] == 88
    assert data["unit"] == "CELSIUS"
    assert data["alarm_enabled"] is True
    assert data["alarm_ringing"] is False
    assert data["probes"][0] == {
        "index": 1,
        "temperature": 20.0,
        "config": {"mode": "MEAT", "target": 95.0, "high": None, "low": None},
    }
    assert data["probes"][1]["config"] == {
        "mode": "AMBIENT",
        "target": None,
        "high": 180.0,
        "low": 30.0,
    }
    assert data["desired"] == {
        "unit": "CELSIUS",
        "beeper_enabled": True,
        "pre_alarm_offset": 5.0,
        "probes": {
            "1": {"mode": "MEAT", "target": 95.0, "high": None, "low": None},
            "2": {"mode": "AMBIENT", "target": None, "high": 180.0, "low": 30.0},
            "3": {"mode": "NONE", "target": None, "high": None, "low": None},
            "4": {"mode": "NONE", "target": None, "high": None, "low": None},
        },
    }


async def test_diagnostics_before_first_push(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """With no state or options yet the payload is empty but well-formed."""
    entry, _fake = setup

    data = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert data["address"] == "**REDACTED**"
    assert data["connected"] is None
    assert data["battery"] is None
    assert data["unit"] is None
    assert data["alarm_enabled"] is None
    assert data["alarm_ringing"] is None
    assert data["probes"] is None
    assert data["desired"] is None


async def test_diagnostics_marks_failed_profile_reads(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """A failed read is represented as a null config, not a stale guess."""
    entry, fake = setup
    fake.config_read_error = TP25CommandError("no reply for opcode 0x24")
    fake.fire_connected()
    await hass.async_block_till_done()
    fake.push(make_state(None, None, None, None))
    await hass.async_block_till_done()

    data = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert data["connected"] is True
    assert [probe["config"] for probe in data["probes"]] == [None, None, None, None]
    assert data["desired"] is None
