import csv
import json
from unittest.mock import patch

import pytest
import yaml
from traffic.benign_generator import Client, WindowTrafficSchedule
from traffic.parameterize_profiles import ROOT, derive, apply_overrides


def test_sparse_mapping_and_mismatched_totals(tmp_path):
    path = tmp_path / 'windows.csv'
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['window_start', 'window_end', 'connection_attempt_count'])
        for i, count in enumerate([0, 0, 0, 0, 0, 6]):
            writer.writerow([i * 10, (i + 1) * 10, count])
    profile = dict(feature_totals={'connection_attempt_count': 6}, window_count=6,
                   capture_start=0, capture_end=60, aggregate_connection_rate_per_second=.1,
                   mean_syn_to_first_fin_or_rst_seconds=12, rejected_attempt_fraction=.05,
                   destination_port_distribution={'80': .4, '443': .4, '9999': .2})
    controls, details = derive(profile, path, [80, 443], 10)
    assert controls['num_clients'] * controls['connection_rate_per_second'] == .1
    assert controls['port_distribution'] == {80: .5, 443: .5}
    assert details['supported_port_probability_mass'] == pytest.approx(.8)
    assert controls['window_rate_multipliers']['quiet'] == 0
    assert controls['window_state_probabilities']['normal'] == 0
    assert details['expected_rate_multiplier'] == pytest.approx(1)
    profile['feature_totals']['connection_attempt_count'] = 7
    with pytest.raises(ValueError, match='does not match'):
        derive(profile, path, [80, 443], 10)


def test_zero_rate_waits_for_next_window_or_deadline():
    clock = [0.0]
    profile = dict(seed=1, connection_rate_per_second=10,
                   port_distribution={80: 1}, protocol_mix={'tcp': 1},
                   window_state_probabilities={'quiet': .5, 'busy': .5},
                   window_rate_multipliers={'quiet': 0, 'busy': 2},
                   window_port_pools={'quiet': [80], 'busy': [80]})
    schedule = WindowTrafficSchedule(profile, window_seconds=10, seed=1, start_timestamp=0)
    schedule._states_by_index = {0: 'quiet', 1: 'busy'}
    def sleep(seconds):
        clock[0] += seconds
    with patch('traffic.benign_generator.time.time', side_effect=lambda: clock[0]), \
         patch('traffic.benign_generator.time.monotonic', side_effect=lambda: clock[0]), \
         patch('traffic.benign_generator.time.sleep', side_effect=sleep):
        event = next(Client(profile, 0, stop_after=20, schedule=schedule).generator)
        assert 10 <= event['timestamp'] < 20
        assert event['traffic_state'] == 'busy'
        clock[0] = 0
        with pytest.raises(StopIteration):
            next(Client(profile, 0, stop_after=5, schedule=schedule).generator)
        assert clock[0] == 5


def test_saved_config_agrees_with_references():
    config = yaml.safe_load((ROOT / 'config.yaml').read_text())
    for network in ('network_a', 'network_b'):
        path = ROOT / 'data/reference' / network / 'profile.json'
        controls, details = derive(json.loads(path.read_text()), path.with_suffix('.windows.csv'),
                                   config['network']['server_ports'], config['capture']['window_seconds'])
        controls = apply_overrides(controls, config['reference'].get('generator_overrides', {}).get(network, {}))
        for key, value in controls.items():
            assert config['traffic']['profiles'][network][key] == value
        assert details['expected_rate_multiplier'] == pytest.approx(1)


def test_overrides_preserve_reference_characteristics():
    config = yaml.safe_load((ROOT / 'config.yaml').read_text())
    path = ROOT / 'data/reference/network_b/profile.json'
    controls, _ = derive(json.loads(path.read_text()), path.with_suffix('.windows.csv'),
                         config['network']['server_ports'], 10)
    effective = apply_overrides(controls, config['reference']['generator_overrides']['network_b'])
    assert effective['connection_rate_per_second'] == 1.0
    assert effective['window_state_probabilities'] == {'quiet': .25, 'normal': .5, 'busy': .25}
    assert effective['window_rate_multipliers'] == {'quiet': .2, 'normal': 1., 'busy': 1.8}
    for key in ('num_clients', 'port_distribution', 'avg_connection_duration_seconds',
                'rejection_probability', 'protocol_mix', 'window_port_pools'):
        assert effective[key] == controls[key]
    assert controls['connection_rate_per_second'] < .01
    with pytest.raises(ValueError, match='sum to one'):
        apply_overrides(controls, {'window_state_probabilities': {'quiet': .1, 'normal': .1, 'busy': .1}})
    with pytest.raises(ValueError, match='multiplier'):
        apply_overrides(controls, {'window_rate_multipliers': {'quiet': 2, 'normal': 2, 'busy': 2}})
