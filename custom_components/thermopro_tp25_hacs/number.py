"""Number platform for TP25 targets and ambient thresholds."""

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
    """Set up TP25 target and threshold numbers."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(
                TP25ThresholdNumber(coordinator, index, field)
                for index in range(1, NUM_PROBES + 1)
                for field in ("target", "high", "low")
            ),
            TP25PreAlarmOffsetNumber(coordinator),
        ]
    )


class TP25ThresholdNumber(CoordinatorEntity[ThermoProUpdateCoordinator], NumberEntity):
    """One Celsius target or ambient bound for a probe."""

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
        """Initialize a 1-based probe's target or ambient bound."""
        super().__init__(coordinator)
        self._index = index
        self._field = field
        self._key = f"probe_{index}_{field}"
        self._attr_unique_id = f"{coordinator.connection.address}_{self._key}"
        self._attr_name = (
            f"Probe {index} target"
            if field == "target"
            else f"Probe {index} ambient {field}"
        )
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        """Unavailable unless the coordinator reports a live link."""
        return bool(self.coordinator.connected)

    @property
    def native_value(self) -> float | None:
        """Return the saved value, falling back to the hub's read-back profile."""
        options = self.coordinator.config_entry.options
        saved = options.get(self._key)
        if saved is not None:
            return saved
        state = self.coordinator.data
        if state is None or len(state.probes) < self._index:
            return None
        config = state.probes[self._index - 1].config
        if config is None:
            return None
        if self._field == "target":
            return config.target if config.mode is ProbeMode.MEAT else None
        if config.mode is not ProbeMode.AMBIENT:
            return None
        return config.high if self._field == "high" else config.low

    async def async_set_native_value(self, value: float) -> None:
        """Write a whole matching profile and save the new value."""
        await self.coordinator.async_set_probe_threshold(
            self._index, self._field, value
        )
        self.async_write_ha_state()


class TP25PreAlarmOffsetNumber(
    CoordinatorEntity[ThermoProUpdateCoordinator], NumberEntity
):
    """HA's hub-wide offset for the early-warning binary sensors."""

    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = 0.0
    _attr_native_max_value = 100.0
    _attr_native_step = 0.1

    def __init__(self, coordinator: ThermoProUpdateCoordinator) -> None:
        """Initialize the hub-wide pre-alarm offset."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.connection.address}_pre_alarm_offset"
        self._attr_name = "Pre-alarm offset"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self) -> float | None:
        """Return the saved offset, or None until the user sets one."""
        return self.coordinator.config_entry.options.get("pre_alarm_offset")

    async def async_set_native_value(self, value: float) -> None:
        """Persist the offset in HA; the hub has no such setting."""
        await self.coordinator.async_set_pre_alarm_offset(value)
        self.async_write_ha_state()


def _device_info(coordinator: ThermoProUpdateCoordinator) -> DeviceInfo:
    """Return the shared TP25 hub device info."""
    return DeviceInfo(
        name="ThermoPro TP25",
        manufacturer="ThermoPro",
        model="TP25",
        connections={(dr.CONNECTION_BLUETOOTH, coordinator.connection.address)},
    )
