"""The Water Tracker sidebar panel."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey

from .const import (
    DOMAIN,
    PANEL_COMPONENT,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STATIC_URL,
)

_FRONTEND_DIR = Path(__file__).parent / "frontend"
# Static paths can't be unregistered, so they're registered at most once
_STATIC_REGISTERED: HassKey[bool] = HassKey(f"{DOMAIN}_static_registered")
_PANEL_REGISTERED: HassKey[bool] = HassKey(f"{DOMAIN}_panel_registered")


async def async_register_panel(hass: HomeAssistant) -> None:
    """Add the admin-only Water Tracker panel to the sidebar."""
    if hass.data.get(_PANEL_REGISTERED):
        return
    if not hass.data.get(_STATIC_REGISTERED):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(_FRONTEND_DIR), cache_headers=False)]
        )
        hass.data[_STATIC_REGISTERED] = True
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=f"{STATIC_URL}/{PANEL_COMPONENT}.js?v={version}",
        require_admin=True,
    )
    hass.data[_PANEL_REGISTERED] = True


@callback
def async_unregister_panel(hass: HomeAssistant) -> None:
    """Remove the Water Tracker panel from the sidebar."""
    if hass.data.pop(_PANEL_REGISTERED, False):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
