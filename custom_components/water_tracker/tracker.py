"""Recorded Months for one water supply, and everything derived from them."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .const import (
    CONF_REMINDER_DAY,
    DEFAULT_REMINDER_DAY,
    DOMAIN,
    PANEL_URL_PATH,
    STORAGE_VERSION,
    cost_statistic_id,
    reminder_notification_id,
    usage_statistic_id,
)
from .months import Month, spread_hourly

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class MonthRecord:
    """The Monthly Usage, in litres, and optional Monthly Cost for one Month."""

    usage: int
    cost: float | None


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


def last_finished_month() -> Month:
    """Return the most recent Month that has ended, in HA's time zone."""
    return Month.containing(dt_util.now().date()).previous()


class WaterTracker:
    """The Months recorded for one water supply."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialise an empty tracker; call async_load before use."""
        self.hass = hass
        self.entry = entry
        self._store = _store(hass, entry.entry_id)
        self._months: dict[Month, MonthRecord] = {}
        self._listeners: list[CALLBACK_TYPE] = []

    @property
    def months(self) -> dict[Month, MonthRecord]:
        """Return the recorded Months."""
        return dict(self._months)

    @property
    def reminder_day(self) -> int:
        """Return the day of the month from which a reminder is shown."""
        return int(self.entry.options.get(CONF_REMINDER_DAY, DEFAULT_REMINDER_DAY))

    def latest(self) -> tuple[Month, MonthRecord] | None:
        """Return the most recent recorded Month, if any."""
        if not self._months:
            return None
        month = max(self._months)
        return month, self._months[month]

    def missing_months(self) -> list[Month]:
        """Return Missing Months from the earliest recorded Month to last Month."""
        last = last_finished_month()
        month = min(self._months, default=last)
        missing = []
        while month <= last:
            if month not in self._months:
                missing.append(month)
            month = month.next()
        return missing

    async def async_load(self) -> None:
        """Load recorded Months from storage."""
        data = await self._store.async_load() or {}
        self._months = {
            Month.parse(key): MonthRecord(usage=value["usage"], cost=value["cost"])
            for key, value in data.get("months", {}).items()
        }

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Publish statistics and reminders, and keep them current each day."""
        self._async_rebuild_statistics()
        self._async_update_reminder()
        return async_track_time_change(
            self.hass, self._async_new_day, hour=0, minute=0, second=1
        )

    async def async_set_month(
        self, month: Month, usage: int, cost: float | None
    ) -> None:
        """Record a Month, replacing anything already recorded for it."""
        if month > last_finished_month():
            raise ValueError(f"{month} has not finished yet")
        if usage < 0:
            raise ValueError("Monthly Usage cannot be negative")
        if cost is not None and cost < 0:
            raise ValueError("Monthly Cost cannot be negative")
        self._months[month] = MonthRecord(
            usage=int(usage), cost=None if cost is None else round(cost, 2)
        )
        await self._async_changed()

    async def async_delete_month(self, month: Month) -> None:
        """Forget a recorded Month."""
        if month not in self._months:
            raise ValueError(f"{month} is not recorded")
        del self._months[month]
        await self._async_changed()

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> Callable[[], None]:
        """Call a listener whenever the recorded Months or the date change."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def _async_changed(self) -> None:
        await self._store.async_save(
            {
                "months": {
                    str(month): {"usage": record.usage, "cost": record.cost}
                    for month, record in sorted(self._months.items())
                }
            }
        )
        self._async_rebuild_statistics()
        self._async_update_reminder()
        self._async_notify()

    @callback
    def _async_new_day(self, _now: datetime) -> None:
        self._async_update_reminder()
        self._async_notify()

    @callback
    def _async_notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    @callback
    def _async_rebuild_statistics(self) -> None:
        """Replace both external statistics with ones built from the Months.

        A clear followed by a full import keeps edits and deletions simple; the
        recorder runs both in order on its own queue.
        """
        entry_id = self.entry.entry_id
        usage_id = usage_statistic_id(entry_id)
        cost_id = cost_statistic_id(entry_id)
        get_instance(self.hass).async_clear_statistics([usage_id, cost_id])

        tz = dt_util.get_default_time_zone()
        series = (
            (
                StatisticMetaData(
                    mean_type=StatisticMeanType.NONE,
                    has_sum=True,
                    name=f"{self.entry.title} usage",
                    source=DOMAIN,
                    statistic_id=usage_id,
                    unit_class=VolumeConverter.UNIT_CLASS,
                    unit_of_measurement=UnitOfVolume.LITERS,
                ),
                {month: record.usage for month, record in self._months.items()},
            ),
            (
                # A cost statistic without a unit is read as HA's currency
                StatisticMetaData(
                    mean_type=StatisticMeanType.NONE,
                    has_sum=True,
                    name=f"{self.entry.title} cost",
                    source=DOMAIN,
                    statistic_id=cost_id,
                    unit_class=None,
                    unit_of_measurement=None,
                ),
                {
                    month: record.cost
                    for month, record in self._months.items()
                    if record.cost is not None
                },
            ),
        )
        for metadata, totals in series:
            if not totals:
                continue
            async_add_external_statistics(
                self.hass,
                metadata,
                [
                    StatisticData(start=start, sum=total)
                    for start, total in spread_hourly(totals, tz)
                ],
            )
        _LOGGER.debug("Rebuilt statistics for %s", self.entry.title)

    @callback
    def _async_update_reminder(self) -> None:
        notification_id = reminder_notification_id(self.entry.entry_id)
        last = last_finished_month()
        if dt_util.now().day >= self.reminder_day and last not in self._months:
            persistent_notification.async_create(
                self.hass,
                f"The Monthly Usage for {last.first_day:%B %Y} has not been "
                f"entered yet. Add it from your water provider's email in the "
                f"[Water Tracker](/{PANEL_URL_PATH}) panel.",
                title=f"{self.entry.title}: water usage missing",
                notification_id=notification_id,
            )
        else:
            persistent_notification.async_dismiss(self.hass, notification_id)


async def async_remove_tracker_data(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete everything a removed tracker left behind."""
    await _store(hass, entry.entry_id).async_remove()
    get_instance(hass).async_clear_statistics(
        [usage_statistic_id(entry.entry_id), cost_statistic_id(entry.entry_id)]
    )
    persistent_notification.async_dismiss(
        hass, reminder_notification_id(entry.entry_id)
    )
