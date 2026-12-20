"""Tests for the Evi van Lanschot integration."""

from datetime import date, timedelta

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from custom_components.evivanlanschot.api import BASE_URL
from custom_components.evivanlanschot.const import DOMAIN

FUND_ID = "NL0012671986"
NAME = "Evi Go Offensief"
ENTITY_ID = "sensor.evi_go_offensief_price"
STATISTIC_ID = "evivanlanschot:nl0012671986"
OVERVIEW_URL = f"{BASE_URL}/GetFundsPricesOverview"
HISTORY_URL = f"{BASE_URL}/GetFundsPricesHistory?id={FUND_ID}"

OVERVIEW = {
    "one": [{"id": FUND_ID, "name": NAME}],
    "plus": [{"id": "LU0940006884", "name": "Robeco Euro SDG Credits F EUR "}],
}


def history(recent: dict[str, float], older: dict[str, float] | None = None) -> list:
    """Build a price history response."""

    def points(prices: dict[str, float]) -> list:
        return [{"date": f"{d}T00:00:00", "price": p} for d, p in prices.items()]

    return [
        {
            "id": FUND_ID,
            "month": points(recent),
            "threeMonths": points(recent),
            "oneYear": points(older or {}),
            "tenYears": [],
        }
    ]


@pytest.fixture(autouse=True)
async def setup_environment(recorder_mock, enable_custom_integrations, hass):
    """Enable the recorder and custom integrations."""
    await hass.config.async_set_time_zone("Europe/Amsterdam")


def make_entry() -> MockConfigEntry:
    """Create a config entry."""
    return MockConfigEntry(
        domain=DOMAIN, title=NAME, unique_id=FUND_ID, data={"fund_id": FUND_ID}
    )


async def stored_prices(hass) -> dict[date, float]:
    """Read the prices from the long-term statistics."""
    await async_wait_recording_done(hass)
    stats = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        dt_util.utc_from_timestamp(0),
        None,
        {STATISTIC_ID},
        "hour",
        None,
        {"mean"},
    )
    return {
        dt_util.as_local(dt_util.utc_from_timestamp(row["start"])).date(): row["mean"]
        for row in stats.get(STATISTIC_ID, [])
    }


async def test_select_fund_by_name(hass, aioclient_mock) -> None:
    """A fund is selected by name and stored by id."""
    aioclient_mock.get(OVERVIEW_URL, json=OVERVIEW)
    aioclient_mock.get(HISTORY_URL, json=history({"2026-12-17": 24.72}))

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["data_schema"].schema["fund_id"].config["options"] == [
        {"value": FUND_ID, "label": f"{NAME} ({FUND_ID})"},
        {
            "value": "LU0940006884",
            "label": "Robeco Euro SDG Credits F EUR (LU0940006884)",
        },
    ]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"fund_id": FUND_ID}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == NAME
    assert result["data"] == {"fund_id": FUND_ID}
    await hass.async_block_till_done()

    # A fund that was already added is no longer offered.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    options = result["data_schema"].schema["fund_id"].config["options"]
    assert [option["value"] for option in options] == ["LU0940006884"]


@pytest.mark.parametrize("response", [{"status": 500}, {"json": {}}, {"text": "<html>"}])
async def test_select_fund_api_error(hass, aioclient_mock, response) -> None:
    """The flow aborts when the funds cannot be retrieved."""
    aioclient_mock.get(OVERVIEW_URL, **response)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"


async def test_sensor_and_backfill(hass, aioclient_mock) -> None:
    """The sensor shows the latest price and every price is stored on its own date."""
    aioclient_mock.get(
        HISTORY_URL,
        json=history(
            {"2026-12-16": 24.47, "2026-12-17": 24.72},
            {"2026-07-01": 20.5, "2026-12-16": 24.47},
        ),
    )
    entry = make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(ENTITY_ID)
    assert state.state == "24.72"
    assert state.attributes["price_date"] == "2026-12-17"
    assert state.attributes["unit_of_measurement"] == "€"
    assert await stored_prices(hass) == {
        date(2026, 7, 1): 20.5,
        date(2026, 12, 16): 24.47,
        date(2026, 12, 17): 24.72,
    }


async def test_prices_outlive_api_window(hass, aioclient_mock) -> None:
    """Stored prices are kept, extended and corrected as the API window moves."""
    aioclient_mock.get(
        HISTORY_URL, json=history({"2026-12-16": 24.47, "2026-12-17": 24.72})
    )
    entry = make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        HISTORY_URL, json=history({"2026-12-17": 24.75, "2026-12-18": 25.0})
    )
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=7))
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.states.get(ENTITY_ID).state == "25.0"
    expected = {
        date(2026, 12, 16): 24.47,
        date(2026, 12, 17): 24.75,
        date(2026, 12, 18): 25.0,
    }
    assert await stored_prices(hass) == expected

    # A reload imports everything again without creating duplicates.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await stored_prices(hass) == expected


async def test_setup_retries_without_prices(hass, aioclient_mock) -> None:
    """Setup is retried when the API knows no prices for the fund."""
    aioclient_mock.get(HISTORY_URL, json=[])
    entry = make_entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
