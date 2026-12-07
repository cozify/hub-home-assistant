"""Valve platform for Cozify HUB (VALVE, STATE_VALVE)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.valve import ValveDeviceClass, ValveEntity, ValveEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import CozifyHubCoordinator
from .entity import CozifyHubEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    coordinator: CozifyHubCoordinator = entry.runtime_data
    async_add_entities(
        CozifyHubValve(coordinator, device_id)
        for device_id, device in coordinator.data["devices"].items()
        if device.get("state_type") == "STATE_VALVE"
    )


class CozifyHubValve(CozifyHubEntity, ValveEntity):
    """A valve. The hub's openPct is a fraction 0–1."""

    _attr_device_class = ValveDeviceClass.WATER
    _attr_reports_position = True
    _attr_supported_features = (
        ValveEntityFeature.OPEN | ValveEntityFeature.CLOSE | ValveEntityFeature.SET_POSITION
    )

    def __init__(self, coordinator: CozifyHubCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = device_id
        self._attr_name = None  # the device name

    @property
    def current_valve_position(self) -> int | None:
        fraction = self._device.get("open_fraction")
        return None if fraction is None else round(fraction * 100)

    async def async_open_valve(self, **kwargs: Any) -> None:
        await self.async_set_valve_position(100)

    async def async_close_valve(self, **kwargs: Any) -> None:
        await self.async_set_valve_position(0)

    async def async_set_valve_position(self, position: int) -> None:
        await self.coordinator.api.set_valve_position(self._device_id, position / 100)
        await self.coordinator.async_request_refresh()
