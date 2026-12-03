"""Setup assistant (config flow) for Stats Porter."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
import voluptuous as vol

from .const import CONF_SIDEBAR, DEFAULT_SIDEBAR, DOMAIN, NAME


def _schema(sidebar: bool) -> vol.Schema:
    return vol.Schema({vol.Required(CONF_SIDEBAR, default=sidebar): selector.BooleanSelector()})


class StatsPorterConfigFlow(ConfigFlow, domain=DOMAIN):
    """One click setup: there is nothing to configure up front."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm the setup."""
        if user_input is not None:
            return self.async_create_entry(
                title=NAME, data={CONF_SIDEBAR: bool(user_input[CONF_SIDEBAR])}
            )
        return self.async_show_form(step_id="user", data_schema=_schema(DEFAULT_SIDEBAR))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> StatsPorterOptionsFlow:
        """Return the options flow."""
        return StatsPorterOptionsFlow()


class StatsPorterOptionsFlow(OptionsFlow):
    """Change the settings later."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the same form as during setup."""
        if user_input is not None:
            return self.async_create_entry(data={CONF_SIDEBAR: bool(user_input[CONF_SIDEBAR])})
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init", data_schema=_schema(bool(current.get(CONF_SIDEBAR, DEFAULT_SIDEBAR)))
        )
