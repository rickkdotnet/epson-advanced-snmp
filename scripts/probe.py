#!/usr/bin/env python3
"""Read one status sample; never print identities, job names, or raw frames."""
import argparse
import asyncio
import getpass
import json
from pathlib import Path
import sys
from types import ModuleType

# Import the protocol modules without loading the Home Assistant entrypoint.
package = ModuleType('_epson_probe')
package.__path__ = [str(Path(__file__).resolve().parents[1] / 'custom_components' / 'epson_advanced_snmp')]
sys.modules[package.__name__] = package
from _epson_probe.snmp import Client, SNMPError


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host')
    args = parser.parse_args()
    client = Client(args.host, getpass.getpass('SNMP community: '))
    try:
        from _epson_probe.telemetry import identify, poll
        identity = await identify(client)
        print(json.dumps(await poll(client, identity), sort_keys=True, indent=2))
    except SNMPError as exc:
        raise SystemExit(str(exc)) from None
    finally:
        await client.close()


if __name__ == '__main__':
    asyncio.run(main())
