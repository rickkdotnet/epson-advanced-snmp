"""Offline ST2 protocol tests, runnable with Python's standard library."""

from pathlib import Path
import sys
import unittest

# Import only the standalone module, not the Home Assistant package.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "custom_components" / "epson_advanced_snmp"))
from st2 import ST2Error, ST2Status, parse_st2  # noqa: E402


def frame(payload: bytes) -> bytes:
    return b"@BDC ST2\r\n" + len(payload).to_bytes(2, "little") + payload


class ST2Tests(unittest.TestCase):
    def test_sanitized_printing_capture(self):
        data = bytes.fromhex((HERE / "fixtures" / "st2_printing.hex").read_text())
        result = parse_st2(data)
        self.assertEqual(result.status, 3)
        self.assertEqual(result.errors, ())
        self.assertEqual(result.warnings, ())
        self.assertEqual(result.maintenance, 73)
        self.assertEqual(result.ink, {
            "photo_black": 96, "black": 92, "cyan": 96,
            "magenta": 91, "yellow": 91, "gray": 95,
        })
        self.assertEqual(parse_st2(b"\x00" + data), result)

    def test_numeric_codes_including_zero_and_unknown(self):
        data = frame(bytes.fromhex("01 01 fe 02 01 00 02 01 99 04 02 14 fe 04 01 10"))
        self.assertEqual(parse_st2(data), ST2Status(254, (0, 153), (20, 254, 16), {}, None))

    def test_absent_and_unknown_fields(self):
        self.assertEqual(parse_st2(frame(b"")), ST2Status(None, (), (), {}, None))
        # 0x37 reports box state, not the maintenance level.
        data = frame(bytes.fromhex("fa 00 04 00 37 03 02 01 00"))
        self.assertEqual(parse_st2(data), ST2Status(None, (), (), {}, None))

    def test_extended_ink_records_and_unknown_pair(self):
        data = frame(bytes.fromhex("0f 09 04 03 02 55 00 03 01 00 ff 0d 02 00 ff"))
        self.assertEqual(parse_st2(data), ST2Status(None, (), (), {"cyan": 0}, 0))

    def test_16_bit_little_endian_length(self):
        data = frame(b"\xfa\xff" + bytes(255) + b"\x01\x01\x04")
        self.assertEqual(parse_st2(data).status, 4)

    def test_bad_frame(self):
        for data in (b"", b"@BDC ST2\r\n\x01", b"x" + frame(b""),
                     frame(b"\x01\x01\x03")[:-1], frame(b"") + b"\x00"):
            with self.subTest(data=data), self.assertRaises(ST2Error):
                parse_st2(data)

    def test_bad_field(self):
        for payload in ("01", "ff 02 00", "01 00", "01 02 03 04", "02 00",
                        "0d 00", "0f 00", "0f 01 00", "0f 01 02", "0f 03 03 01 00"):
            with self.subTest(payload=payload), self.assertRaises(ST2Error):
                parse_st2(frame(bytes.fromhex(payload)))


if __name__ == "__main__":
    unittest.main()
