"""Command failure policy for TP25 writes."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError

if TYPE_CHECKING:
    from collections.abc import Awaitable
from thermopro_tp25_ble import TP25CommandError

from .const import _LOGGER


async def async_write(command: Awaitable[None], description: str) -> None:
    """Run a hub write and turn a dropped echo into a visible HA error.

    The library has already waited for the echo and timed out, so retrying here
    could duplicate a command that actually arrived. The caller reports the
    failure, leaves the last published state untouched, and lets the user retry.
    """
    try:
        await command
    except TP25CommandError as exc:
        _LOGGER.warning("%s failed: %s", description, exc)
        msg = f"{description} failed: {exc}"
        raise HomeAssistantError(msg) from exc


async def async_repush(command: Awaitable[None], description: str) -> None:
    """Run a background re-push, logging failure without disturbing the link."""
    try:
        await command
    except TP25CommandError as exc:
        _LOGGER.warning("Re-push of %s failed: %s", description, exc)
