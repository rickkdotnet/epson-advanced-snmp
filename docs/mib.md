# ET-8500 SNMP evidence

Evidence comes from a private Epson enterprise walk and read-only SNMP v2c polling on one ET-8500 on 2026-12-12. The archived walk does not contain standard-MIB values. Live samples during an existing print run showed `hrPrinterStatus=4` and the marker life count rising from 1163 to 1164. No jobs or maintenance operations were started. Repeated polls continued to report `4`; no live idle sample was captured. Treat proprietary meanings as provisional unless explicitly corroborated below.

## Identity, status, and job visibility

| Instance OID | Observation |
| --- | --- |
| `.1.3.6.1.2.1.1.2.0` | `sysObjectID = .1.3.6.1.4.1.1248.1.1.2.1.3.5.69.69.80.83.50` |
| `.1.3.6.1.2.1.43.5.1.1.16.1` | `prtGeneralPrinterName = ET-8500 Series` on this device. This field can contain a user-configured name. |
| `.1.3.6.1.2.1.43.5.1.1.17.1` | `prtGeneralSerialNumber` returns a string. Value withheld. |
| `E.1.1.1.2.1.1` | `ET-8500` model string. `E.1.1.1.1.1.1` is an IEEE 1284-style device ID containing `MFG:EPSON` and `MDL:ET-8500 Series`; do not log the full value. |
| `.1.3.6.1.2.1.25.3.2.1.5.1` | `hrDeviceStatus=2` (running) during printing. |
| `.1.3.6.1.2.1.25.3.5.1.1.1` | `hrPrinterStatus=4` (printing). Standard idle is `3`; do not substitute `hrDeviceStatus` or ST2. |
| `.1.3.6.1.2.1.25.3.5.1.2.1` | `hrPrinterDetectedErrorState = 00` (no reported bits set). |
| `.1.3.6.1.2.1.43.10.2.1.3.1.1` / `.4.1.1` / `.5.1.1` | Marker unit `7` (impressions), life count `1163 → 1164`, power-on count `0` in the first walk. Use life count for cumulative impressions, not completed print jobs. |
| `.1.3.6.1.4.1.1248.1.1.1.0` | Integer `3` during printing; meaning not established. |

`E` expands to `.1.3.6.1.4.1.1248.1.2.2` throughout. The standard tables used device index `1` and marker index `1` on this unit; discover these indices on other devices. The Printer-MIB input-name column `.1.3.6.1.2.1.43.8.2.1.13.1.I` reports indices 1–5: Rear Auto Sheet Feeder, Sheet feeder bin 1, Sheet feeder bin 2, Manual feed Rear, and CDR Tray. Do not equate these indices with Epson paper-size table indices.

An SNMP GETNEXT starting at the Job Monitoring MIB root (`.1.3.6.1.4.1.2699.1.1`) returned `.1.3.6.1.4.1.2699.1.2.1.1.1.0` (`en-US`), outside the job subtree, while printing. No current-job row, ID, or document name was verified. The rising counter corroborates activity, but neither a cumulative counter nor `printing(4)` identifies a job. The Printer-MIB alert walk had no in-subtree rows in the live test.

## Consumables: three independent readings

For standard Printer-MIB supplies, append `C.1.I` to `.1.3.6.1.2.1.43.11.1.1`. Columns `3`, `6`, `7`, `8`, and `9` are colorant index, description, unit, maximum capacity, and current level. All six rows reported class `3`, type `5`, unit `1` (`other`), and maximum `100`. The levels are therefore on a 0–100 scale, although the unit enum is **not** `percent`. There is no maintenance cartridge row in the observed Printer-MIB table. Colorant name comes from `.1.3.6.1.2.1.43.12.1.1.4.1.K`; the two black supplies share colorant index `1`, so join on the supply row and description to distinguish them.

| Supply row `I` | Printer-MIB description | Colorant `K` | Printer-MIB level | Epson `E.28.1.1.2.1.I` | ST2 `0F` ID/sub-ID and level |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | Photo Black Ink Bottle | 1 | 96 | 96 | `01/00 = 96` (tentative distinction; see below) |
| 2 | Black Ink Bottle | 1 | 92 | 92 | `0B/00 = 92` |
| 3 | Cyan Ink Bottle | 2 | 96 | 96 | `03/01 = 96` |
| 4 | Magenta Ink Bottle | 3 | 91 | 91 | `04/02 = 91` |
| 5 | Yellow Ink Bottle | 4 | 91 | 91 | `05/03 = 91` |
| 6 | Gray Ink Bottle | 5 | 94 | 94 | `16/13 = 94` (archive `95`) |
| 7 | Not exposed | — | — | 73 | Tag `0D = 73` |

`E.30.1.1.4.1.I` independently labels rows 1–6 `Photo Black`, `Black`, `Cyan`, `Magenta`, `Yellow`, `Gray`, in that order. `E.30.1.1.3.1.I` returns `1,1,2,3,4,5`, matching Printer-MIB colorant indices. `E.30.1.1.19.1.I` returns `15,1,2,3,4,9`; do not use these as ST2 IDs. `E.30.5.1` contains numeric mapping rows with two indices after the device index; no further semantics were established.

`E.28.1.1.5.1.7` and `E.28.1.1.18.1.7` both return `Maintenance Cartridge C9345`; `E.28.1.1.21.1.I` is `1002` for ink rows and `1003` for row 7. The agreement with ST2 proves the level reading and box identity, not its direction. Confirm whether `73` is remaining capacity or used capacity against the device UI or a longitudinal capture. Do not invert it or rename it as a separate internal waste counter without evidence.

### ST2 over SNMP GET

`E.1.1.1.4.1` returned the binary `@BDC ST2\r\n` frame directly via SNMP GET; `E.1.1.1.4.1.1` returned the same bytes in the same request. The archive used the shorter instance. Prefer the observed shorter instance for this unit and do not infer table index conventions from this alias. No ESC/P, USB, raw print socket, or SNMP SET command was needed.

The header is followed by a two-byte little-endian payload length (`A3 00` in these samples), then one-byte tag, one-byte length, and value records. Tag `01` was `03` in the archive and live while Host Resources reported printing. Upstream calls `03` “Waiting”; this evidence does not justify mapping it to idle or printing on this model. No tag `02` error appeared in the inspected frames; do not infer an error code from arbitrary matching bytes elsewhere. Tag `0D` is the one-byte maintenance-box value (`49` hex = `73`). Tag `0F` is `19` bytes with a leading stride `03`, followed by six rows of `[ID, sub-ID, level]`. Wire order differs from supply-table order. Color IDs and level matching together support the table above: the upstream dye IDs distinguish cyan from equally full photo black and magenta from equally full yellow. The two black subtype names are inferred from this unit's readings and an upstream `0B` matte-black label; do not generalize the mapping to other models. The archive-to-live gray change `95 → 94` agrees in both Epson level sources. See the [upstream decoder](https://github.com/Ircama/epson_print_conf/blob/2dc3bebacf314f22bd6484acdb2a7434c7cc00ad/epson_print_conf.py#L1744-L1968) for TLV structure, not authority on ET-8500 color or state names.

## Epson enterprise branch comparison

These are instance suffixes under `E`. Values list archive → initial live → later live where sampled. Size and medium labels are read directly from the printer. For other branches, counter co-movement does not prove a specific counter name or unit.

| Branch | Representative instances and values | Evidence |
| --- | --- | --- |
| `6` | `6.1.1.2.1.2 = A4/Letter`; `6.1.1.4.1.2 = 1159 → 1161 → 1162` (Integer); `6.1.1.5.1.2 = 1148 → 1150` (Counter32); `6.2.1.2.1.5 = 62` matches `6.1.1.16.1.2 = 62`; `6.2.1.4.1.5 = 1126 → 1128` | Paper-size buckets. Code 62 appears in both tables; the second count is not interchangeable with the first. |
| `7` | `7.1.1.2.1.1 = Plain`, `.2.1.4 = MP-HW`, `.2.1.10 = Photo Sticker` under `7.1.1`; `7.1.1.10.1.1 = 850 → 852 → 853` (Counter32), row 4 `300`, row 10 `1` | Media-type labels and counters. |
| `23` | `23.5.1.1.1.1 = 101`, `23.5.1.2.1.1 = 2970`, `23.5.1.3.1.1 = 2100`; `23.1.1.4.1.3 = 440 → 441`; `23.9.1.3.1.2.5 = 423 → 424 → 425` (Counter32) | Dimensions are consistent with A4 in tenths of a millimeter; row meanings and the relation to the standard input table are unverified. |
| `27` | `27.1.1.4.1.1 = 1150 → 1152 → 1153`; `27.6.1.4.1.1.1 = 1152 → 1154 → 1155`; `27.6.1.5.1.1.1 = 1144 → 1146`; `27.1.1.18.1.1 = 104080 → 104240` (all Counter32) | Several print-correlated counters at different offsets. None equals the standard marker life count. |
| `28` | `28.1.1.2.1.I`, rows 1–7 | Ink and maintenance levels; see above. |
| `30` | `30.1.1.4.1.I`, rows 1–6 | Epson ink color labels; see above. |
| `49` | `49.2.1.3.1.1 = ESC/P-R`, row 2 `Other`; `49.2.1.5.1.1 = 571 → 573 → 574` (Integer), row 2 `590` | Language-labeled buckets; a print-correlated Integer is not a current-job ID. |
| `50` | `50.2.1.4.1.10 = 45895629 → 46122314 → 46139923`; `50.3.1.3.1.1.2 = 39891 → 39983` (Counter32); `50.4.1.2.1.I = 1002` for observed rows 1–36 | High-rate counters and grouped ink-like rows. Units and their relationship to remaining ink are unproven. |
| `51` | `51.3.1.8.1 / .9.1 / .10.1 = 2/10/3` under `51.3.1`; `51.4.1.4.1.10 = 3`; `51.5.1.3.1.10 = 114 → 116 → 117` (Counter32) | Indexed telemetry; no proven current-job or event interpretation. Raw octet fields are withheld. |

## Capture another state

Run `sh scripts/capture.sh PRINTER_HOST` with Net-SNMP and Python 3 installed. The script emits a timestamp, numeric status, selected counters, ink and maintenance readings, numeric alert codes, and selected ST2 fields. It omits arbitrary ST2 fields, alert descriptions, and names. It brackets the capture with printer status and life count; a changed bracket means it is not a single-state snapshot. For paper-out, cover-open, or other faults, capture them only if they occur naturally or a human has independently authorized and produced the state. Take another capture after recovery. Keep raw walks and identity octets out of the repository.

References: [Host Resources MIB (RFC 2790)](https://www.rfc-editor.org/rfc/rfc2790.html), [Printer MIB v2 (RFC 3805)](https://www.rfc-editor.org/rfc/rfc3805.html), and [Job Monitoring MIB (RFC 2707)](https://www.rfc-editor.org/rfc/rfc2707.html).
