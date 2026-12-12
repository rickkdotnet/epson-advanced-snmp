# Home Assistant validation

The integration was exercised in an isolated Home Assistant Core **2026.12.2** instance on Python 3.14 with `pysnmp==7.1.22`. The HACS compatibility floor reflects that tested Core release. No live instance was changed.

The test used Home Assistant’s actual custom integration loader, config-entry manager, entity and device registries, translation loader, and state machine. Only the SNMP transport was replaced; identity and polling used the integration’s telemetry code with deterministic printer responses.

Verified:

- Invalid host and unreachable printer errors, successful entry creation, and duplicate prevention by both host and serial number.
- Sixteen entities assigned to one Epson device, with translated English and Dutch status states.
- Unknown numeric condition codes retained in `codes`; readable messages rendered in `messages` using the configured Home Assistant language. Zero means no active notifications; an unknown count means the printer did not report enough information.
- Missing supply data remains unknown; polling failure makes all entities unavailable and clears stale notification attributes. A subsequent successful poll restores availability.
- Unload detaches entities and closes the transport.

A separate end-to-end run with `scripts/ha_smoke.py` loaded the finished integration in disposable Core 2026.12.2 and used the physical ET-8500. The poll returned `busy`, six ink levels, 1164 lifetime impressions, and 73 as a raw maintenance level. The run verified a 30-second default, entry reload at 60 seconds, and unload. It did not touch the production Home Assistant configuration.

Not covered: HACS installation from a published repository, compatibility with earlier Core releases, or real fault and sleep transitions.

References: [polling and coordinators](https://developers.home-assistant.io/docs/integration_fetching_data/), [config flows](https://developers.home-assistant.io/docs/config_entries_config_flow_handler/), and [translations](https://developers.home-assistant.io/docs/internationalization/core/).
