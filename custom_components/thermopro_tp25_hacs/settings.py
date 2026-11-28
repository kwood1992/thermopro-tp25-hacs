"""Persisted desired hub settings for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from thermopro_tp25_ble import ProbeConfig, ProbeMode, TemperatureUnit

if TYPE_CHECKING:
    from collections.abc import Mapping

PROBE_MODES = tuple(mode.name for mode in ProbeMode)
DISPLAY_UNITS = tuple(unit.name for unit in TemperatureUnit)


def _number(value: Any) -> float:
    """Validate a Celsius threshold."""
    return vol.All(vol.Coerce(float), vol.Range(min=-40.0, max=250.0))(value)


def _offset(value: Any) -> float:
    """Validate an HA-side early-warning offset."""
    return vol.All(vol.Coerce(float), vol.Range(min=0.0, max=100.0))(value)


def options_schema(options: Mapping[str, Any]) -> vol.Schema:
    """Build the options form, prefilled from the saved entry options."""
    values = {**_defaults(), **options}
    schema: dict[Any, Any] = {
        vol.Required("unit", default=values["unit"]): vol.In(DISPLAY_UNITS),
        vol.Required("beeper_enabled", default=values["beeper_enabled"]): vol.Coerce(
            bool
        ),
        vol.Optional("pre_alarm_offset", default=values["pre_alarm_offset"]): vol.Any(
            None, _offset
        ),
    }
    for index in range(1, 5):
        schema.update(
            {
                vol.Required(
                    f"probe_{index}_mode", default=values[f"probe_{index}_mode"]
                ): vol.In(PROBE_MODES),
                vol.Optional(
                    f"probe_{index}_target", default=values[f"probe_{index}_target"]
                ): vol.Any(None, _number),
                vol.Optional(
                    f"probe_{index}_high", default=values[f"probe_{index}_high"]
                ): vol.Any(None, _number),
                vol.Optional(
                    f"probe_{index}_low", default=values[f"probe_{index}_low"]
                ): vol.Any(None, _number),
            }
        )
    return vol.Schema(schema)


def _defaults() -> dict[str, Any]:
    """Return a complete, device-owned options set."""
    options: dict[str, Any] = {
        "unit": "CELSIUS",
        "beeper_enabled": True,
        "pre_alarm_offset": None,
    }
    for index in range(1, 5):
        options.update(
            {
                f"probe_{index}_mode": "NONE",
                f"probe_{index}_target": None,
                f"probe_{index}_high": None,
                f"probe_{index}_low": None,
            }
        )
    return options


def validate_options(user_input: Mapping[str, Any]) -> str | None:
    """Return the first incompatible probe setting, if any."""
    for index in range(1, 5):
        mode = user_input[f"probe_{index}_mode"]
        target = user_input.get(f"probe_{index}_target")
        high = user_input.get(f"probe_{index}_high")
        low = user_input.get(f"probe_{index}_low")
        if mode == "MEAT":
            # An unset target is allowed: the hub writes the unset sentinel and the
            # target number entity can fill it in without a second mode change.
            if high is not None or low is not None:
                return "meat_rejects_band"
        elif mode == "AMBIENT":
            if high is None or low is None:
                return "ambient_requires_band"
            if target is not None:
                return "ambient_rejects_target"
        elif target is not None or high is not None or low is not None:
            return "none_rejects_thresholds"
    return None


def merged_options(
    options: Mapping[str, Any], changes: Mapping[str, Any]
) -> dict[str, Any]:
    """Return a complete options set with ``changes`` applied."""
    return {**_defaults(), **options, **changes}


def desired_settings(
    options: Mapping[str, Any],
) -> tuple[TemperatureUnit, bool, dict[int, ProbeConfig]] | None:
    """Return HA's desired state, or None when options have never been saved."""
    if "unit" not in options:
        return None
    values = {**_defaults(), **options}
    configs: dict[int, ProbeConfig] = {}
    for index in range(1, 5):
        mode = ProbeMode[values[f"probe_{index}_mode"]]
        configs[index] = ProbeConfig(
            mode=mode,
            target=values[f"probe_{index}_target"],
            low=values[f"probe_{index}_low"],
            high=values[f"probe_{index}_high"],
        )
    return (
        TemperatureUnit[values["unit"]],
        bool(values["beeper_enabled"]),
        configs,
    )
