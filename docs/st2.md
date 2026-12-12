# Epson ST2 parser

`parse_st2(data: bytes) -> ST2Status` accepts the raw OCTET STRING value from Epson SNMP OID `1.3.6.1.4.1.1248.1.2.2.1.1.1.4.1`. It does not accept a complete SNMP packet or text-formatted hex. It requires `@BDC ST2\r\n` at the start, optionally preceded by one NUL byte. The next two bytes give the payload length as an unsigned little-endian integer. Each payload field has a one-byte tag, a one-byte size, and that many value bytes.

| Tag | Result member | Meaning |
| --- | --- | --- |
| `0x01` | `status: int \| None` | One status byte. Ircama labels `0x00` error, `0x01` self-printing, `0x02` busy, `0x03` waiting, `0x04` idle, `0x05` paused, `0x07` cleaning, and `0x0F` nozzle check. `0x03` occurred in the printing capture but is not a unique printing indicator. |
| `0x02` | `errors: tuple[int, ...]` | One error byte per field. Examples: `0x00` fatal error, `0x02` cover open, `0x04` paper jam, `0x06` paper out, `0x10` waste ink overflow. |
| `0x04` | `warnings: tuple[int, ...]` | Each byte is one warning code. For example, `0x14` means low photo black on documented models. Other codes can have model-dependent meanings. |
| `0x0D` | `maintenance: int \| None` | First raw maintenance-tank byte. The parser does not assume whether this measures used or remaining capacity. It does not read box state from `0x37` as a level. |
| `0x0F` | `ink: dict[str, int]` | First byte gives record width (at least three). The first three bytes of each record are cartridge ID, color ID, and raw level. Extra record bytes are ignored. |

## ET-8500 ink ID pairs

| Cartridge ID | Color ID | Dictionary key |
| --- | --- | --- |
| `0x01` | `0x00` | `photo_black` |
| `0x0B` | `0x00` | `black` |
| `0x03` | `0x01` | `cyan` |
| `0x04` | `0x02` | `magenta` |
| `0x05` | `0x03` | `yellow` |
| `0x16` | `0x13` | `gray` |

Ircama documents the two ID bytes and calls `0x0B` matte black. Abrasive distinguishes `0x01` photo black from `0x0B` matte black. Epson lists black separately from photo black and gray in the [ET-8500 ink specifications](https://files.support.epson.com/docid/cpd5/cpd59879/source/specifications/references/et8500_8550_l8160_l8180/spex_ink_et8500_8550_us_can.html). The gray pair is inferred from the remaining record in the six-ink ET-8500 capture after matching the other five pairs. It is not a published universal color ID. The parser is not model-aware. Only use these semantic names on a model with a confirmed matching palette.

## Missing and malformed data

Missing scalar fields return `None`; missing codes return empty tuples. Unknown status, error, and warning codes remain numeric. Errors and warnings retain wire order. Unknown fields and ink ID pairs are ignored. The last occurrence wins for each scalar and ink key. Ink and maintenance levels are raw bytes, not clamped or rescaled.

`ST2Error` subclasses `ValueError`. It signals bad framing, a mismatched frame length, truncated fields, or malformed fields the parser interprets. The parser does not expose unparsed payloads, which can include job names or serial numbers.

## Offline fixture and references

`tests/fixtures/st2_printing.hex` retains only types `0x01`, `0x0D`, `0x0F`, and `0x37` from a real in-print ET-8500 frame. Its payload length was recomputed. It contains no job name, serial number, or network metadata. Run the tests without Home Assistant: `python3 -m unittest discover -s tests -p test_st2.py`.

Protocol references: [Ircama's ST2 field notes](https://github.com/Ircama/epson_print_conf#st2-status-reply-codes) and [abrasive's Epson x900 status decoder](https://github.com/abrasive/x900-otsakupuhastajat/blob/master/emanage.py).
