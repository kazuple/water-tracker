"""Config and options flows for Water Tracker."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)
from homeassistant.util import slugify

from .const import CONF_REMINDER_DAY, DEFAULT_REMINDER_DAY, DOMAIN

_OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_REMINDER_DAY): NumberSelector(
            NumberSelectorConfig(min=1, max=28, step=1, mode=NumberSelectorMode.BOX)
        )
    }
)


class WaterTrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a water supply."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name the water supply."""
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            await self.async_set_unique_id(slugify(name))
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=name,
                data={},
                options={CONF_REMINDER_DAY: DEFAULT_REMINDER_DAY},
            )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_NAME, default="Water"): str}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WaterTrackerOptionsFlow:
        """Return the options flow."""
        return WaterTrackerOptionsFlow()


class WaterTrackerOptionsFlow(OptionsFlowWithReload):
    """Change when the reminder appears."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the reminder day."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_REMINDER_DAY: int(user_input[CONF_REMINDER_DAY])}
            )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
