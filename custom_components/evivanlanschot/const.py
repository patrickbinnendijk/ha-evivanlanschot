"""Constants for the Evi van Lanschot integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "evivanlanschot"

CONF_FUND_ID: Final = "fund_id"

# The API publishes one price per trading day.
UPDATE_INTERVAL: Final = timedelta(hours=6)
