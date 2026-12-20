"""Config flow for the Evi van Lanschot integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import EviApiClient, EviApiError
from .const import CONF_FUND_ID, DOMAIN


class EviConfigFlow(ConfigFlow, domain=DOMAIN):
    """Let the user pick a fund by name."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._funds: dict[str, str] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the available funds and create an entry for the selected one."""
        if user_input is not None:
            fund_id = user_input[CONF_FUND_ID]
            await self.async_set_unique_id(fund_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=self._funds[fund_id], data={CONF_FUND_ID: fund_id}
            )

        try:
            self._funds = await EviApiClient(
                async_get_clientsession(self.hass)
            ).async_get_funds()
        except EviApiError:
            return self.async_abort(reason="cannot_connect")

        configured = self._async_current_ids()
        options = [
            SelectOptionDict(value=fund_id, label=f"{name} ({fund_id})")
            for fund_id, name in sorted(
                self._funds.items(), key=lambda fund: fund[1].casefold()
            )
            if fund_id not in configured
        ]
        if not options:
            return self.async_abort(reason="all_funds_configured")

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_FUND_ID): SelectSelector(
                        SelectSelectorConfig(
                            options=options, mode=SelectSelectorMode.DROPDOWN
                        )
                    )
                }
            ),
        )
