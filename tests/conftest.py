"""Fixtures for Water Tracker tests."""

from collections.abc import AsyncGenerator

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from custom_components.water_tracker.const import CONF_REMINDER_DAY, DOMAIN


@pytest.fixture(autouse=True)
def auto_enable(recorder_mock, enable_custom_integrations) -> None:
    """Run every test with the recorder and custom integrations enabled."""


@pytest.fixture
async def entry(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> AsyncGenerator[MockConfigEntry]:
    """Set up a water supply on 20 December 2026 in London."""
    await hass.config.async_set_time_zone("Europe/London")
    hass.config.currency = "GBP"
    freezer.move_to("2026-12-20 12:00:00+00:00")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Water",
        unique_id="water",
        options={CONF_REMINDER_DAY: 10},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry
