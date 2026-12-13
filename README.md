# Epson Advanced SNMP for Home Assistant

Read-only local monitoring over SNMP v2c. Tested with the EcoTank ET-8500 and Home Assistant Core 2026.12.2. Other Epson models with Host Resources printer index 1 are eligible for standard telemetry, but are not validated.

## Install on Home Assistant Container

1. Copy `custom_components/epson_advanced_snmp/` into `custom_components/` in the persistent Home Assistant configuration volume.
2. Restart Home Assistant. Under **Settings → Devices & services → Add integration**, select **Epson Advanced SNMP**.
3. Enter the printer hostname or IPv4 address and its read-only SNMP community. Ensure that the container can reach the printer on UDP 161.
4. Open **Configure** on the entry to change the polling interval. The default is 30 seconds; the accepted range is 10–3600 seconds.

`hacs.json` and the component layout are included for a HACS custom repository. This project has not been published or installed through HACS. After publication, add the repository URL under HACS custom repositories with category **Integration**.

SNMP v2c transmits the community in cleartext. Use it on a trusted LAN with a read-only community. Home Assistant stores the community in config-entry data; protect your configuration and backups. Polling sends a grouped GET with one ST2 object and verified monitoring OIDs. It does not send SNMP SETs, request printers to perform jobs, or upload telemetry.

## Interpret the entities

When Ready, status, error bits and ST2 are still read at the configured interval (30 seconds by default); the lifetime counter and fallback consumable OIDs are read on the first poll at or after five minutes. Last known slow values stay visible between those polls, and ink carried by ST2 stays current. Activity or a fault switches back to full polling. A wake or paper-out transition is not delayed by the slow interval.

- Printer status combines standard status and error bits with ST2. Specific faults outrank Busy. Paper out or an open cover generally shows Waiting, with the Problem sensor still active. An unknown critical code shows Error. Errors and Warnings expose counts and localized `messages` plus stable `codes` attributes.
- Six ink percentages use verified ET-8500 color mappings. The maintenance-box entity exposes a **raw level**, not proven remaining capacity.
- Total impressions counts printed sides, not sheets. The printing binary sensor mirrors `hrPrinterStatus`; it does not prove that a specific job is active. The ET-8500 kept reporting printing between observations, so do not use this entity as a job-completion trigger yet.
- An SNMP timeout makes entities unavailable. Neither a timeout nor the standard Idle state proves that the printer is asleep. The effect of 30-second SNMP polls on sleep is not yet established.
- An SNMP offline bit alone produces an Offline status, not a printer error. The integration does not send push notifications. For your own notification automation, trigger on the Problem binary sensor changing to `on`, not on any status change or on `unavailable`.
- On an ET-8500 paper-out event, a bounded GETNEXT lookup checks current Printer-MIB alert rows without assuming a fixed alert index. When an alert identifies an input, the Errors sensor includes its name in `messages` and Printer status exposes the same text in `paper_out_message`. Otherwise the generic paper-out message remains.
- Unverified counter, tray, paper, and job fields are documented rather than exposed. No document names or raw ST2 frames enter Home Assistant state.

## Validate a state on the printer

For `custom:ha-printer-card`, select this device's Printer status sensor as `entity`. The card's automatic suggestion recognizes its `printing` state option and may select another printer first on multi-printer setups. Leave cartridges unset: the card can identify the six same-device ink sensors by their `marker_type` and color attributes. The status exposes `state_message` for faults such as a named empty cassette. Existing entity IDs are retained. The status `printing` now means the printer reports printing; `busy` is reserved for other activity such as warm-up.

The ET-8500 current job sensor uses read-only IPPS Get-Jobs on TCP 631 when the printer reports activity or a fault. It counts completed impressions, not sheets. `current_page` is an estimate (`completed + 1` during processing), and `total_impressions` is included only when reported. Idle, hidden jobs and missing counters do not create a zero reading. Jobs sent outside IPP may not appear in the printer's IPP job list. A failed IPPS request does not interrupt SNMP monitoring.

The printer may use a self-signed certificate: this local IPPS request does not verify its identity and sends no credentials. Use only on a trusted network. Document and owner lookup is off by default. Enable it under Configure to expose the live `document` and `owner` attributes on the print job details sensor if the printer supplies them. The integration excludes these attributes from Recorder; they are still visible to authorized Home Assistant users and automations.

Run `sh scripts/capture.sh PRINTER_HOST` when the panel shows Idle, Printing, Paper Out, or Cover Open. Capture Paper Jam only if it occurs naturally. Note what the panel says at the time. The script emits numeric telemetry without printing the private ST2 payload. Set `SNMP_COMMUNITY` in your local shell if the read-only community differs from the default.

For sleep testing, let the printer reach sleep without SNMP polling and note how long it takes. Repeat under the same conditions with this integration enabled. Observe the panel or a power meter rather than using SNMP to decide whether it woke up. Disable other printer polls during both runs to avoid mixing causes.

Run the offline suite with `python -m pytest -q` after installing `pytest` and `pysnmp==7.1.22`. To test the full Core path with a real ET-8500, install `homeassistant==2026.12.2` in an isolated Python 3.14 environment and run `python scripts/ha_smoke.py PRINTER_HOST`. The smoke test uses a disposable configuration and asks for the community interactively.

References: [Epson OID evidence](docs/mib.md), [ST2 protocol](docs/st2.md), [upstream review and license comparison](docs/research.md), and [Home Assistant validation](docs/ha-validation.md).
