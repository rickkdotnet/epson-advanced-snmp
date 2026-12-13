# SNMP-UI tray and display telemetry

[SNMP-UI source at `f1a3257`](https://github.com/GernotAlthammer/ha-snmp/blob/f1a3257f05f18e0928dfda160cfd3068d3ee9c7f/custom_components/snmp_ui/config_flow.py) walks `prtInputDescription` (`1.3.6.1.2.1.43.8.2.1.13.1`) at setup. It makes one sensor for each returned row, using the row's description as its name and the matching `prtInputCurrentLevel` (`1.3.6.1.2.1.43.8.2.1.10.1.<row>`) as its state. It does not add maximum capacity by default.

## Live ET-8500 readings

| Row | `prtInputDescription` | `prtInputMaxCapacity` in sheets | `prtInputCurrentLevel` |
| --- | --- | ---: | ---: |
| 1 | Rear Auto Sheet Feeder | 50 | -2 |
| 2 | Sheet feeder bin 1 | 20 | -2 |
| 3 | Sheet feeder bin 2 | 100 | -2 |
| 4 | Manual feed Rear | 1 | -2 |
| 5 | CDR Tray | 1 | -2 |

All rows returned `prtInputCapacityUnit = 8` (sheets), and `prtInputStatus = 0` in this sample. These readings identify the inputs and their reported maximum capacities. They do not measure how much paper remains. SNMP-UI reverses `-2` and `-3`: [RFC 3805](https://www.rfc-editor.org/rfc/rfc3805.html) defines `-2` as unknown, `-3` as at least one unit remains, and `-1` as other/no restriction. Treat the observed `-2` as unknown, not loaded or empty.

The Display sensor reads `prtConsoleDisplayBufferText` at `1.3.6.1.2.1.43.16.5.1.2.1.1`: line 1 of the logical printer console buffer. A single live GET returned `Ready` for the console, `printing(4)` for `hrPrinterStatus`, `00` for `hrPrinterDetectedErrorState`, and 1166 for `prtMarkerLifeCount`. These are separate signals. The console text is a candidate diagnostic, not yet a replacement for the fused printer status. It is localized by the device and may not always match the physical panel. Test during a real fault before using it as a status source. Avoid recording arbitrary raw console text by default.

No integration behavior changed during this comparison. All printer requests were read-only and limited to standard monitoring objects.
