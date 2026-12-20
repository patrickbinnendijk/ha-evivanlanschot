"""Sensor platform for the Evi van Lanschot integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import CURRENCY_EURO
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import EviConfigEntry, EviCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EviConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the fund price sensor."""
    async_add_entities([EviFundPriceSensor(entry.runtime_data)])


class EviFundPriceSensor(CoordinatorEntity[EviCoordinator], SensorEntity):
    """Latest published price of a fund."""

    _attr_attribution = "Data provided by Evi van Lanschot"
    _attr_has_entity_name = True
    _attr_translation_key = "price"
    _attr_icon = "mdi:chart-line"
    _attr_native_unit_of_measurement = CURRENCY_EURO
    # No monetary device class: that does not allow the measurement state class.
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: EviCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.fund_id}_price"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.fund_id)},
            name=coordinator.config_entry.title,
            manufacturer="Evi van Lanschot",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> float:
        """Return the most recent price."""
        return self.coordinator.data[max(self.coordinator.data)]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the fund id and the date the price applies to."""
        return {
            "fund_id": self.coordinator.fund_id,
            "price_date": max(self.coordinator.data).isoformat(),
        }
