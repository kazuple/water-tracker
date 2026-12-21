"""Websocket commands used by the Water Tracker panel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .months import Month
from .tracker import WaterTracker, last_finished_month


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the Water Tracker websocket commands."""
    for command in (ws_entries, ws_months, ws_set_month, ws_delete_month):
        websocket_api.async_register_command(hass, command)


def _month(value: Any) -> Month:
    try:
        return Month.parse(str(value))
    except ValueError as err:
        raise vol.Invalid(str(err)) from err


def _tracker(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> WaterTracker | None:
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if (
        entry is None
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
    ):
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "Water Tracker entry not found"
        )
        return None
    return entry.runtime_data


def _snapshot(tracker: WaterTracker) -> dict[str, Any]:
    return {
        "months": [
            {"month": str(month), "usage": record.usage, "cost": record.cost}
            for month, record in sorted(tracker.months.items(), reverse=True)
        ],
        "missing_months": [str(month) for month in tracker.missing_months()],
        "last_finished_month": str(last_finished_month()),
        "currency": tracker.hass.config.currency,
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/entries"})
@websocket_api.require_admin
@callback
def ws_entries(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """List the loaded water supplies."""
    connection.send_result(
        msg["id"],
        [
            {"entry_id": entry.entry_id, "title": entry.title}
            for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        ],
    )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/months", vol.Required("entry_id"): str}
)
@websocket_api.require_admin
@callback
def ws_months(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Return the recorded and Missing Months of a water supply."""
    if tracker := _tracker(hass, connection, msg):
        connection.send_result(msg["id"], _snapshot(tracker))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_month",
        vol.Required("entry_id"): str,
        vol.Required("month"): _month,
        vol.Required("usage"): vol.All(int, vol.Range(min=0)),
        vol.Optional("cost"): vol.Any(
            None, vol.All(vol.Coerce(float), vol.Range(min=0))
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_month(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Record a Month, replacing anything already recorded for it."""
    if not (tracker := _tracker(hass, connection, msg)):
        return
    try:
        await tracker.async_set_month(msg["month"], msg["usage"], msg.get("cost"))
    except ValueError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(msg["id"], _snapshot(tracker))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/delete_month",
        vol.Required("entry_id"): str,
        vol.Required("month"): _month,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete_month(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Forget a recorded Month."""
    if not (tracker := _tracker(hass, connection, msg)):
        return
    try:
        await tracker.async_delete_month(msg["month"])
    except ValueError as err:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, str(err))
        return
    connection.send_result(msg["id"], _snapshot(tracker))
