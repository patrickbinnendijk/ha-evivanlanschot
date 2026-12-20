"""Client for the public Evi van Lanschot fund API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

BASE_URL = "https://www.evivanlanschot.nl/Umbraco/Api/FundServiceApi"
TIMEOUT = ClientTimeout(total=30)


class EviApiError(Exception):
    """The API could not be reached or returned unusable data."""


class EviApiClient:
    """Client for the public Evi van Lanschot fund API."""

    def __init__(self, session: ClientSession) -> None:
        """Initialize the client."""
        self._session = session

    async def async_get_funds(self) -> dict[str, str]:
        """Return the names of all available funds, keyed by fund id."""
        data = await self._async_get("GetFundsPricesOverview")
        try:
            # The overview is an object holding one list of funds per product group.
            funds = {
                fund["id"]: fund["name"].strip()
                for group in data.values()
                for fund in group
            }
        except (AttributeError, KeyError, TypeError) as err:
            raise EviApiError("Unexpected fund overview format") from err
        if not funds:
            raise EviApiError("The fund overview is empty")
        return funds

    async def async_get_prices(self, fund_id: str) -> dict[date, float]:
        """Return all known prices of a fund, keyed by date in ascending order."""
        data = await self._async_get("GetFundsPricesHistory", {"id": fund_id})
        prices: dict[date, float] = {}
        try:
            # Each fund holds several overlapping series (month, threeMonths,
            # oneYear, ...). The longer ones are sparser, so merge them all.
            for fund in data:
                if fund["id"] != fund_id:
                    continue
                for series in fund.values():
                    if not isinstance(series, list):
                        continue
                    for point in series:
                        day = datetime.fromisoformat(point["date"]).date()
                        prices[day] = float(point["price"])
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            raise EviApiError("Unexpected price history format") from err
        if not prices:
            raise EviApiError(f"No prices available for fund {fund_id}")
        return dict(sorted(prices.items()))

    async def _async_get(self, method: str, params: dict[str, str] | None = None) -> Any:
        """Call an API method and return the decoded JSON."""
        try:
            async with self._session.get(
                f"{BASE_URL}/{method}", params=params, timeout=TIMEOUT
            ) as response:
                response.raise_for_status()
                return await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise EviApiError(f"Error calling {method}: {err!r}") from err
