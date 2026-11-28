"""Config flow for TP25."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback

from .const import DOMAIN
from .settings import options_schema, validate_options

if TYPE_CHECKING:
    from homeassistant.components.bluetooth import BluetoothServiceInfoBleak


class TP25ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a TP25 config flow."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: object,  # noqa: ARG004
    ) -> TP25OptionsFlow:
        """Return the options flow for a TP25 entry."""
        return TP25OptionsFlow()

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle a discovered TP25."""
        address = discovery_info.address
        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=discovery_info.name or "ThermoPro TP25",
            data={"address": address},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a manual address entry."""
        if user_input is not None:
            address: str = user_input["address"].upper()
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title="ThermoPro TP25",
                data={"address": address},
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("address"): str}),
        )


class TP25OptionsFlow(OptionsFlow):
    """Persist the hub settings HA should re-push on every connect."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show or save the desired hub settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            error = validate_options(user_input)
            if error is not None:
                errors["base"] = error
            else:
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=options_schema(self.config_entry.options),
            errors=errors,
        )
