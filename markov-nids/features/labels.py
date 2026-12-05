"""Label controlled lab capture windows using explicit scan intervals."""
import argparse
import csv
import json
import math
from pathlib import Path

import yaml
from models.data import sha256
from models.mlp import FEATURES
from traffic.benign_generator import DEFAULT_CONFIG


def interval(start, end):
    start, end = float(start), float(end)
    if not math.isfinite(start) or not math.isfinite(end) or end <= start:
        raise ValueError('Intervals must have finite timestamps and positive duration')
    return start, end


def label_window(start, end, scans):
    start, end = interval(start, end)
    # Half-open intervals: touching at an endpoint is not overlap.
    return int(any(start < scan_end and end > scan_start for scan_start, scan_end in scans))


def label_dataset(windows, session_path, output, config_path=DEFAULT_CONFIG):
    windows, session_path, output = Path(windows).resolve(), Path(session_path).resolve(), Path(output).resolve()
    target_csv = output.with_suffix('.csv')
    if output.suffix != '.json':
        raise ValueError('Output must be a new .json dataset manifest')
    if output.exists() or target_csv.exists():
        raise FileExistsError('Output already exists')
    config = yaml.safe_load(Path(config_path).read_text())
    width = config['capture']['window_seconds']
    session = json.loads(session_path.read_text())
    network, role, run_id = session['network'], session['role'], session['run_id']
    valid = {'network_a': {'calibration', 'training'}, 'network_b': {'calibration', 'adaptation', 'evaluation'}}
    if network not in valid or role not in valid[network] or not isinstance(run_id, str) or not run_id.strip():
        raise ValueError('Invalid network, role, or capture run ID')
    if session.get('controlled_lab_capture') is not True or not isinstance(session.get('scan_metadata'), list):
        raise ValueError('Declare a controlled lab capture and complete scan_metadata list')
    start, end = interval(session['capture_start'], session['capture_end'])
    pcap = session_path.parent / session['pcap']
    if sha256(pcap) != session['pcap_sha256']:
        raise ValueError('Capture SHA-256 mismatch')
    if not session['scan_metadata'] and session.get('benign_only') is not True:
        raise ValueError('No-scan captures require an explicit benign_only declaration')
    if session['scan_metadata'] and (role == 'calibration' or session.get('benign_only') is True):
        raise ValueError('Calibration/benign captures cannot contain scans')
    scans, provenance, ids = [], [], set()
    for name in session['scan_metadata']:
        path = session_path.parent / name
        scan = json.loads(path.read_text())
        if scan.get('kind') != 'lab_scan' or scan.get('status') != 'completed' or scan.get('returncode') != 0 or scan.get('IS_SCAN') != 1:
            raise ValueError('Scan metadata must describe a completed successful lab scan')
        if scan.get('network') != network or scan.get('run_id') != run_id or scan.get('config_sha256') != sha256(config_path):
            raise ValueError('Scan and capture/config provenance mismatch')
        if scan.get('scan_id') in ids or not scan.get('scan_id'):
            raise ValueError('Duplicate/missing scan ID')
        ids.add(scan['scan_id'])
        a, b = interval(scan['start_timestamp'], scan['end_timestamp'])
        if a < start or b > end:
            raise ValueError('Capture must contain complete scan intervals')
        scans.append((a, b))
        provenance.append(dict(path=str(path.resolve()), sha256=sha256(path)))
    with windows.open(newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if not {'window_start', 'window_end', *FEATURES} <= set(fields) or {'IS_SCAN', 'run_id', 'markov_abnormality'} & set(fields):
            raise ValueError('Expected raw unlabeled window CSV')
        rows = list(reader)
    kept, dropped, previous = [], 0, None
    for row in rows:
        a, b = interval(row['window_start'], row['window_end'])
        if width != 10 or b-a != width or a % width != 0 or (previous is not None and a != previous):
            raise ValueError('Windows must be aligned, ordered and continuous 10-second intervals')
        previous = b
        for key in FEATURES:
            value = float(row[key])
            if not math.isfinite(value) or value < 0 or not value.is_integer():
                raise ValueError('Features must be finite nonnegative integer counts')
        if b <= start or a >= end:
            raise ValueError('Feature CSV includes windows outside capture interval')
        if a < start or b > end:
            dropped += 1
            continue
        kept.append({**row, 'IS_SCAN': label_window(a, b, scans), 'run_id': run_id})
    if not kept:
        raise ValueError('Capture has no fully observed windows')
    if math.floor(start/width)*width != float(rows[0]['window_start']) or math.ceil(end/width)*width != float(rows[-1]['window_end']):
        raise ValueError('CSV does not cover declared capture interval')
    for a, b in scans:
        if a < float(kept[0]['window_start']) or b > float(kept[-1]['window_end']):
            raise ValueError('Scan overlaps excluded partial edge windows; use more capture padding')
    output.parent.mkdir(parents=True, exist_ok=True)
    with target_csv.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=[*fields, 'IS_SCAN', 'run_id'])
        writer.writeheader()
        writer.writerows(kept)
    manifest = dict(network=network, role=role, run_ids=[run_id], csv=target_csv.name,
                    sha256=sha256(target_csv), source_windows=str(windows), source_windows_sha256=sha256(windows),
                    session=str(session_path), session_sha256=sha256(session_path),
                    pcap=str(pcap.resolve()), pcap_sha256=session['pcap_sha256'], scan_metadata=provenance,
                    config_sha256=sha256(config_path), label_policy='half-open scan interval overlap',
                    partial_edge_windows_dropped=dropped, rows=len(kept),
                    positive_windows=sum(row['IS_SCAN'] for row in kept))
    output.write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--windows', required=True)
    parser.add_argument('--session', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--config', default=DEFAULT_CONFIG)
    args = parser.parse_args()
    result = label_dataset(args.windows, args.session, args.output, args.config)
    print(f"Saved {args.output}: {result['rows']} windows, {result['positive_windows']} scan windows")


if __name__ == '__main__':
    main()
