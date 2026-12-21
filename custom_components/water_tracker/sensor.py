"""Display sensors for a water supply.

These are for dashboards and automations only; the Energy dashboard reads the
external statistics instead (see docs/adr/0001).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WaterTrackerConfigEntry
from .const import DOMAIN
from .tracker import WaterTracker


@dataclass(frozen=True, kw_only=True)
class WaterTrackerSensorDescription(SensorEntityDescription):
    """Describes a Water Tracker sensor."""

    value_fn: Callable[[WaterTracker], Any]
    attributes_fn: Callable[[WaterTracker], dict[str, Any]]


def _latest_month(tracker: WaterTracker) -> dict[str, Any]:
    latest = tracker.latest()
    return {"month": str(latest[0]) if latest else None}


SENSORS = (
    WaterTrackerSensorDescription(
        key="latest_monthly_usage",
        translation_key="latest_monthly_usage",
        device_class=SensorDeviceClass.WATER,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        suggested_display_precision=0,
        value_fn=lambda tracker: (latest := tracker.latest()) and latest[1].usage,
        attributes_fn=_latest_month,
    ),
    WaterTrackerSensorDescription(
        key="latest_monthly_cost",
        translation_key="latest_monthly_cost",
        device_class=SensorDeviceClass.MONETARY,
        suggested_display_precision=2,
        value_fn=lambda tracker: (latest := tracker.latest()) and latest[1].cost,
        attributes_fn=_latest_month,
    ),
    WaterTrackerSensorDescription(
        key="missing_months",
        translation_key="missing_months",
        value_fn=lambda tracker: len(tracker.missing_months()),
        attributes_fn=lambda tracker: {
            "months": [str(month) for month in tracker.missing_months()]
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WaterTrackerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors for a water supply."""
    async_add_entities(
        WaterTrackerSensor(entry.runtime_data, description) for description in SENSORS
    )


class WaterTrackerSensor(SensorEntity):
    """A sensor derived from a water supply's recorded Months."""

    entity_description: WaterTrackerSensorDescription
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, tracker: WaterTracker, description: WaterTrackerSensorDescription
    ) -> None:
        """Initialise the sensor."""
        self.entity_description = description
        self._tracker = tracker
        entry = tracker.entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )
        if description.device_class is SensorDeviceClass.MONETARY:
            self._attr_native_unit_of_measurement = tracker.hass.config.currency

    async def async_added_to_hass(self) -> None:
        """Update whenever the recorded Months or the date change."""
        self.async_on_remove(self._tracker.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> Any:
        """Return the sensor's value."""
        return self.entity_description.value_fn(self._tracker)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the Month(s) the value refers to."""
        return self.entity_description.attributes_fn(self._tracker)
