# ET-8500 live capture: paper out in cassette 2

Observed 2026-12-13 at 09:24 UTC; user confirmed cassette 2 was out of paper. Status and marker lifetime count were unchanged across the bracketed capture (status 1, 1182 impressions). Only read-only monitoring queries were used.

| Source | Reading | Interpretation |
| --- | --- | --- |
| Host Resources `hrPrinterDetectedErrorState` (`1.3.6.1.2.1.25.3.5.1.2.1`) | Raw octet `42` hex (printable ASCII `B`) | RFC 2790 bits 1 and 6: no paper and offline; printer still reachable via SNMP. |
| Host Resources `hrPrinterStatus` (`1.3.6.1.2.1.25.3.5.1.1.1`) | `1` | `other`; not specific enough to diagnose the condition. |
| Epson ST2 (`1.3.6.1.4.1.1248.1.2.2.1.1.1.4.1`) | `01 01 00`, `02 01 06` | Fault state and paper-out code; these TLVs do not identify the tray. |
| Printer-MIB console (`1.3.6.1.2.1.43.16.5.1.2.1.<line>`) | `Paper Out`, `Paper out in Cassette 2.`; lines 3–5 empty | Line 2 supplies detail absent from SNMP-UI's line-1-only sensor. |
| Printer-MIB alert row (`1.3.6.1.2.1.43.18.1.1.<column>.1.1`) | severity `.2` = 3; group `.4` = 8; group index `.5` = 3; location `.6` = -2; code `.7` = 808; description `.8` = `Paper out in Cassette 2.` | Structured alert: input group, `inputMediaSupplyEmpty`; input row 3 is `Sheet feeder bin 2`. The alert row index is not the tray index. |
| Printer-MIB `prtInputCurrentLevel` (`1.3.6.1.2.1.43.8.2.1.10.1.<row>`) | All five `-2` | All levels remain unknown even with a confirmed empty tray. |
| Printer-MIB `prtInputStatus` (`1.3.6.1.2.1.43.8.2.1.11.1.<row>`) | `19,0,19,0,0` | Rear auto feeder and cassette 2 both changed from 0 to 19; not a unique tray identifier in this capture. |

Implementation candidate: read the Printer-MIB alert table conditionally on a detected fault, and join input alerts to cached input-row names via group index. Keep console text as optional diagnostic evidence rather than parsing localized prose for the tray. Recheck alert disappearance after recovery. No integration behavior changed during this capture.

A later live cassette 2 incident used alert row 2 instead of row 1, with the same input group index 3 and code 808. v0.1.5 resolves the changing alert row using a bounded GETNEXT lookup. This was verified in isolated Home Assistant against the physical printer during that fault.
