"""Diagnostics support for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics.util import async_redact_data

from .settings import desired_settings

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from thermopro_tp25_ble import ProbeConfig

    from .coordinator import ThermoProConfigEntry


def _config_payload(config: ProbeConfig | None) -> dict[str, Any] | None:
    """Return a JSON-safe probe profile, or None when it was never read."""
    if config is None:
        return None
    return {
        "mode": config.mode.name,
        "target": config.target,
        "high": config.high,
        "low": config.low,
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
) -> dict[str, object]:
    """Return HA's desired settings alongside the hub's last read-back state."""
    coordinator = entry.runtime_data
    state = coordinator.data
    settings = desired_settings(entry.options)
    desired = (
        None
        if settings is None
        else {
            "unit": settings[0].name,
            "beeper_enabled": settings[1],
            "pre_alarm_offset": entry.options.get("pre_alarm_offset"),
            "probes": {
                str(index): _config_payload(config)
                for index, config in settings[2].items()
            },
        }
    )

    data: dict[str, object] = {
        "address": coordinator.connection.address,
        "connected": coordinator.connected,
        "battery": state.battery if state else None,
        "unit": state.unit.name if state and state.unit else None,
        "alarm_enabled": state.alarm_enabled if state else None,
        "alarm_ringing": state.alarm_ringing if state else None,
        "probes": [
            {
                "index": probe.index,
                "temperature": probe.temperature,
                "config": _config_payload(probe.config),
            }
            for probe in state.probes
        ]
        if state
        else None,
        "desired": desired,
    }
    return async_redact_data(data, {"address"})
