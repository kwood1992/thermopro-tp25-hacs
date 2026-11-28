"""Diagnostics support for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .coordinator import ThermoProConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
) -> dict[str, object]:
    """Return diagnostics for a TP25 config entry."""
    coordinator = entry.runtime_data
    state = coordinator.data

    return {
        "address": coordinator.connection.address,
        "connected": coordinator.connected,
        "battery": state.battery if state else None,
        "unit": state.unit.name if state and state.unit else None,
        "probes": [
            {"index": probe.index, "temperature": probe.temperature}
            for probe in state.probes
        ]
        if state
        else None,
    }
