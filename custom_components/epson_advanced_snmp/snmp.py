"""Read-only asyncio SNMP v2c transport. No MIB lookups or write API."""

import asyncio

from pyasn1.type.univ import Integer
from pysnmp.hlapi.v3arch.asyncio import (
    CommunityData, ContextData, ObjectIdentity, ObjectType, SnmpEngine,
    UdpTransportTarget, get_cmd,
)
from pysnmp.proto import rfc1902, rfc1905
from pysnmp.error import PySnmpError


class SNMPError(Exception):
    """The printer did not return a usable SNMP response."""


class Client:
    def __init__(self, host: str, community: str, *, port: int = 161,
                 timeout: float = 2, retries: int = 1):
        self._host = host
        self._auth = CommunityData(community, mpModel=1)
        self._port = port
        self._timeout = timeout
        self._retries = retries
        self._engine = None
        self._target = None
        self._lock = asyncio.Lock()

    async def get(self, oids) -> dict[str, int | bytes]:
        keys = tuple(oids)
        if not keys:
            return {}
        async with self._lock:
            try:
                if self._target is None:
                    self._target = await UdpTransportTarget.create(
                        (self._host, self._port), timeout=self._timeout, retries=self._retries,
                    )
                if self._engine is None:
                    self._engine = SnmpEngine()
                indication, status, _, values = await get_cmd(
                    self._engine, self._auth, self._target, ContextData(),
                    *(ObjectType(ObjectIdentity(oid)) for oid in keys), lookupMib=False,
                )
            except (OSError, PySnmpError) as exc:
                raise SNMPError('SNMP transport failed') from exc
            if indication or status:
                raise SNMPError('SNMP response failed')
            result = {}
            for oid, value in values:
                if isinstance(value, (rfc1905.NoSuchObject, rfc1905.NoSuchInstance,
                                      rfc1905.EndOfMibView)):
                    continue
                if isinstance(value, rfc1902.OctetString):
                    result[str(oid)] = value.asOctets()
                elif isinstance(value, Integer):
                    result[str(oid)] = int(value)
            return result

    async def close(self):
        async with self._lock:
            if self._engine is not None:
                self._engine.close_dispatcher()
                self._engine = None
            self._target = None
