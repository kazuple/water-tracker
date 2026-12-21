"""Constants for the Water Tracker integration."""

from typing import Final

DOMAIN: Final = "water_tracker"

CONF_REMINDER_DAY: Final = "reminder_day"
DEFAULT_REMINDER_DAY: Final = 10

STORAGE_VERSION: Final = 1

PANEL_URL_PATH: Final = "water-tracker"
PANEL_COMPONENT: Final = "water-tracker-panel"
PANEL_TITLE: Final = "Water Tracker"
PANEL_ICON: Final = "mdi:water"
STATIC_URL: Final = "/water_tracker_static"


def usage_statistic_id(entry_id: str) -> str:
    """Return the external statistic ID holding a tracker's Monthly Usage."""
    return f"{DOMAIN}:{entry_id.lower()}_water_usage"


def cost_statistic_id(entry_id: str) -> str:
    """Return the external statistic ID holding a tracker's Monthly Cost."""
    return f"{DOMAIN}:{entry_id.lower()}_water_cost"


def reminder_notification_id(entry_id: str) -> str:
    """Return the persistent notification ID for a tracker's reminder."""
    return f"{DOMAIN}_{entry_id}_reminder"
