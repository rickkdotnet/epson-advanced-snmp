import asyncio
from pathlib import Path
import sys
from types import ModuleType

import pytest
from pysnmp.proto.rfc1902 import Counter32, Integer32, OctetString

package = ModuleType('_epson_core')
package.__path__ = [str(Path(__file__).resolve().parents[1] / 'custom_components' / 'epson_advanced_snmp')]
sys.modules[package.__name__] = package
from _epson_core.snmp import Client, SNMPError
from _epson_core.telemetry import (
    ALERT, HR_BITS, HR_STATUS, LIFE_COUNT, LIFE_UNIT, Identity, decode_error_bits, poll,
)
from _epson_core.profiles import ET8500
from _epson_core.messages import message


class Sample:
    def __init__(self, data):
        self.data = data
        self.calls = []

    async def get(self, oids):
        self.calls.append(oids)
        return {oid: self.data[oid] for oid in oids if oid in self.data}

    async def get_next(self, oids):
        self.calls.append(oids)
        rows = [key for key in sorted(self.data) if key.startswith(ALERT)]
        keys = [next((key for key in rows if key > oid), None) for oid in oids]
        return {key: self.data[key] for key in keys if key is not None}


def test_paper_out_with_offline_overrides_printing():
    sample = Sample({HR_STATUS + '1': 4, HR_BITS + '1': b'\x42'})
    data = asyncio.run(poll(sample, Identity('ET-8500', None, 1, ET8500)))
    assert data['error'] == ('paper_out',)
    assert data['problem'] and data['paper_out']
    assert data['status'] == 'waiting'
    assert len(sample.calls) == 2 and sample.calls[0].count(ET8500.st2_oid) == 1
    assert data['paper_out_input'] is None


def test_real_cassette_2_alert_shape_and_recovery():
    sample = Sample({HR_STATUS + '1': 1, HR_BITS + '1': b'\x42',
                     ALERT + '4.1.2': 8, ALERT + '5.1.2': 3, ALERT + '7.1.2': 808})
    identity = Identity('ET-8500', None, 1, ET8500)
    data = asyncio.run(poll(sample, identity))
    assert message('nl', data['error'][0], data['paper_out_input']) == 'Papier op in lade 2'
    assert message('en', data['error'][0], data['paper_out_input']) == 'Out of paper in cassette 2'
    sample.data[HR_BITS + '1'] = b'\x02'
    sample.calls.clear()
    data = asyncio.run(poll(sample, identity))
    assert (data['status'], data['problem'], data['error'], data['paper_out_input']) == ('offline', False, (), None)
    assert len(sample.calls) == 1


def test_alert_timeout_keeps_base_paper_error():
    class AlertTimeout(Sample):
        async def get_next(self, oids):
            raise SNMPError('timeout')

    sample = AlertTimeout({HR_BITS + '1': b'\x42'})
    data = asyncio.run(poll(sample, Identity('ET-8500', None, 1, ET8500)))
    assert data['problem'] and data['error'] == ('paper_out',) and data['paper_out_input'] is None


def test_multiple_octets_and_unknown_bits():
    assert decode_error_bits(b'\x94\x01') == (
        ('no_ink', 'paper_jam', 'hr_bit_15'), ('low_paper',),
    )


@pytest.mark.parametrize('bits,unit,expected', [(b'\0', 7, 0), (None, 8, None)])
def test_missing_not_zero_and_count_requires_impressions(bits, unit, expected):
    reply = {LIFE_COUNT + '1.1': 0, LIFE_UNIT + '1.1': unit}
    if bits is not None:
        reply[HR_BITS + '1'] = bits
    data = asyncio.run(poll(Sample(reply), Identity('ET-8500', None, 1, ET8500)))
    assert data['pages'] == expected
    assert data['problem'] is (False if bits else None)


def test_idle_poll_skips_slow_oids_but_refreshes_on_print_transition():
    identity = Identity('ET-8500', None, 1, ET8500)
    sample = Sample({HR_STATUS + '1': 3, HR_BITS + '1': b'\x00',
                     LIFE_UNIT + '1.1': 7, LIFE_COUNT + '1.1': 110})
    cached = {'pages': 100, 'gray': 94}
    idle = asyncio.run(poll(sample, identity, idle_cache=cached, refresh_idle=False))
    assert (idle['pages'], idle['gray']) == (100, 94)
    assert sample.calls == [[HR_STATUS + '1', HR_BITS + '1', ET8500.st2_oid]]
    sample.calls.clear()
    sample.data[HR_STATUS + '1'] = 4
    printing = asyncio.run(poll(sample, identity, idle_cache=idle, refresh_idle=False))
    assert (printing['status'], printing['pages']) == ('printing', 110)
    assert len(sample.calls) == 2 and ET8500.st2_oid not in sample.calls[1]


def test_empty_reply():
    with pytest.raises(SNMPError):
        asyncio.run(poll(Sample({}), Identity('ET-8500', None, 1, ET8500)))


def test_st2_conditions_and_verified_private_supply_fallback():
    tlvs = bytes.fromhex('01 01 00 02 01 06 02 01 42 04 01 ff')
    frame = b'@BDC ST2\r\n' + len(tlvs).to_bytes(2, 'little') + tlvs
    supplies = dict(ET8500.supplies)
    sample = Sample({HR_STATUS + '1': 4, ET8500.st2_oid: frame,
                     supplies['gray']: 94, supplies['maintenance']: 73})
    data = asyncio.run(poll(sample, Identity('ET-8500', None, 1, ET8500)))
    assert data['paper_out'] and data['problem'] and data['status'] == 'error'
    assert data['error'] == ('paper_out', 'st2_error_42')
    assert data['warning'] == ('st2_warning_ff',)
    assert (data['gray'], data['maintenance']) == (94, 73)


def test_transport_preserves_octets_and_counter32(monkeypatch):
    async def get_cmd(*args, **kwargs):
        return None, 0, 0, [('1.2.3', Counter32(1164)), ('1.2.4', Integer32(7)),
                             ('1.2.5', OctetString(b'\x00\x42'))]

    monkeypatch.setattr('_epson_core.snmp.get_cmd', get_cmd)

    async def run():
        client = Client('127.0.0.1', 'test')
        try:
            assert await client.get(['1.2.3', '1.2.4', '1.2.5']) == {
                '1.2.3': 1164, '1.2.4': 7, '1.2.5': b'\x00\x42',
            }
        finally:
            await client.close()

    asyncio.run(run())


def test_silent_udp_peer():
    class Silent(asyncio.DatagramProtocol):
        pass

    async def probe():
        transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
            Silent, local_addr=('127.0.0.1', 0),
        )
        client = Client('127.0.0.1', 'test', port=transport.get_extra_info('sockname')[1],
                        timeout=0.1, retries=0)
        try:
            with pytest.raises(SNMPError):
                await asyncio.wait_for(client.get([HR_STATUS + '1']), timeout=3)
        finally:
            await client.close()
            transport.close()

    asyncio.run(probe())
