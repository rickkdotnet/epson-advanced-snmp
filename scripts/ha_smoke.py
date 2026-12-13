"""Exercise live SNMP inside a disposable Home Assistant Core instance."""
import argparse
import asyncio
import getpass
from pathlib import Path
import sys
import tempfile

from homeassistant import block_async_io, bootstrap, loader

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

DOMAIN = 'epson_advanced_snmp'


async def run(host, community, config_dir, expect_cassette_2=False):
    sys.path.insert(0, config_dir)
    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    Path(config_dir, 'custom_components').symlink_to(
        Path(__file__).resolve().parents[1] / 'custom_components', target_is_directory=True,
    )
    try:
        assert await bootstrap.async_from_config_dict({'homeassistant': {'language': 'nl'}}, hass)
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
        sensors = [state for state in hass.states.async_all('sensor')]
        assert any(state.attributes.get('icon') == 'mdi:printer'
                   and 'printing' in state.attributes.get('options', []) for state in sensors)
        ink = [state for state in sensors if state.attributes.get('marker_type') == 'ink']
        assert len(ink) == 6 and all(state.attributes.get('icon') == 'mdi:water' for state in ink)
        print('Printer status and six ink sensors expose ha-printer-card discovery attributes')
        assert any('afdrukzijden_huidige_opdracht' in entity_id
                   or 'current_job_impressions' in entity_id
                   for entity_id in hass.states.async_entity_ids('sensor'))
        from homeassistant.helpers.aiohttp_client import async_get_clientsession
        from custom_components.epson_advanced_snmp.ipp import read_job
        assert 'job_impressions' in await read_job(async_get_clientsession(hass), host)
        print('Live IPPS Get-Jobs and job sensor registration passed')
        if expect_cassette_2:
            assert data['paper_out_input'] == 3
            errors = [hass.states.get(entity_id) for entity_id in hass.states.async_entity_ids('sensor')]
            assert any(state and state.attributes.get('messages') == ['Papier op in lade 2'] for state in errors)
            assert any(state and state.attributes.get('paper_out_message') == 'Papier op in lade 2'
                       for state in errors)
            print('Live error entity: Papier op in lade 2')
        print('Live Home Assistant:', data['status'], '| impressions:', data['pages'], '| maintenance raw:', data.get('maintenance'))
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        opts = await hass.config_entries.options.async_configure(
            flow['flow_id'], {'poll_seconds': 60, 'job_metadata': True},
        )
        assert opts['type'] == FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert entry.runtime_data.update_interval.total_seconds() == 60
        assert any('details_huidige_printopdracht' in entity_id
                   or 'current_print_job_details' in entity_id
                   for entity_id in hass.states.async_entity_ids('sensor'))
        assert await hass.config_entries.async_unload(entry.entry_id)
        print('Options reload (60 s) and unload passed')
    finally:
        await hass.async_stop(force=True)


async def run_disposable(host, community, expect_cassette_2):
    temporary = await asyncio.to_thread(tempfile.TemporaryDirectory, prefix='epson-ha-')
    try:
        await run(host, community, temporary.name, expect_cassette_2)
    finally:
        await asyncio.to_thread(temporary.cleanup)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('host')
    cli.add_argument('--expect-cassette-2', action='store_true')
    args = cli.parse_args()
    community = getpass.getpass('SNMP community: ')
    block_async_io.enable()
    asyncio.run(run_disposable(args.host, community, args.expect_cassette_2))
