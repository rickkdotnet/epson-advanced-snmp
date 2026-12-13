"""Read-only IPPS Get-Jobs, requesting only explicitly selected attributes."""

import asyncio
import struct

from aiohttp import ClientError, ClientTimeout

_PRIORITY = {5: 0, 6: 1, 4: 2, 3: 3}
_FIELDS = 'job-state,job-impressions-completed,job-impressions'
_LIMIT = 65536


def request(uri, metadata=False):
    fields = _FIELDS + (',job-name,job-originating-user-name' if metadata else '')
    data = bytearray(struct.pack('!BBHI', 1, 1, 0x000A, 1) + b'\x01')
    for tag, name, value in (
        (0x47, 'attributes-charset', 'utf-8'),
        (0x48, 'attributes-natural-language', 'en'),
        (0x45, 'printer-uri', uri),
        (0x44, 'which-jobs', 'not-completed'),
        *((0x44, 'requested-attributes' if i == 0 else '', field)
          for i, field in enumerate(fields.split(','))),
    ):
        key, value = name.encode(), value.encode()
        data += bytes([tag]) + struct.pack('!H', len(key)) + key
        data += struct.pack('!H', len(value)) + value
    return bytes(data + b'\x03')


def _job_text(tag, value):
    if tag in (0x35, 0x36):  # textWithLanguage / nameWithLanguage
        if len(value) < 4:
            return None
        offset = 2 + struct.unpack_from('!H', value)[0]
        if offset + 2 > len(value):
            return None
        length = struct.unpack_from('!H', value, offset)[0]
        value = value[offset + 2:]
        if len(value) != length:
            return None
    elif tag not in (0x41, 0x42):
        return None
    return value.decode('utf-8', 'replace').strip()[:200]


def parse(data, metadata=False):
    if len(data) < 9 or struct.unpack_from('!HI', data, 2)[1] != 1 or data[2] != 0:
        raise ValueError('Invalid Get-Jobs response')
    offset = 8
    job, name = None, b''
    jobs = []
    while offset < len(data):
        tag = data[offset]
        offset += 1
        if tag == 3:
            break
        if tag < 0x10:
            job = {} if tag == 2 else None
            if job is not None:
                jobs.append(job)
            name = b''
            continue
        size = struct.unpack_from('!H', data, offset)[0]
        offset += 2
        if size:
            name = bytes(data[offset:offset + size])
        offset += size
        size = struct.unpack_from('!H', data, offset)[0]
        offset += 2
        value = data[offset:offset + size]
        if len(value) != size:
            raise ValueError('Truncated Get-Jobs attribute')
        offset += size
        if job is not None and name not in job:
            if tag in (0x21, 0x23) and len(value) == 4:
                job[name] = int.from_bytes(value, 'big', signed=True)
            elif metadata and name in (b'job-name', b'job-originating-user-name'):
                job[name] = _job_text(tag, value)
    else:
        raise ValueError('Get-Jobs response has no end tag')
    selected = min((j for j in jobs if j.get(b'job-state') in _PRIORITY),
                   key=lambda j: _PRIORITY[j[b'job-state']], default={})
    state = selected.get(b'job-state')
    done = selected.get(b'job-impressions-completed', -1)
    total = selected.get(b'job-impressions', -1)
    return {
        'job_impressions': done if state in (5, 6) and done >= 0 else None,
        'job_current_page': done + 1 if state == 5 and done >= 0 and (total < 0 or done < total) else None,
        'job_total': total if state in (5, 6) and total >= 0 else None,
        'job_name': selected.get(b'job-name') if state in (5, 6) else None,
        'job_owner': selected.get(b'job-originating-user-name') if state in (5, 6) else None,
    }


async def read_job(session, host, metadata=False):
    path = f'{host}:631/ipp/print'
    try:
        async with session.post(
            f'https://{path}', data=request(f'ipps://{path}', metadata),
            headers={'Content-Type': 'application/ipp'}, ssl=False,
            timeout=ClientTimeout(total=3), allow_redirects=False,
        ) as response:
            if response.status != 200 or response.content_type != 'application/ipp':
                return {}
            chunks = bytearray()
            async for chunk in response.content.iter_chunked(4096):
                chunks.extend(chunk)
                if len(chunks) > _LIMIT:
                    return {}
            return parse(chunks, metadata)
    except (ClientError, asyncio.TimeoutError, ValueError, struct.error):
        return {}
