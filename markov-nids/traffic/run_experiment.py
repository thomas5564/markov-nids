"""Record a deterministic TCP connect scan against configured lab servers only."""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import time
import uuid

import yaml
from models.data import sha256
from traffic.benign_generator import DEFAULT_CONFIG


def scan_settings(config, profile):
    if profile == 'broad':
        return config['scan']
    if profile not in config.get('scan_profiles', {}):
        raise ValueError('Unknown scan profile')
    return config['scan_profiles'][profile]


def scan_command(config, profile='broad'):
    network, spec = config['network'], scan_settings(config, profile)
    subnet = ipaddress.ip_interface(network['gateway_protected_address']).network
    targets = [ipaddress.ip_interface(value).ip for value in network['server_addresses']]
    if not targets or subnet.version != 4 or not subnet.is_private or any(ip.version != 4 or not ip.is_private or ip not in subnet for ip in targets):
        raise ValueError('Scan targets must be configured private protected-subnet servers')
    ports = str(spec['ports'])
    if not re.fullmatch(r'\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*', ports):
        raise ValueError('Expected a numeric TCP port list/range')
    for part in ports.split(','):
        bounds = [int(v) for v in part.split('-')]
        if not all(1 <= v <= 65535 for v in bounds) or bounds[0] > bounds[-1]:
            raise ValueError('Invalid scan port range')
    delay, retries, timeout = spec['delay_milliseconds'], spec['max_retries'], spec['timeout_seconds']
    if not isinstance(delay, int) or delay < 1 or not isinstance(retries, int) or retries < 0 or not isinstance(timeout, (int, float)) or not 0 < timeout < float('inf'):
        raise ValueError('Invalid scan timing settings')
    # Sequential ports, one probe in flight, no DNS or host discovery.
    return ['nmap', '-sT', '-Pn', '-n', '-r', '--max-parallelism', '1',
            '--max-retries', str(retries), '--scan-delay', f'{delay}ms',
            '-p', ports, *map(str, targets)]


def run_scan(network, run_id, output, config_path=DEFAULT_CONFIG, *, profile='broad'):
    if network not in ('network_a', 'network_b') or not run_id.strip():
        raise ValueError('Specify a network and nonempty capture run ID')
    config = yaml.safe_load(Path(config_path).read_text())
    spec = scan_settings(config, profile)
    command = scan_command(config, profile)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    record = dict(schema_version=1, kind='lab_scan', scan_id=str(uuid.uuid4()),
                  run_id=run_id, network=network, IS_SCAN=1, status='running',
                  config_sha256=sha256(config_path), command=command,
                  scan_profile=profile, settings=spec, targets=command[command.index('-p')+2:],
                  start_timestamp=time.time(), end_timestamp=None)
    # Reserve the metadata path before sending any probes.
    with output.open('x') as stream:
        json.dump(record, stream, indent=2)
    print(f'Starting {profile} lab scan; metadata: {output}', flush=True)
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=spec['timeout_seconds'], check=False)
        record.update(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr,
                      status='completed' if result.returncode == 0 else 'failed')
    except BaseException as exc:
        record.update(status='failed', error=f'{type(exc).__name__}: {exc}')
        raise
    finally:
        record['end_timestamp'] = time.time()
        output.write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
    if record['status'] != 'completed':
        raise RuntimeError(f'Scan failed; inspect {output}')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--network', required=True, choices=['network_a', 'network_b'])
    parser.add_argument('--run-id', required=True, help='Stable ID of the containing capture')
    parser.add_argument('--output', required=True, help='New scan metadata JSON path')
    parser.add_argument('--config', default=DEFAULT_CONFIG)
    parser.add_argument('--scan-profile', default='broad', help='broad or a named profile declared in config')
    args = parser.parse_args()
    run_scan(args.network, args.run_id, args.output, args.config, profile=args.scan_profile)
    print(f'Saved scan metadata: {args.output}')


if __name__ == '__main__':
    main()
