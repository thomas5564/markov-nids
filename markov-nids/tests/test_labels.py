import csv
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from features.labels import label_dataset, label_window
from models.data import read_dataset, sha256
from models.mlp import FEATURES
from traffic.run_experiment import run_scan, scan_command
import yaml

CONFIG = Path(__file__).resolve().parents[1] / 'config.yaml'


def fixture(tmp_path, role='training', scan=True):
    pcap = tmp_path / 'capture.pcap'
    pcap.write_bytes(b'synthetic capture identity')
    windows = tmp_path / 'windows.csv'
    with windows.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['window_start', 'window_end', *FEATURES])
        for i in range(4):
            writer.writerow([i*10, (i+1)*10, 1, 1, 1, 0])
    metadata = dict(kind='lab_scan', scan_id='scan1', run_id='capture1', network='network_a',
                    IS_SCAN=1, status='completed', returncode=0, start_timestamp=10,
                    end_timestamp=20, config_sha256=sha256(CONFIG))
    scan_path = tmp_path / 'scan.json'
    scan_path.write_text(json.dumps(metadata))
    session = dict(network='network_a', role=role, run_id='capture1', controlled_lab_capture=True,
                   capture_start=0, capture_end=40, pcap='capture.pcap', pcap_sha256=sha256(pcap),
                   scan_metadata=['scan.json'] if scan else [], benign_only=not scan)
    session_path = tmp_path / 'session.json'
    session_path.write_text(json.dumps(session))
    return windows, session_path, scan_path


def change(path, **updates):
    value = json.loads(path.read_text())
    value.update(updates)
    path.write_text(json.dumps(value))


def test_half_open_boundaries():
    assert label_window(0, 10, [(10, 20)]) == 0
    assert label_window(10, 20, [(10, 20)]) == 1
    assert label_window(20, 30, [(10, 20)]) == 0
    assert label_window(0, 10, [(9, 11)]) == 1
    assert label_window(10, 20, [(9, 11)]) == 1


def test_labeled_dataset_matches_classifier_contract(tmp_path):
    windows, session, _ = fixture(tmp_path)
    output = tmp_path / 'labeled.json'
    result = label_dataset(windows, session, output, CONFIG)
    x, y, manifest, _ = read_dataset(output, 'network_a', 'training', FEATURES)
    assert x.shape == (4, 4)
    assert y.tolist() == [0, 1, 0, 0]
    assert result == manifest
    assert manifest['source_windows_sha256'] == sha256(windows)
    with pytest.raises(FileExistsError):
        label_dataset(windows, session, output, CONFIG)


def test_benign_calibration(tmp_path):
    windows, session, _ = fixture(tmp_path, role='calibration', scan=False)
    output = tmp_path / 'out.json'
    label_dataset(windows, session, output, CONFIG)
    assert not read_dataset(output, 'network_a', 'calibration', FEATURES)[1].any()
    from markov.pipeline import train_csv
    assert train_csv(output, CONFIG, tmp_path / 'model.json')['transition_count'] == 3


@pytest.mark.parametrize('updates', [dict(status='failed'), dict(returncode=1), dict(network='network_b'),
                                    dict(run_id='other'), dict(end_timestamp=100), dict(config_sha256='bad')])
def test_reject_invalid_scan_metadata(tmp_path, updates):
    windows, session, scan = fixture(tmp_path)
    change(scan, **updates)
    with pytest.raises(ValueError):
        label_dataset(windows, session, tmp_path / 'out.json', CONFIG)


def test_calibration_cannot_contain_scan(tmp_path):
    windows, session, _ = fixture(tmp_path, role='calibration')
    with pytest.raises(ValueError):
        label_dataset(windows, session, tmp_path / 'out.json', CONFIG)


def test_partial_edges_are_excluded_and_scan_needs_padding(tmp_path):
    windows, session, scan = fixture(tmp_path)
    change(session, capture_start=1, capture_end=39)
    out = tmp_path / 'out.json'
    result = label_dataset(windows, session, out, CONFIG)
    assert result['partial_edge_windows_dropped'] == 2
    assert result['rows'] == 2
    change(scan, start_timestamp=9)
    with pytest.raises(ValueError, match='padding'):
        label_dataset(windows, session, tmp_path / 'bad.json', CONFIG)


def test_no_scans_requires_explicit_benign_declaration(tmp_path):
    windows, session, _ = fixture(tmp_path, scan=False)
    change(session, benign_only=False)
    with pytest.raises(ValueError, match='benign_only'):
        label_dataset(windows, session, tmp_path / 'out.json', CONFIG)


def test_scan_runner_records_command_and_preserves_existing_output(tmp_path):
    import subprocess
    out = tmp_path / 'scan.json'
    with patch('traffic.run_experiment.subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'ok', '')) as execute:
        a = run_scan('network_a', 'capture1', out, CONFIG)
        b = run_scan('network_b', 'capture2', tmp_path / 'b.json', CONFIG)
        assert a['command'] == b['command']
        assert a['status'] == 'completed'
        assert a['end_timestamp'] >= a['start_timestamp']
        with pytest.raises(FileExistsError):
            run_scan('network_a', 'capture1', out, CONFIG)
        assert execute.call_count == 2


def test_runner_keeps_failure_metadata(tmp_path):
    import subprocess
    out = tmp_path / 'failed.json'
    with patch('traffic.run_experiment.subprocess.run', side_effect=subprocess.TimeoutExpired('nmap', 1)):
        with pytest.raises(subprocess.TimeoutExpired):
            run_scan('network_a', 'capture1', out, CONFIG)
    assert json.loads(out.read_text())['status'] == 'failed'


def test_runner_rejects_external_targets():
    config = yaml.safe_load(CONFIG.read_text())
    config['network']['server_addresses'] = ['8.8.8.8/24']
    with pytest.raises(ValueError, match='protected-subnet'):
        scan_command(config)


def test_low_intensity_is_separate_fixed_profile(tmp_path):
    import subprocess
    config = yaml.safe_load(CONFIG.read_text())
    broad = scan_command(config)
    low = scan_command(config, 'low_intensity')
    assert broad[broad.index('-p')+1] == '1-1024,8080'
    assert low[low.index('-p')+1] == '21-25,80,443,8080'
    assert low[low.index('--scan-delay')+1] == '3000ms'
    assert broad[-3:] == low[-3:]
    with patch('traffic.run_experiment.subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'ok', '')) as execute:
        a = run_scan('network_a', 'followup-a', tmp_path / 'a.json', CONFIG, profile='low_intensity')
        b = run_scan('network_b', 'followup-b', tmp_path / 'b.json', CONFIG, profile='low_intensity')
        assert a['command'] == b['command']
        assert a['scan_profile'] == b['scan_profile'] == 'low_intensity'
        assert execute.call_args.kwargs['timeout'] == 300
    with pytest.raises(ValueError, match='Unknown scan profile'):
        scan_command(config, 'undefined')
