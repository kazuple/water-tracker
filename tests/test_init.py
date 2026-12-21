"""Tests for the Water Tracker integration running in Home Assistant."""

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from homeassistant.components import persistent_notification
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import get_last_statistics
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.water_tracker.const import (
    PANEL_URL_PATH,
    cost_statistic_id,
    reminder_notification_id,
    usage_statistic_id,
)


async def _last_sum(hass: HomeAssistant, statistic_id: str) -> float | None:
    await async_wait_recording_done(hass)
    stats = await get_instance(hass).async_add_executor_job(
        get_last_statistics, hass, 1, statistic_id, True, {"sum"}
    )
    return stats[statistic_id][0]["sum"] if stats else None


def _reminder_shown(hass: HomeAssistant, entry: MockConfigEntry) -> bool:
    notifications = persistent_notification._async_get_or_create_notifications(hass)
    return reminder_notification_id(entry.entry_id) in notifications


@pytest.fixture
async def ws(hass, hass_ws_client):
    """Return a function sending one panel command and returning its response."""
    client = await hass_ws_client(hass)

    async def send(type_: str, **data):
        await client.send_json_auto_id({"type": f"water_tracker/{type_}", **data})
        return await client.receive_json()

    return send


async def test_months_feed_energy_statistics(
    hass: HomeAssistant, entry: MockConfigEntry, ws
) -> None:
    response = await ws(
        "set_month", entry_id=entry.entry_id, month="2026-11", usage=13550, cost=42.1
    )
    assert response["success"]
    await ws("set_month", entry_id=entry.entry_id, month="2026-10", usage=14479)

    assert await _last_sum(hass, usage_statistic_id(entry.entry_id)) == pytest.approx(
        14479 + 13550
    )
    assert await _last_sum(hass, cost_statistic_id(entry.entry_id)) == pytest.approx(
        42.1
    )


async def test_reentering_a_month_replaces_it(
    hass: HomeAssistant, entry: MockConfigEntry, ws
) -> None:
    await ws("set_month", entry_id=entry.entry_id, month="2026-10", usage=14479)
    response = await ws(
        "set_month", entry_id=entry.entry_id, month="2026-10", usage=14600, cost=None
    )

    assert response["result"]["months"] == [
        {"month": "2026-10", "usage": 14600, "cost": None}
    ]
    assert await _last_sum(hass, usage_statistic_id(entry.entry_id)) == pytest.approx(
        14600
    )


async def test_deleting_a_month(hass: HomeAssistant, entry: MockConfigEntry, ws) -> None:
    await ws("set_month", entry_id=entry.entry_id, month="2026-11", usage=13550)
    response = await ws("delete_month", entry_id=entry.entry_id, month="2026-11")

    assert response["result"]["months"] == []
    assert response["result"]["missing_months"] == ["2026-11"]
    assert await _last_sum(hass, usage_statistic_id(entry.entry_id)) is None


@pytest.mark.parametrize(
    ("month", "usage"),
    [("2026-12", 100), ("2027-01", 100), ("2026-11", -1), ("2026-11", 1.5)],
)
async def test_invalid_months_are_rejected(
    entry: MockConfigEntry, ws, month: str, usage
) -> None:
    response = await ws("set_month", entry_id=entry.entry_id, month=month, usage=usage)

    assert not response["success"]


async def test_sensors(hass: HomeAssistant, entry: MockConfigEntry, ws) -> None:
    await ws("set_month", entry_id=entry.entry_id, month="2026-09", usage=13776)
    await ws("set_month", entry_id=entry.entry_id, month="2026-11", usage=13550, cost=42.1)

    usage = hass.states.get("sensor.water_latest_monthly_usage")
    assert usage.state == "13550"
    assert usage.attributes["month"] == "2026-11"
    assert usage.attributes["unit_of_measurement"] == "L"
    assert "state_class" not in usage.attributes
    assert hass.states.get("sensor.water_latest_monthly_cost").state == "42.1"
    missing = hass.states.get("sensor.water_missing_months")
    assert missing.state == "1"
    assert missing.attributes["months"] == ["2026-10"]


async def test_reminder_follows_last_month(
    hass: HomeAssistant, entry: MockConfigEntry, ws
) -> None:
    assert _reminder_shown(hass, entry)

    await ws("set_month", entry_id=entry.entry_id, month="2026-11", usage=13550)

    assert not _reminder_shown(hass, entry)


async def test_reminder_waits_for_reminder_day(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    # 1 January 2027: December is now last Month, but it's before the 10th
    freezer.move_to("2027-01-01 00:00:05+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not _reminder_shown(hass, entry)
    assert hass.states.get("sensor.water_missing_months").state == "1"

    freezer.move_to("2027-01-10 00:00:05+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _reminder_shown(hass, entry)


async def test_panel_is_admin_only(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, hass_read_only_access_token
) -> None:
    assert hass.data["frontend_panels"][PANEL_URL_PATH].require_admin

    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": "water_tracker/entries"})
    assert not (await client.receive_json())["success"]


async def test_removing_deletes_everything(
    hass: HomeAssistant, entry: MockConfigEntry, ws, hass_storage
) -> None:
    await ws("set_month", entry_id=entry.entry_id, month="2026-11", usage=13550)
    assert await _last_sum(hass, usage_statistic_id(entry.entry_id))

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert PANEL_URL_PATH not in hass.data["frontend_panels"]
    assert f"water_tracker.{entry.entry_id}" not in hass_storage
    assert not _reminder_shown(hass, entry)
    assert await _last_sum(hass, usage_statistic_id(entry.entry_id)) is None


async def test_months_survive_a_reload(
    hass: HomeAssistant, entry: MockConfigEntry, ws
) -> None:
    await ws("set_month", entry_id=entry.entry_id, month="2026-11", usage=13550)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    response = await ws("months", entry_id=entry.entry_id)
    assert response["result"]["months"] == [
        {"month": "2026-11", "usage": 13550, "cost": None}
    ]
