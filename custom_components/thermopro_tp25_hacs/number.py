"""Number platform for TP25 ambient thresholds."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.number import NumberDeviceClass, NumberEntity
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from thermopro_tp25_ble import NUM_PROBES, ProbeMode

from .coordinator import ThermoProConfigEntry, ThermoProUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ThermoProConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TP25 threshold numbers."""
    coordinator = entry.runtime_data
    async_add_entities(
        TP25AmbientThresholdNumber(coordinator, index, field)
        for index in range(1, NUM_PROBES + 1)
        for field in ("high", "low")
    )


class TP25AmbientThresholdNumber(
    CoordinatorEntity[ThermoProUpdateCoordinator], NumberEntity
):
    """One Celsius ambient bound for a probe."""

    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = -40.0
    _attr_native_max_value = 250.0
    _attr_native_step = 0.1

    def __init__(
        self,
        coordinator: ThermoProUpdateCoordinator,
        index: int,
        field: str,
    ) -> None:
        """Initialize a 1-based probe's high or low bound."""
        super().__init__(coordinator)
        self._index = index
        self._field = field
        self._key = f"probe_{index}_{field}"
        self._attr_unique_id = f"{coordinator.connection.address}_{self._key}"
        self._attr_name = f"Probe {index} ambient {field}"
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return bool(self.coordinator.connected)

    @property
    def native_value(self) -> float | None:
        """Return the saved bound, falling back to the hub's read-back profile."""
        options = self.coordinator.config_entry.options
        saved = options.get(self._key)
        if saved is not None:
            return saved
        state = self.coordinator.data
        if state is None or len(state.probes) < self._index:
            return None
        config = state.probes[self._index - 1].config
        if config is None or config.mode is not ProbeMode.AMBIENT:
            return None
        return config.high if self._field == "high" else config.low

    async def async_set_native_value(self, value: float) -> None:
        """Write a whole AMBIENT profile and save the new bound."""
        await self.coordinator.async_set_probe_threshold(
            self._index, self._field, value
        )
        self.async_write_ha_state()


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
