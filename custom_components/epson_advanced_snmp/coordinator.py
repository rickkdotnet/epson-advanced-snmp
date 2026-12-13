"""Shared polling and printer identity."""

from __future__ import annotations

import logging
from datetime import timedelta
from time import monotonic
from typing import TYPE_CHECKING, Any

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DEFAULT_COMMUNITY, DOMAIN, JOB_METADATA, POLL_SECONDS, UPDATE_INTERVAL
from .ipp import read_job
from .snmp import Client, SNMPError
from .telemetry import identify, poll

if TYPE_CHECKING:
    from . import EpsonConfigEntry

CONF_COMMUNITY = "community"
_LOGGER = logging.getLogger(__name__)


def printer_id(host: str, serial: str | None) -> str:
    """Prefer the serial number; fall back to the configured endpoint."""
    return (
        f"serial:{serial.strip().casefold()}"
        if serial and serial.strip()
        else f"host:{host}"
    )


class EpsonCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll once for all entities belonging to a printer."""

    def __init__(self, hass: HomeAssistant, entry: EpsonConfigEntry) -> None:
        """Initialize a transport scoped to this config entry."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=entry.options.get(
                POLL_SECONDS, UPDATE_INTERVAL.total_seconds(),
            )),
            always_update=False,
        )
        self.host = entry.data[CONF_HOST]
        self._last_full_poll = float('-inf')
        self.client = Client(
            self.host, entry.data.get(CONF_COMMUNITY, DEFAULT_COMMUNITY)
        )

    async def _async_setup(self) -> None:
        """Identify the printer once per entry setup."""
        try:
            self.identity = await identify(self.client)
        except (SNMPError, TimeoutError, OSError) as err:
            raise UpdateFailed("Could not identify the printer over SNMP") from err
        self.printer_id = self.config_entry.unique_id or printer_id(
            self.host, self.identity.serial
        )
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.printer_id)},
            manufacturer="Epson",
            name=self.identity.model,
            model=self.identity.model,
            serial_number=self.identity.serial or None,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch one normalized snapshot; poll failures mark entities unavailable."""
        try:
            previous = self.data if self.last_update_success and self.data else {}
            idle_cache = previous if previous.get('status') == 'ready' else None
            now = monotonic()
            refresh_idle = now - self._last_full_poll >= 300
            data = await poll(self.client, self.identity, idle_cache=idle_cache,
                              refresh_idle=refresh_idle)
            if idle_cache is None or refresh_idle:
                self._last_full_poll = now
        except (SNMPError, TimeoutError, OSError) as err:
            raise UpdateFailed("Could not read the printer over SNMP") from err
        if self.identity.profile.st2_oid and data['status'] in {'printing', 'busy', 'waiting', 'error', 'warning'}:
            data.update(await read_job(async_get_clientsession(self.hass), self.host,
                                       self.config_entry.options.get(JOB_METADATA, False)))
        return data