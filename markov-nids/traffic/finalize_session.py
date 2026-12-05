"""Finalize an already completed VM capture; never launch traffic or scans."""
import argparse
import json
from pathlib import Path

from scapy.utils import PcapReader
import yaml

from features.labels import label_dataset
from models.data import sha256
from traffic.capture_config import load_capture_settings
from traffic.extract_pcap import extract_pcap
from traffic.order_pcap import sort_pcap


def finalize(session_dir, result_dir=None, record=None):
    session_dir = Path(session_dir).resolve()
    result_dir = Path(result_dir).resolve() if result_dir else session_dir/'finalized'
    if record is None:
        record = json.loads((session_dir/'session-status.json').read_text())
    if not record.get('clock_stability_checked') or record['status'] not in ('captured', 'failed', 'completed'):
        raise ValueError('Capture completion and successful clock monitoring are required')
    config = session_dir/'config.yaml'
    if sha256(config) != record['config_sha256']:
        raise ValueError('Acquisition config changed')
    settings = yaml.safe_load(config.read_text())['collection']
    label_policy = settings.get('label_policy', 'process_overlap')
    if label_policy not in ('process_overlap','scan_syn'):
        raise ValueError('Unknown collection label policy')
    samples = [json.loads(line) for line in (session_dir/'clock.jsonl').read_text().splitlines() if line.strip()]
    if len(samples) < 2 or any(abs(s['error_seconds']) > settings['max_clock_error_seconds'] for s in samples):
        raise ValueError('Clock record is missing or exceeds acquisition tolerance')
    benign = json.loads((session_dir/'benign.json').read_text())
    if benign['network'] != record['network'] or benign.get('config_sha256') != record['config_sha256']:
        raise ValueError('Benign acquisition metadata mismatch')
    count = len(record['scan_offsets_seconds'])
    for index in range(count):
        scan = json.loads((session_dir/f'scan-{index+1}.json').read_text())
        if scan['status'] != 'completed' or scan['returncode'] != 0 or scan['run_id'] != record['run_id'] or scan['network'] != record['network'] or scan['config_sha256'] != record['config_sha256']:
            raise ValueError('Scan acquisition metadata mismatch')
    result_dir.mkdir(parents=True, exist_ok=False)
    source = session_dir/'capture.pcap'
    ordered = result_dir/'capture.sorted.pcap'
    # Defaults support frozen acquisition configs written before sorting was added.
    audit = sort_pcap(source, ordered, settings.get('sorting_chunk_packets', 10000), settings.get('sorting_merge_fan_in', 32))
    audit.update(original_pcap_sha256=sha256(source), sorted_pcap_sha256=sha256(ordered))
    (result_dir/'ordering.json').write_text(json.dumps(audit, indent=2)+'\n')
    spec = load_capture_settings(config)
    with (result_dir/'windows.csv').open('w', newline='') as output:
        extract_pcap(ordered, output, spec['window_seconds'], spec['flow_timeout_seconds'], spec['target_subnet'])
    first = last = None
    with PcapReader(str(ordered)) as reader:
        for packet in reader:
            timestamp = float(packet.time)
            first = timestamp if first is None else first
            last = timestamp
    import os
    session = dict(network=record['network'], role=record['role'], run_id=record['run_id'], controlled_lab_capture=True,
                   capture_start=first, capture_end=last+0.000001, pcap='capture.sorted.pcap', pcap_sha256=sha256(ordered),
                   benign_only=record['role']=='calibration',
                   scan_metadata=[os.path.relpath(session_dir/f'scan-{i+1}.json', result_dir) for i in range(count)])
    (result_dir/'capture-session.json').write_text(json.dumps(session, indent=2)+'\n')
    manifest = label_dataset(result_dir/'windows.csv', result_dir/'capture-session.json', result_dir/'dataset.json', config)
    manifest.update(original_pcap=str(source), original_pcap_sha256=audit['original_pcap_sha256'],
                    ordering_audit_sha256=sha256(result_dir/'ordering.json'),
                    acquisition_clock_sha256=sha256(session_dir/'clock.jsonl'))
    (result_dir/'dataset.json').write_text(json.dumps(manifest, indent=2)+'\n')
    dataset = result_dir/'dataset.json'
    if label_policy == 'scan_syn' and record['role'] != 'calibration':
        from features.scan_packets import reconstruct
        dataset = result_dir/'packet-dataset.json'
        reconstruct(session_dir, dataset, config, network=record['network'],
                    role=record['role'], source_manifest=result_dir/'dataset.json')
    # Do not rewrite failed acquisition status; record recovery in a new artifact.
    (result_dir/'finalization.json').write_text(json.dumps(dict(status='completed',
        run_id=record['run_id'], dataset_manifest=str(dataset),
        dataset_sha256=sha256(dataset), ordering=audit), indent=2)+'\n')
    return dataset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', required=True)
    parser.add_argument('--output', help='New result directory; defaults to SESSION/finalized')
    args = parser.parse_args()
    print(f'Saved dataset: {finalize(args.session, args.output)}', flush=True)


if __name__ == '__main__':
    main()
