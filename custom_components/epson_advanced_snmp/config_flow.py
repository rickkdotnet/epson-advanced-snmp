"""Set up an Epson printer over SNMP."""

from __future__ import annotations

import ipaddress
import re
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import DEFAULT_COMMUNITY, DOMAIN, JOB_METADATA, POLL_SECONDS, UPDATE_INTERVAL
from .coordinator import CONF_COMMUNITY, printer_id
from .snmp import Client, SNMPError
from .telemetry import identify


def normalize_host(value: str) -> str:
    """Accept an IP literal or DNS hostname, not a URL or host:port."""
    value = value.strip()
    try:
        return str(ipaddress.IPv4Address(value))
    except ValueError:
        pass
    host = value.removesuffix(".").encode("idna").decode("ascii").lower()
    if len(host) > 253 or not all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
        for part in host.split(".")
    ):
        raise ValueError("Invalid hostname")
    return host


class EpsonConfigFlow(ConfigFlow, domain=DOMAIN):
    """Validate SNMP connectivity and prevent duplicate entries."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        return EpsonOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Request a host and SNMP read community."""
        errors: dict[str, str] = {}
        values = user_input or {}
        if user_input is not None:
            try:
                host = normalize_host(values[CONF_HOST])
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            else:
                self._async_abort_entries_match({CONF_HOST: host})
                community = values[CONF_COMMUNITY]
                client = Client(host, community)
                try:
                    identity = await identify(client)
                except (SNMPError, TimeoutError, OSError):
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(printer_id(host, identity.serial))
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=identity.model,
                        data={CONF_HOST: host, CONF_COMMUNITY: community},
                    )
                finally:
                    await client.close()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_HOST, default=values.get(CONF_HOST, "")
                    ): TextSelector(),
                    vol.Required(
                        CONF_COMMUNITY, default=DEFAULT_COMMUNITY
                    ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                }
            ),
            errors=errors,
        )


class EpsonOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(POLL_SECONDS, default=self.config_entry.options.get(
                    POLL_SECONDS, int(UPDATE_INTERVAL.total_seconds()),
                )): vol.All(vol.Coerce(int), vol.Range(min=10, max=3600)),
                vol.Optional(JOB_METADATA, default=self.config_entry.options.get(JOB_METADATA, False)): bool,
            }),
        )
