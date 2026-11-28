"""Tests for the TP25 config flow."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.thermopro_tp25_hacs.const import DOMAIN

from .conftest import ADDRESS


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    """A manual address is normalised to upper case and stored."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"address": ADDRESS.lower()}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "ThermoPro TP25"
    assert result["data"] == {"address": ADDRESS}
    assert result["result"].unique_id == ADDRESS


async def test_user_flow_aborts_on_duplicate(hass: HomeAssistant) -> None:
    """A second entry for the same address is rejected."""
    MockConfigEntry(
        domain=DOMAIN, data={"address": ADDRESS}, unique_id=ADDRESS
    ).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"address": ADDRESS}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_bluetooth_flow_creates_entry(hass: HomeAssistant) -> None:
    """A discovered hub creates an entry keyed on its address."""
    discovery = SimpleNamespace(address=ADDRESS, name="TP25 1234")

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_BLUETOOTH},
        data=discovery,
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "TP25 1234"
    assert result["data"] == {"address": ADDRESS}
    assert result["result"].unique_id == ADDRESS


async def test_bluetooth_flow_falls_back_to_default_title(
    hass: HomeAssistant,
) -> None:
    """An unnamed advertisement still gets a usable title."""
    discovery = SimpleNamespace(address=ADDRESS, name=None)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_BLUETOOTH},
        data=discovery,
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "ThermoPro TP25"


async def test_bluetooth_flow_aborts_on_duplicate(hass: HomeAssistant) -> None:
    """A rediscovered hub does not create a second entry."""
    MockConfigEntry(
        domain=DOMAIN, data={"address": ADDRESS}, unique_id=ADDRESS
    ).add_to_hass(hass)
    discovery = SimpleNamespace(address=ADDRESS, name="TP25 1234")

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_BLUETOOTH},
        data=discovery,
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
