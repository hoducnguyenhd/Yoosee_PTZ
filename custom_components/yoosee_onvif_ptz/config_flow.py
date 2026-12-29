from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME

from .const import (
    CONF_DEFAULT_DURATION,
    CONF_DEFAULT_SPEED,
    CONF_PORT,
    CONF_PROFILE_TOKEN,
    DEFAULT_DURATION,
    DEFAULT_PORT,
    DEFAULT_PROFILE_TOKEN,
    DEFAULT_SPEED,
    DOMAIN,
)


class YooseePtzConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            await self.async_set_unique_id(f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=user_input[CONF_NAME],
                data=user_input,
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default="Yoosee 101"): str,
                vol.Required(CONF_HOST): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Optional(CONF_PROFILE_TOKEN, default=DEFAULT_PROFILE_TOKEN): str,
                vol.Optional(CONF_DEFAULT_SPEED, default=DEFAULT_SPEED): vol.Coerce(float),
                vol.Optional(CONF_DEFAULT_DURATION, default=DEFAULT_DURATION): vol.Coerce(float),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)
