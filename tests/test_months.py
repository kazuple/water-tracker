"""Tests for spreading Month totals over their days."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.water_tracker.months import Month, spread_hourly

LONDON = ZoneInfo("Europe/London")


def _sum_at(rows, moment):
    """Return the running sum at ``moment``, which must be on the hour."""
    return dict(rows)[moment - timedelta(hours=1)]


def test_month_spread_evenly_over_its_days() -> None:
    rows = spread_hourly({Month(2026, 11): 13550}, LONDON)

    assert len(rows) == 30 * 24
    assert rows[0][0] == datetime(2026, 11, 1, tzinfo=UTC)
    assert rows[23][1] == pytest.approx(13550 / 30)
    assert rows[-1][1] == 13550


def test_dst_day_gets_one_days_share() -> None:
    # Clocks go back on 25 October 2026, so that day is 25 hours long
    rows = spread_hourly({Month(2026, 10): 3100}, LONDON)

    assert len(rows) == 31 * 24 + 1
    # Local midnight after the 25th is back on GMT
    end_of_25th = datetime(2026, 10, 26, tzinfo=UTC)
    assert _sum_at(rows, end_of_25th) == pytest.approx(2500)
    assert rows[-1][1] == 3100


def test_missing_month_gets_no_rows() -> None:
    rows = spread_hourly({Month(2026, 8): 10566, Month(2026, 10): 14479}, LONDON)
    starts = [start for start, _ in rows]

    assert not [s for s in starts if s.astimezone(LONDON).month == 9]
    first_october = next(r for r in rows if r[0].astimezone(LONDON).month == 10)
    assert first_october[1] == pytest.approx(10566 + 14479 / 31 / 24)
    assert rows[-1][1] == pytest.approx(10566 + 14479)


def test_midnight_off_the_utc_hour() -> None:
    kolkata = ZoneInfo("Asia/Kolkata")  # UTC+05:30
    rows = spread_hourly({Month(2026, 10): 1000, Month(2026, 11): 2000}, kolkata)
    starts = [start for start, _ in rows]
    sums = [total for _, total in rows]

    assert all(start.minute == 0 for start in starts)
    assert len(starts) == len(set(starts))
    assert sums == sorted(sums)
    assert sums[-1] == pytest.approx(3000)


def test_month_parsing() -> None:
    assert Month.parse("2026-11") == Month(2026, 11)
    assert str(Month(2027, 1).previous()) == "2026-12"
    with pytest.raises(ValueError):
        Month.parse("2026-13")
