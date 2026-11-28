"""Shared fixtures and a fake hub for the ThermoPro TP25 tests."""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.bluetooth import generate_ble_device
from thermopro_tp25_ble import (
    NUM_PROBES,
    ProbeConfig,
    ProbeMode,
    ProbeState,
    TemperatureUnit,
    TP25State,
)

from custom_components.thermopro_tp25_hacs.const import DOMAIN

ADDRESS = "F5:CF:F9:DD:0D:C0"
REACHABILITY = "no scanner has seen this address"


def make_state(
    *temperatures: float | None,
    battery: int | None = 91,
    unit: TemperatureUnit | None = TemperatureUnit.CELSIUS,
    alarm_enabled: bool | None = False,
    alarm_ringing: bool | None = False,
) -> TP25State:
    """Build a ``TP25State`` the way the library hands one to a callback."""
    probes = tuple(
        ProbeState(index=index, temperature=value, config=None)
        for index, value in enumerate(temperatures, start=1)
    )
    return TP25State(
        probes=probes,
        battery=battery,
        unit=unit,
        alarm_enabled=alarm_enabled,
        alarm_ringing=alarm_ringing,
    )


class FakeTP25:
    """Stand-in for ``thermopro_tp25_ble.ThermoProTP25``.

    Records what the integration asks of it and lets a test drive the three
    callbacks the library exposes.
    """

    def __init__(self, ble_device: Any) -> None:
        """Capture the injected device and start with no subscribers."""
        self.ble_device = ble_device
        self.initialised = False
        self.stopped = False
        self.data_callbacks: set[Callable[[TP25State], None]] = set()
        self.connected_callbacks: set[Callable[[], None]] = set()
        self.disconnected_callbacks: set[Callable[[], None]] = set()
        self.silence_calls = 0
        self.silence_error: Exception | None = None
        self.display_unit_calls: list[TemperatureUnit] = []
        self.display_unit_error: Exception | None = None
        self.alarm_enabled_calls: list[bool] = []
        self.alarm_enabled_error: Exception | None = None
        self.beeper_enabled = True
        self.status_calls = 0
        self.status_error: Exception | None = None
        self.has_frame = False
        self.state = make_state(alarm_enabled=None)
        self.probe_config_calls: list[tuple[int, ProbeConfig]] = []
        self.probe_config_error: Exception | None = None
        self.stored_configs = {
            index: ProbeConfig(mode=ProbeMode.NONE)
            for index in range(1, NUM_PROBES + 1)
        }
        self.config_read_calls: list[int] = []
        self.config_read_error: Exception | None = None
        self.read_configs: set[int] = set()

    @property
    def address(self) -> str:
        """Return the hub's MAC address."""
        return self.ble_device.address

    async def initialise(self) -> None:
        """Pretend the connect-and-handshake succeeded."""
        self.initialised = True

    async def stop(self) -> None:
        """Pretend the link was closed."""
        self.stopped = True

    async def silence_alarm(self) -> None:
        """Pretend a 0x27 silence command was written to the hub."""
        if self.silence_error is not None:
            raise self.silence_error
        self.silence_calls += 1

    async def set_display_unit(self, unit: TemperatureUnit) -> None:
        """Pretend a 0x20 display-unit write."""
        if self.display_unit_error is not None:
            raise self.display_unit_error
        self.display_unit_calls.append(unit)

    async def set_alarm_enabled(self, enabled: bool) -> None:  # noqa: FBT001
        """Pretend a 0x21 buzzer write; publish state only on a later read."""
        if self.alarm_enabled_error is not None:
            raise self.alarm_enabled_error
        self.alarm_enabled_calls.append(enabled)
        self.beeper_enabled = enabled

    async def get_status(self) -> object:
        """Pretend a 0x26 read; the client only publishes after the first frame."""
        if self.status_error is not None:
            raise self.status_error
        self.status_calls += 1
        if self.has_frame:
            self.push(replace(self.state, alarm_enabled=self.beeper_enabled))
        return None

    async def set_probe_config(self, index: int, config: ProbeConfig) -> None:
        """Pretend a whole-profile 0x23 write, updating the stored profile."""
        if self.probe_config_error is not None:
            raise self.probe_config_error
        self.probe_config_calls.append((index, config))
        self.stored_configs[index] = config

    async def read_probe_config(self, index: int) -> ProbeConfig:
        """Pretend a 0x24 read; the client publishes it only after a frame."""
        if self.config_read_error is not None:
            raise self.config_read_error
        self.config_read_calls.append(index)
        self.read_configs.add(index)
        config = self.stored_configs[index]
        if self.has_frame:
            self.push(
                replace(
                    self.state,
                    probes=tuple(
                        replace(probe, config=config) if probe.index == index else probe
                        for probe in self.state.probes
                    ),
                )
            )
        return config

    def set_ble_device(self, ble_device: Any) -> None:
        """Accept a fresher device from the scanner."""
        self.ble_device = ble_device

    def register_callback(
        self, callback: Callable[[TP25State], None]
    ) -> Callable[[], None]:
        """Subscribe to state pushes."""
        self.data_callbacks.add(callback)
        return lambda: self.data_callbacks.discard(callback)

    def register_connected_callback(
        self, callback: Callable[[], None]
    ) -> Callable[[], None]:
        """Subscribe to connects."""
        self.connected_callbacks.add(callback)
        return lambda: self.connected_callbacks.discard(callback)

    def register_disconnected_callback(
        self, callback: Callable[[], None]
    ) -> Callable[[], None]:
        """Subscribe to drops."""
        self.disconnected_callbacks.add(callback)
        return lambda: self.disconnected_callbacks.discard(callback)

    def push(self, state: TP25State) -> None:
        """Deliver a state push to every subscriber."""
        self.has_frame = True
        if self.status_calls and state.alarm_enabled is None:
            state = replace(state, alarm_enabled=self.beeper_enabled)
        state = replace(
            state,
            probes=tuple(
                replace(probe, config=self.stored_configs[probe.index])
                if probe.config is None and probe.index in self.read_configs
                else probe
                for probe in state.probes
            ),
        )
        self.state = state
        for callback in list(self.data_callbacks):
            callback(state)

    def fire_connected(self) -> None:
        """Deliver a connect event."""
        for callback in list(self.connected_callbacks):
            callback()

    def fire_disconnected(self) -> None:
        """Deliver a disconnect event."""
        for callback in list(self.disconnected_callbacks):
            callback()


@contextmanager
def hub_patched(
    fake: FakeTP25,
    *,
    device_available: bool = True,
    on_register_callback: Callable[..., Callable[[], None]] | None = None,
) -> Generator[None]:
    """Patch everything the setup path touches outside the fake hub."""
    device = generate_ble_device(ADDRESS, "TP25") if device_available else None
    registrar = on_register_callback or (lambda *_args, **_kwargs: lambda: None)
    with (
        patch(
            "custom_components.thermopro_tp25_hacs.ThermoProTP25",
            return_value=fake,
        ),
        patch(
            "custom_components.thermopro_tp25_hacs.bluetooth.async_ble_device_from_address",
            return_value=device,
        ),
        patch(
            "custom_components.thermopro_tp25_hacs.get_device",
            new=AsyncMock(return_value=device),
        ),
        patch(
            "custom_components.thermopro_tp25_hacs.close_stale_connections_by_address",
            new=AsyncMock(),
        ),
        patch(
            "custom_components.thermopro_tp25_hacs.bluetooth.async_register_callback",
            side_effect=registrar,
        ),
        patch(
            "custom_components.thermopro_tp25_hacs.bluetooth.async_address_reachability_diagnostics",
            return_value=REACHABILITY,
        ),
    ):
        yield


@pytest.fixture
def fake_tp25() -> FakeTP25:
    """Return a fake hub bound to the test address."""
    return FakeTP25(generate_ble_device(ADDRESS, "TP25"))


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Add a config entry pointing at the fake hub."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={"address": ADDRESS},
        unique_id=ADDRESS,
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
async def setup(
    hass: HomeAssistant, entry: MockConfigEntry, fake_tp25: FakeTP25
) -> Any:
    """Set the integration up against the fake hub, yielding ``(entry, fake)``."""
    with hub_patched(fake_tp25):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry, fake_tp25


def entity_id_for(
    hass: HomeAssistant, unique_id: str, *, domain: str = "sensor"
) -> str:
    """Resolve an entity's ``entity_id`` from its unique id."""
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id)
    assert entity_id is not None
    return entity_id
