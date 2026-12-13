"""Turn one grouped SNMP sample into stable, privacy-preserving entity values."""
from dataclasses import dataclass
import re

from .profiles import Profile, select_profile
from .snmp import SNMPError
from .st2 import ST2Error, parse_st2

HR = '1.3.6.1.2.1.25.3.'
PRT = '1.3.6.1.2.1.43.'
HR_STATUS = HR + '5.1.1.'
HR_BITS = HR + '5.1.2.'
HR_DESC = HR + '2.1.3.'
PRT_SERIAL = PRT + '5.1.1.17.'
LIFE_UNIT = PRT + '10.2.1.3.'
LIFE_COUNT = PRT + '10.2.1.4.'
ALERT = PRT + '18.1.1.'
PAPER_OUT = {'paper_out', 'input_tray_empty'}

BIT_NAMES = ('low_paper', 'paper_out', 'low_ink', 'no_ink', 'cover_open',
             'paper_jam', 'offline', 'service_required', 'input_tray_missing',
             'output_tray_missing', 'supply_missing', 'output_near_full',
             'output_full', 'input_tray_empty', 'maintenance_overdue')
WARNING_BITS = {0, 2, 11, 14}
WAITING = {'paper_out', 'cover_open', 'input_tray_empty', 'output_full',
           'input_tray_missing', 'output_tray_missing', 'wrong_paper'}
# ST2 paper out has been verified on the ET-8500.
ST2_ERRORS = {0x02: 'cover_open', 0x04: 'paper_jam', 0x06: 'paper_out'}


@dataclass(frozen=True)
class Identity:
    model: str
    serial: str | None
    index: int
    profile: Profile


def _text(value):
    return value.decode('ascii', errors='replace').strip('\x00 ') if isinstance(value, bytes) else ''


async def identify(client):
    # Index 1 is confirmed for ET-8500. No walks or subnet discovery.
    index = 1
    data = await client.get([HR_DESC + '1', HR_STATUS + '1', PRT_SERIAL + '1'])
    model = _text(data.get(HR_DESC + '1'))
    if not re.search(r'\bepson\b', model, re.I) or HR_STATUS + '1' not in data:
        raise SNMPError('No supported Epson printer found at device index 1')
    return Identity(model, _text(data.get(PRT_SERIAL + '1')) or None, index, select_profile(model))


def decode_error_bits(value: bytes) -> tuple[tuple[str, ...], tuple[str, ...]]:
    errors, warnings = [], []
    for i, octet in enumerate(value):
        for bit in range(8):
            if octet & (0x80 >> bit):
                index = 8 * i + bit
                name = BIT_NAMES[index] if index < len(BIT_NAMES) else f'hr_bit_{index}'
                (warnings if index in WARNING_BITS else errors).append(name)
    return tuple(errors), tuple(warnings)


def classify(hr_status, st2_status, errors, warnings):
    critical = set(errors) - WAITING
    if critical:
        return 'error'
    if set(errors) & WAITING:
        return 'waiting'
    if errors:
        return 'error'
    if warnings:
        return 'warning'
    if hr_status == 4:
        return 'printing'
    if hr_status == 5:
        return 'busy'
    if hr_status == 3:
        return 'ready'
    if st2_status in (1, 2, 7, 15):
        return 'busy'
    if st2_status == 4:
        return 'ready'
    return 'unknown'


async def paper_out_input(client, index):
    """Find a matching alert even when the printer increments its row index."""
    bases = [f'{ALERT}{column}.{index}' for column in (4, 5, 7)]
    cursors = bases
    try:
        for _ in range(4):
            alert = await client.get_next(cursors)
            keys = [next((key for key in alert if key.startswith(base + '.')), None)
                    for base in bases]
            if None in keys or keys == cursors:
                return None
            if len({key.rsplit('.', 1)[1] for key in keys}) != 1:
                return None
            group, row, code = (alert[key] for key in keys)
            if group == 8 and code == 808 and isinstance(row, int) and 1 <= row <= 5:
                return row
            cursors = keys
    except SNMPError:
        return None
    return None


async def poll(client, identity: Identity, *, idle_cache=None, refresh_idle=True):
    index = str(identity.index)
    hr_status_oid, hr_bits_oid = HR_STATUS + index, HR_BITS + index
    life_count, life_unit = LIFE_COUNT + index + '.1', LIFE_UNIT + index + '.1'
    profile = identity.profile
    meters = [life_count, life_unit, *(oid for _, oid in profile.supplies)]
    compact = idle_cache is not None and not refresh_idle
    oids = [hr_status_oid, hr_bits_oid]
    if profile.st2_oid:
        oids.append(profile.st2_oid)
    if not compact:
        oids.extend(meters)
    data = await client.get(oids)
    if not data:
        raise SNMPError('No usable printer values returned')
    raw_bits = data.get(hr_bits_oid)
    has_bits = isinstance(raw_bits, bytes) and bool(raw_bits)
    errors, warnings = decode_error_bits(raw_bits) if has_bits else ((), ())
    offline = 'offline' in errors
    errors = tuple(code for code in errors if code != 'offline')
    st2 = None
    raw_st2 = data.get(profile.st2_oid)
    if isinstance(raw_st2, bytes):
        try:
            st2 = parse_st2(raw_st2)
        except ST2Error:
            # Keep standard MIB status usable if the proprietary frame is malformed.
            pass
    if st2:
        errors += tuple(ST2_ERRORS.get(code, f'st2_error_{code:02x}') for code in st2.errors)
        if st2.status == 0 and not errors and not offline:
            errors += ('st2_fault',)
        warnings += tuple(f'st2_warning_{code:02x}' for code in st2.warnings)
    errors, warnings = tuple(dict.fromkeys(errors)), tuple(dict.fromkeys(warnings))
    hr_status = data.get(hr_status_oid)
    paper_out = bool(PAPER_OUT.intersection(errors))
    input_row = await paper_out_input(client, index) if paper_out and profile.st2_oid else None
    status = classify(hr_status, st2.status if st2 else None, errors, warnings)
    if offline and not errors and not warnings:
        status = 'offline'
    if compact and status != 'ready' and status != 'offline':
        try:
            data.update(await client.get(meters))
            compact = False
        except SNMPError:
            # A failed supplemental read must not hide a new status or fault.
            pass
    count = data.get(life_count)
    result = {
        'status': status,
        'error': errors if has_bits or st2 or errors else None,
        'warning': warnings if has_bits or st2 or warnings else None,
        'problem': bool(errors) if has_bits or st2 or errors else None,
        'paper_out': paper_out if has_bits or st2 else None,
        'paper_out_input': input_row,
        'paper_jam': 'paper_jam' in errors if has_bits or st2 else None,
        'cover_open': 'cover_open' in errors if has_bits or st2 else None,
        'active_job': True if hr_status == 4 else (False if hr_status == 3 else None),
        'pages': count if data.get(life_unit) == 7 and isinstance(count, int) and count >= 0 else None,
    }
    if st2:
        result.update({name: level for name, level in st2.ink.items() if 0 <= level <= 100})
        if st2.maintenance is not None and 0 <= st2.maintenance <= 100:
            result['maintenance'] = st2.maintenance
    for name, oid in profile.supplies:
        value = data.get(oid)
        if isinstance(value, int) and 0 <= value <= 100:
            result.setdefault(name, value)
    if compact and idle_cache is not None:
        result['pages'] = idle_cache.get('pages')
        if profile.supplies:
            for name, _ in profile.supplies:
                result.setdefault(name, idle_cache.get(name))
    return result