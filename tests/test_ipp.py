import importlib.util
from pathlib import Path
import struct

import pytest

spec = importlib.util.spec_from_file_location('epson_ipp', Path(__file__).resolve().parents[1] / 'custom_components/epson_advanced_snmp/ipp.py')
ipp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ipp)
HEADER = bytes.fromhex('01 01 00 00 00 00 00 01')


def attribute(name, value, tag):
    value = struct.pack('!i', value) if isinstance(value, int) else value
    return bytes([tag]) + struct.pack('!H', len(name)) + name + struct.pack('!H', len(value)) + value


def job(state, done):
    return (b'\x02' + attribute(b'job-state', state, 0x23)
            + attribute(b'job-impressions-completed', done, 0x21)
            + attribute(b'job-impressions', 8, 0x21)
            + attribute(b'job-name', b'Test document', 0x42)
            + attribute(b'job-originating-user-name', b'Test owner', 0x42))


@pytest.mark.parametrize('buffer', [bytes, bytearray])
def test_active_before_queued_and_metadata_opt_in(buffer):
    frame = buffer(HEADER + job(3, 0) + job(6, 2) + job(5, 3) + b'\x03')
    data = ipp.parse(frame)
    assert (data['job_impressions'], data['job_current_page'], data['job_total']) == (3, 4, 8)
    assert data['job_name'] is data['job_owner'] is None
    assert ipp.parse(frame, True)['job_owner'] == 'Test owner'
    assert ipp.parse(frame, True)['job_name'] == 'Test document'
    assert b'job-name' not in ipp.request('ipps://printer:631/ipp/print')
    assert b'job-name' in ipp.request('ipps://printer:631/ipp/print', True)


@pytest.mark.parametrize('jobs,expected', [(b'', None), (job(3, 0), None), (job(5, -2), None), (job(6, 0), 0)])
def test_missing_or_stopped(jobs, expected):
    data = ipp.parse(HEADER + jobs + b'\x03')
    assert data['job_impressions'] == expected
    assert data['job_current_page'] is None


def test_truncated_reply():
    with pytest.raises((ValueError, struct.error)):
        ipp.parse(HEADER + job(5, 2)[:-1])


def test_epson_name_with_language():
    localized = b'\x00\x02en\x00\x04Test'
    frame = HEADER + b'\x02' + attribute(b'job-state', 5, 0x23)
    frame += attribute(b'job-name', localized, 0x36)
    frame += attribute(b'job-originating-user-name', localized[:-1], 0x36) + b'\x03'
    assert ipp.parse(frame, True)['job_name'] == 'Test'
    assert ipp.parse(frame, True)['job_owner'] is None
