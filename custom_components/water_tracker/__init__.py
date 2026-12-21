"""Water Tracker: record monthly water usage from the provider's emails."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .panel import async_register_panel, async_unregister_panel
from .tracker import WaterTracker, async_remove_tracker_data
from .websocket import async_register_commands

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]

type WaterTrackerConfigEntry = ConfigEntry[WaterTracker]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the websocket commands the panel uses."""
    async_register_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WaterTrackerConfigEntry) -> bool:
    """Set up one water supply."""
    tracker = WaterTracker(hass, entry)
    await tracker.async_load()
    entry.runtime_data = tracker
    await async_register_panel(hass)
    entry.async_on_unload(tracker.async_start())
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: WaterTrackerConfigEntry
) -> bool:
    """Unload a water supply, and the panel once none are left."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded and not [
        other
        for other in hass.config_entries.async_loaded_entries(DOMAIN)
        if other.entry_id != entry.entry_id
    ]:
        async_unregister_panel(hass)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the recorded Months and statistics of a removed water supply."""
    await async_remove_tracker_data(hass, entry)
