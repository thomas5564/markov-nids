"""Derive lab generator controls from validated reference summaries and windows."""
import csv
import hashlib
import json
import math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def derive(profile, windows, open_ports, window_seconds):
    """Preserve aggregate rate; condition successful ports on supported listeners."""
    totals = {name: 0 for name in profile['feature_totals']}
    with windows.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    previous = None
    for row in rows:
        start, end = float(row['window_start']), float(row['window_end'])
        if end - start != window_seconds or (previous is not None and start != previous):
            raise ValueError('Reference windows must be continuous and match capture duration')
        previous = end
        for name in totals:
            totals[name] += int(row[name])
    if len(rows) != profile['window_count'] or totals != profile['feature_totals']:
        raise ValueError('Reference CSV does not match profile totals')
    # Exclude partially observed edge windows when estimating variation.
    counts = sorted(int(r['connection_attempt_count']) for r in rows
                    if float(r['window_start']) >= profile['capture_start']
                    and float(r['window_end']) <= profile['capture_end'])
    if not counts or sum(counts) == 0:
        raise ValueError('Reference requires full windows containing attempts')
    low, high = counts[len(counts) // 3], counts[2 * len(counts) // 3]
    groups = {'quiet': [], 'normal': [], 'busy': []}
    for count in counts:
        groups['quiet' if count <= low else 'normal' if count <= high else 'busy'].append(count)
    mean = sum(counts) / len(counts)
    probabilities = {state: len(values) / len(counts) for state, values in groups.items()}
    multipliers = {state: (sum(values) / len(values) / mean if values else 0.0)
                   for state, values in groups.items()}
    supported = {int(port): weight for port, weight in profile['destination_port_distribution'].items()
                 if int(port) in open_ports and weight > 0}
    coverage = sum(supported.values())
    if not coverage:
        raise ValueError('No reference ports overlap lab listeners')
    duration = profile['mean_syn_to_first_fin_or_rst_seconds']
    if duration is None or duration <= 0:
        raise ValueError('Reference requires a positive observed mean duration')
    controls = dict(
        num_clients=1,
        connection_rate_per_second=profile['aggregate_connection_rate_per_second'],
        avg_connection_duration_seconds=duration,
        rejection_probability=profile['rejected_attempt_fraction'],
        window_state_probabilities=probabilities,
        window_rate_multipliers=multipliers,
        window_port_pools={state: sorted(supported) for state in groups},
        port_distribution={port: weight / coverage for port, weight in sorted(supported.items())},
        protocol_mix={'tcp': 1.0},
    )
    return controls, dict(full_windows=len(counts), thresholds=[low, high],
                         supported_port_probability_mass=coverage,
                         expected_rate_multiplier=sum(probabilities[s] * multipliers[s] for s in groups))



def apply_overrides(controls, overrides):
    """Apply declared design choices without changing measured reference inputs."""
    allowed = {'connection_rate_per_second', 'window_state_probabilities', 'window_rate_multipliers'}
    if set(overrides) - allowed:
        raise ValueError('Only rate and activity controls may be overridden')
    effective = {**controls, **overrides}
    rate = effective['connection_rate_per_second']
    probabilities = effective['window_state_probabilities']
    multipliers = effective['window_rate_multipliers']
    states = set(effective['window_port_pools'])
    if set(probabilities) != states or set(multipliers) != states:
        raise ValueError('Override states must match port-pool states')
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError('Overridden rate must be finite and positive')
    if any(not math.isfinite(v) or v < 0 for v in [*probabilities.values(), *multipliers.values()]):
        raise ValueError('Activity controls must be finite and nonnegative')
    if not math.isclose(sum(probabilities.values()), 1.0):
        raise ValueError('State probabilities must sum to one')
    if not math.isclose(sum(probabilities[s] * multipliers[s] for s in states), 1.0):
        raise ValueError('Weighted rate multiplier must equal one')
    return effective


def main():
    config_path = ROOT / 'config.yaml'
    original = config_path.read_text()
    config = yaml.safe_load(original)
    profiles = config['traffic']['profiles']
    report = {'method': 'reference-tertiles-with-declared-design-overrides-v2', 'networks': {}}
    overrides = config['reference'].get('generator_overrides', {})
    if set(overrides) - set(profiles):
        raise ValueError('Override names must match configured network profiles')
    for name in ('network_a', 'network_b'):
        path = ROOT / 'data/reference' / name / 'profile.json'
        windows = path.with_suffix('.windows.csv')
        profile = json.loads(path.read_text())
        if profile['network'] != name or profile['role'] != 'benign_reference_parameterization':
            raise ValueError('Expected network-specific benign reference profile')
        controls, details = derive(profile, windows, config['network']['server_ports'], config['capture']['window_seconds'])
        reference_controls = controls
        design_choices = overrides.get(name, {})
        controls = apply_overrides(reference_controls, design_choices)
        profiles[name].update(controls)
        report['networks'][name] = dict(profile_sha256=digest(path), windows_sha256=digest(windows),
                                      source_sha256=profile['source_sha256'], controls=controls,
                                      reference_controls=reference_controls, design_overrides=design_choices,
                                      effective_expected_attempts_per_second=controls['num_clients'] * controls['connection_rate_per_second'],
                                      **details)
    # Preserve unrelated configuration and its existing comments.
    start = original.index('  profiles:\n', original.index('traffic:\n'))
    end = original.index('\n# Shared classifier settings:', start)
    replacement = yaml.safe_dump({'profiles': profiles}, sort_keys=False)
    replacement = ''.join('  ' + line if line.strip() else line for line in replacement.splitlines(keepends=True))
    updated = original[:start] + replacement + original[end:]
    report['config_sha256'] = hashlib.sha256(updated.encode()).hexdigest()
    config_path.write_text(updated)
    report_path = ROOT / 'data/reference/parameterization.json'
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(f'Updated {config_path}; provenance: {report_path}')


if __name__ == '__main__':
    main()
