"""Tests for the TP25 diagnostics dump."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from .conftest import ADDRESS, FakeTP25, make_state


async def test_diagnostics_reports_live_state(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """The diagnostics payload mirrors the coordinator's latest state."""
    entry, fake = setup
    fake.push(make_state(20.0, 21.5, None, None, battery=88))
    await hass.async_block_till_done()

    data = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert data["address"] == ADDRESS
    assert data["connected"] is True
    assert data["battery"] == 88
    assert data["unit"] == "CELSIUS"
    assert data["probes"] == [
        {"index": 1, "temperature": 20.0},
        {"index": 2, "temperature": 21.5},
        {"index": 3, "temperature": None},
        {"index": 4, "temperature": None},
    ]


async def test_diagnostics_before_first_push(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup: tuple[MockConfigEntry, FakeTP25],
) -> None:
    """With no state yet the payload is empty but well-formed."""
    entry, _fake = setup

    data = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert data["address"] == ADDRESS
    assert data["connected"] is False
    assert data["battery"] is None
    assert data["unit"] is None
    assert data["probes"] is None
