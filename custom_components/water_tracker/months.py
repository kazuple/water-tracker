"""Calendar Months, and spreading Month totals evenly over their days."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo
import re

_MONTH_PATTERN = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_HOUR = timedelta(hours=1)


@dataclass(frozen=True, order=True)
class Month:
    """A calendar Month, e.g. November 2026."""

    year: int
    month: int

    @classmethod
    def parse(cls, value: str) -> Month:
        """Parse a Month written as YYYY-MM."""
        if not (match := _MONTH_PATTERN.match(value)):
            raise ValueError(f"Invalid month {value!r}, expected YYYY-MM")
        return cls(int(match[1]), int(match[2]))

    @classmethod
    def containing(cls, day: date) -> Month:
        """Return the Month that a day falls in."""
        return cls(day.year, day.month)

    def __str__(self) -> str:
        """Return the Month as YYYY-MM."""
        return f"{self.year:04d}-{self.month:02d}"

    @property
    def first_day(self) -> date:
        """Return the first day of the Month."""
        return date(self.year, self.month, 1)

    @property
    def days(self) -> int:
        """Return the number of days in the Month."""
        return (self.next().first_day - self.first_day).days

    def next(self) -> Month:
        """Return the following Month."""
        if self.month == 12:
            return Month(self.year + 1, 1)
        return Month(self.year, self.month + 1)

    def previous(self) -> Month:
        """Return the preceding Month."""
        if self.month == 1:
            return Month(self.year - 1, 12)
        return Month(self.year, self.month - 1)


def _midnight(day: date, tz: tzinfo) -> datetime:
    return datetime.combine(day, time(), tzinfo=tz).astimezone(UTC)


def _elapsed(month: Month, moment: datetime, tz: tzinfo) -> float:
    """Return the share of a Month that has passed at a moment.

    Every day of the Month gets an equal share, spread evenly over that day's
    actual length, so DST days still get exactly one day's share.
    """
    day = moment.astimezone(tz).date()
    if day < month.first_day:
        return 0.0
    if day >= month.next().first_day:
        return 1.0
    day_start = _midnight(day, tz)
    day_length = _midnight(day + timedelta(days=1), tz) - day_start
    within_day = (moment - day_start) / day_length
    return ((day - month.first_day).days + within_day) / month.days


def spread_hourly(
    totals: Mapping[Month, float], tz: tzinfo
) -> list[tuple[datetime, float]]:
    """Spread Month totals evenly over their days as a running hourly sum.

    Returns (hour start in UTC, running sum at the end of that hour) pairs.
    Months missing from ``totals`` get no rows, so the sum stays flat across them.
    """
    rows: dict[datetime, float] = {}
    base = 0.0
    for month in sorted(totals):
        total = totals[month]
        end = _midnight(month.next().first_day, tz)
        # Statistics are hourly in UTC, which a local midnight may not line up with
        hour = _midnight(month.first_day, tz).replace(minute=0, second=0, microsecond=0)
        while hour < end:
            rows[hour] = base + total * _elapsed(month, hour + _HOUR, tz)
            hour += _HOUR
        base += total
    return sorted(rows.items())
