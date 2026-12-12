"""Exercise live SNMP inside a disposable Home Assistant Core instance."""
import argparse
import asyncio
import getpass
from pathlib import Path
import sys
import tempfile

from homeassistant import bootstrap, loader

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

DOMAIN = 'epson_advanced_snmp'


async def run(host, community, config_dir):
    sys.path.insert(0, config_dir)
    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    Path(config_dir, 'custom_components').symlink_to(
        Path(__file__).resolve().parents[1] / 'custom_components', target_is_directory=True,
    )
    try:
        assert await bootstrap.async_from_config_dict({}, hass)
        await hass.async_start()
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={'source': 'user'}, data={'host': host, 'community': community},
        )
        assert result['type'] == FlowResultType.CREATE_ENTRY, result.get('errors')
        entry = result['result']
        await hass.async_block_till_done()
        assert entry.runtime_data.update_interval.total_seconds() == 30
        data = entry.runtime_data.data
        assert isinstance(data['pages'], int), 'Printer-MIB impressions missing'
        assert all(isinstance(data[key], int) for key in ('black', 'photo_black', 'cyan', 'magenta', 'yellow', 'gray'))
        assert hass.states.async_entity_ids('sensor')
        print('Live Home Assistant:', data['status'], '| impressions:', data['pages'], '| maintenance raw:', data.get('maintenance'))
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        opts = await hass.config_entries.options.async_configure(flow['flow_id'], {'poll_seconds': 60})
        assert opts['type'] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert entry.runtime_data.update_interval.total_seconds() == 60
        assert await hass.config_entries.async_unload(entry.entry_id)
        print('Options reload (60 s) and unload passed')
    finally:
        await hass.async_stop(force=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('host')
    args = cli.parse_args()
    community = getpass.getpass('SNMP community: ')
    with tempfile.TemporaryDirectory(prefix='epson-ha-') as path:
        asyncio.run(run(args.host, community, path))
