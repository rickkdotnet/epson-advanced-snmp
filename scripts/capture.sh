#!/bin/sh
# Read-only ET-8500 state snapshot. Use only on an authorized printer.
set -eu
host=${1:?usage: sh scripts/capture.sh PRINTER_HOST}
e=.1.3.6.1.4.1.1248.1.2.2
m=.1.3.6.1.2.1
get() { snmpget -v2c -c "${SNMP_COMMUNITY:-public}" -On -Oe -t 2 -r 0 "udp:$host" "$@"; }
walk() { snmpwalk -v2c -c "${SNMP_COMMUNITY:-public}" -On -Oe -t 2 -r 0 "udp:$host" "$@"; }
date -u '+%Y-%m-%dT%H:%M:%SZ'
get "$m.25.3.5.1.1.1" "$m.25.3.5.1.2.1" "$m.43.10.2.1.4.1.1" \
    "$e.6.1.1.4.1.2" "$e.7.1.1.10.1.1" "$e.23.9.1.3.1.2.5" \
    "$e.27.1.1.4.1.1" "$e.27.6.1.4.1.1.1" "$e.49.2.1.5.1.1" \
    "$e.50.2.1.4.1.10" "$e.51.5.1.3.1.10"
walk "$m.43.11.1.1.9.1"
walk "$e.28.1.1.2.1"
# Alert code only; descriptions are not captured.
walk "$m.43.18.1.1.7.1"
# Validate the ST2 frame before emitting only known numeric fields.
st2=$(snmpget -v2c -c "${SNMP_COMMUNITY:-public}" -On -Ox -t 2 -r 0 "udp:$host" "$e.1.1.1.4.1")
printf '%s\n' "$st2" | python3 -c '
import sys
_, sep, payload = sys.stdin.read().partition(" = Hex-STRING: ")
if not sep:
    sys.exit("ST2 unavailable: expected an octet string")
b = bytes.fromhex(payload)
if not b.startswith(b"@BDC ST2\r\n") or len(b) < 12 or int.from_bytes(b[10:12], "little") != len(b)-12:
    sys.exit("ST2 unavailable: invalid header or length")
i = 12
results = []
while i < len(b):
    if i+2 > len(b) or i+2+b[i+1] > len(b):
        sys.exit("ST2 unavailable: truncated field")
    tag, count = b[i:i+2]
    p = b[i+2:i+2+count]
    if tag in (1, 2, 13) and count == 1:
        results.append(f"ST2 {tag:02X}: {p[0]}")
    if tag == 4:
        results.append("ST2 04 warning codes: " + " ".join(f"{v:02X}" for v in p))
    if tag == 15 and count == 19 and p[0] == 3:
        results.append("ST2 0F (id/sub-id=level): " + " ".join(
            f"{p[j]:02X}/{p[j+1]:02X}={p[j+2]}" for j in range(1, count, 3)))
    i += 2+count
print("\n".join(results))
'
get "$m.25.3.5.1.1.1" "$m.43.10.2.1.4.1.1"
