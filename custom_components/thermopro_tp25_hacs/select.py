"""Select platform for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from homeassistant.components.select import SelectEntity
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from thermopro_tp25_ble import NUM_PROBES, ProbeMode, TemperatureUnit

from .coordinator import ThermoProConfigEntry, ThermoProUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TP25 selects."""
    coordinator = entry.runtime_data
    async_add_entities(
        [TP25ProbeModeSelect(coordinator, index) for index in range(1, NUM_PROBES + 1)]
        + [TP25DisplayUnitSelect(coordinator)]
    )


class _TP25BaseSelect(CoordinatorEntity[ThermoProUpdateCoordinator], SelectEntity):
    """Common base for the TP25 selects."""

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return bool(self.coordinator.connected)


class TP25ProbeModeSelect(_TP25BaseSelect):
    """Choose how one probe's two threshold slots are interpreted."""

    _attr_options: ClassVar[tuple[str, ...]] = tuple(mode.name for mode in ProbeMode)

    def __init__(self, coordinator: ThermoProUpdateCoordinator, index: int) -> None:
        """Initialize a 1-based probe mode select."""
        super().__init__(coordinator)
        self._index = index
        self._attr_unique_id = f"{coordinator.connection.address}_probe_{index}_mode"
        self._attr_name = f"Probe {index} mode"

    @property
    def current_option(self) -> str | None:
        """Return the saved mode, falling back to the hub's read-back profile."""
        key = f"probe_{self._index}_mode"
        options = self.coordinator.config_entry.options
        if key in options:
            return options[key]
        state = self.coordinator.data
        if state is None or len(state.probes) < self._index:
            return None
        config = state.probes[self._index - 1].config
        return None if config is None else config.mode.name

    async def async_select_option(self, option: str) -> None:
        """Write the whole profile for the chosen mode, then save it."""
        await self.coordinator.async_set_probe_mode(self._index, ProbeMode[option])
        self.async_write_ha_state()


class TP25DisplayUnitSelect(_TP25BaseSelect):
    """Choose what the hub's screen displays; readings stay in Celsius."""

    _attr_options: ClassVar[tuple[str, ...]] = ("CELSIUS", "FAHRENHEIT")

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        """Initialize the display unit select."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.connection.address}_display_unit"
        self._attr_name = "Display unit"

    @property
    def current_option(self) -> str | None:
        """Return the saved unit, falling back to the hub's reported unit."""
        options = self.coordinator.config_entry.options
        if "unit" in options:
            return options["unit"]
        state = self.coordinator.data
        return None if state is None or state.unit is None else state.unit.name

    async def async_select_option(self, option: str) -> None:
        """Write the display unit and save it."""
        await self.coordinator.async_set_display_unit(TemperatureUnit[option])
        self.async_write_ha_state()


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
