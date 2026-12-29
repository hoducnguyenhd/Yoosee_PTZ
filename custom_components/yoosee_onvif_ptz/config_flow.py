from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_DEFAULT_DURATION,
    CONF_DEFAULT_SPEED,
    CONF_INVERT_PAN,
    CONF_INVERT_TILT,
    CONF_PORT,
    CONF_PROFILE_TOKEN,
    DEFAULT_DURATION,
    DEFAULT_INVERT_PAN,
    DEFAULT_INVERT_TILT,
    DEFAULT_PORT,
    DEFAULT_PROFILE_TOKEN,
    DEFAULT_SPEED,
    DOMAIN,
)


class YooseePtzConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Yoosee ONVIF PTZ."""

    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = int(user_input.get(CONF_PORT, DEFAULT_PORT))
            unique_id = f"{host}:{port}"

            await self.async_set_unique_id(unique_id)
            self._abort_if_unique_id_configured()

            title = user_input.get(CONF_NAME, "").strip() or f"Yoosee {host}"
            return self.async_create_entry(
                title=title,
                data={
                    CONF_NAME: title,
                    CONF_HOST: host,
                    CONF_PORT: port,
                    CONF_PROFILE_TOKEN: user_input.get(
                        CONF_PROFILE_TOKEN, DEFAULT_PROFILE_TOKEN
                    ).strip(),
                    CONF_DEFAULT_SPEED: float(
                        user_input.get(CONF_DEFAULT_SPEED, DEFAULT_SPEED)
                    ),
                    CONF_DEFAULT_DURATION: float(
                        user_input.get(CONF_DEFAULT_DURATION, DEFAULT_DURATION)
                    ),
                    CONF_INVERT_PAN: bool(
                        user_input.get(CONF_INVERT_PAN, DEFAULT_INVERT_PAN)
                    ),
                    CONF_INVERT_TILT: bool(
                        user_input.get(CONF_INVERT_TILT, DEFAULT_INVERT_TILT)
                    ),
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default="Yoosee Camera"): str,
                vol.Required(CONF_HOST): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.Coerce(int),
                vol.Optional(
                    CONF_PROFILE_TOKEN, default=DEFAULT_PROFILE_TOKEN
                ): str,
                vol.Optional(
                    CONF_DEFAULT_SPEED, default=DEFAULT_SPEED
                ): vol.All(vol.Coerce(float), vol.Range(min=0.05, max=1.0)),
                vol.Optional(
                    CONF_DEFAULT_DURATION, default=DEFAULT_DURATION
                ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=10.0)),
                vol.Optional(
                    CONF_INVERT_PAN, default=DEFAULT_INVERT_PAN
                ): bool,
                vol.Optional(
                    CONF_INVERT_TILT, default=DEFAULT_INVERT_TILT
                ): bool,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> YooseePtzOptionsFlowHandler:
        """Get the options flow for this handler."""
        return YooseePtzOptionsFlowHandler()


class YooseePtzOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for Yoosee ONVIF PTZ."""

    async def async_step_init(self, user_input: dict | None = None) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_PROFILE_TOKEN: user_input[CONF_PROFILE_TOKEN].strip(),
                    CONF_DEFAULT_SPEED: float(user_input[CONF_DEFAULT_SPEED]),
                    CONF_DEFAULT_DURATION: float(user_input[CONF_DEFAULT_DURATION]),
                    CONF_INVERT_PAN: bool(
                        user_input.get(CONF_INVERT_PAN, DEFAULT_INVERT_PAN)
                    ),
                    CONF_INVERT_TILT: bool(
                        user_input.get(CONF_INVERT_TILT, DEFAULT_INVERT_TILT)
                    ),
                },
            )

        opts = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_PROFILE_TOKEN,
                    default=opts.get(CONF_PROFILE_TOKEN, DEFAULT_PROFILE_TOKEN),
                ): str,
                vol.Optional(
                    CONF_DEFAULT_SPEED,
                    default=float(opts.get(CONF_DEFAULT_SPEED, DEFAULT_SPEED)),
                ): vol.All(vol.Coerce(float), vol.Range(min=0.05, max=1.0)),
                vol.Optional(
                    CONF_DEFAULT_DURATION,
                    default=float(opts.get(CONF_DEFAULT_DURATION, DEFAULT_DURATION)),
                ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=10.0)),
                vol.Optional(
                    CONF_INVERT_PAN,
                    default=bool(opts.get(CONF_INVERT_PAN, DEFAULT_INVERT_PAN)),
                ): bool,
                vol.Optional(
                    CONF_INVERT_TILT,
                    default=bool(opts.get(CONF_INVERT_TILT, DEFAULT_INVERT_TILT)),
                ): bool,
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)
