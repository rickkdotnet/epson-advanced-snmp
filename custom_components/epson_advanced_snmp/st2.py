"""Decode an Epson @BDC ST2 SNMP value without any Home Assistant imports."""

from __future__ import annotations

from dataclasses import dataclass


class ST2Error(ValueError):
    """The value is not a well-formed ST2 frame."""


@dataclass(frozen=True)
class ST2Status:
    """Numeric status and supply readings from one ST2 frame."""

    status: int | None
    errors: tuple[int, ...]
    warnings: tuple[int, ...]
    ink: dict[str, int]
    maintenance: int | None


_HEADER = b"@BDC ST2\r\n"
# Exact cartridge ID and color ID pairs for the ET-8500 palette.
_INK_NAMES = {
    (0x01, 0x00): "photo_black",
    (0x0B, 0x00): "black",
    (0x03, 0x01): "cyan",
    (0x04, 0x02): "magenta",
    (0x05, 0x03): "yellow",
    (0x16, 0x13): "gray",
}


def _read_ink(value: bytes, ink: dict[str, int]) -> None:
    if not value or value[0] < 3 or (len(value) - 1) % value[0]:
        raise ST2Error("invalid ST2 ink record width or length")
    for start in range(1, len(value), value[0]):
        cartridge, color, level = value[start : start + 3]
        if (name := _INK_NAMES.get((cartridge, color))) is not None:
            ink[name] = level


def parse_st2(data: bytes) -> ST2Status:
    """Parse an ST2 value with an optional leading NUL byte.

    Unknown field types and ink ID pairs are ignored. Unknown status,
    error, and warning codes are preserved as integers.
    """
    if data.startswith(b"\x00"):
        data = data[1:]
    start = len(_HEADER)
    if not data.startswith(_HEADER) or len(data) < start + 2:
        raise ST2Error("missing or truncated ST2 header")
    payload = data[start + 2 :]
    if len(payload) != int.from_bytes(data[start : start + 2], "little"):
        raise ST2Error("ST2 payload length does not match header")

    status = maintenance = None
    errors: list[int] = []
    warnings: list[int] = []
    ink: dict[str, int] = {}
    offset = 0
    while offset < len(payload):
        if len(payload) - offset < 2:
            raise ST2Error("truncated ST2 field header")
        tag, size = payload[offset : offset + 2]
        start = offset + 2
        offset = start + size
        if offset > len(payload):
            raise ST2Error(f"truncated ST2 field 0x{tag:02x}")
        value = payload[start:offset]

        if tag in (0x01, 0x02) and size != 1:
            raise ST2Error(f"ST2 field 0x{tag:02x} requires one code byte")
        if tag == 0x01:
            status = value[0]
        elif tag == 0x02:
            errors.append(value[0])
        elif tag == 0x04:
            warnings.extend(value)
        elif tag == 0x0D:
            if not value:
                raise ST2Error("missing ST2 maintenance reading")
            maintenance = value[0]
        elif tag == 0x0F:
            _read_ink(value, ink)

    return ST2Status(status, tuple(errors), tuple(warnings), ink, maintenance)
