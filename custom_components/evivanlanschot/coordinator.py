"""Data update coordinator for the Evi van Lanschot integration."""

from __future__ import annotations

from datetime import date
import logging

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import EviApiClient, EviApiError
from .const import CONF_FUND_ID, DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type EviConfigEntry = ConfigEntry[EviCoordinator]


class EviCoordinator(DataUpdateCoordinator[dict[date, float]]):
    """Fetch the prices of one fund and keep them in long-term statistics."""

    config_entry: EviConfigEntry

    def __init__(self, hass: HomeAssistant, entry: EviConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=UPDATE_INTERVAL,
        )
        self.fund_id: str = entry.data[CONF_FUND_ID]
        self._client = EviApiClient(async_get_clientsession(hass))
        self._stored: dict[date, float] = {}

    async def _async_update_data(self) -> dict[date, float]:
        """Fetch the prices and store the ones that are new."""
        try:
            prices = await self._client.async_get_prices(self.fund_id)
        except EviApiError as err:
            raise UpdateFailed(str(err)) from err
        self._store_prices(prices)
        return prices

    @callback
    def _store_prices(self, prices: dict[date, float]) -> None:
        """Write new or corrected prices to the long-term statistics.

        Long-term statistics are never purged by the recorder, so prices remain
        available after the API has dropped them. Writing a date that is already
        stored updates it, so importing everything after a restart is harmless.
        """
        changed = {
            day: price for day, price in prices.items() if self._stored.get(day) != price
        }
        if not changed:
            return
        async_add_external_statistics(
            self.hass,
            StatisticMetaData(
                mean_type=StatisticMeanType.ARITHMETIC,
                has_sum=False,
                name=self.config_entry.title,
                source=DOMAIN,
                statistic_id=f"{DOMAIN}:{self.fund_id.lower()}",
                unit_class=None,
                unit_of_measurement=CURRENCY_EURO,
            ),
            [
                StatisticData(
                    start=dt_util.start_of_local_day(day),
                    mean=price,
                    min=price,
                    max=price,
                )
                for day, price in changed.items()
            ],
        )
        self._stored.update(changed)
