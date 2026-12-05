"""Verify imported sessions and execute the frozen three-capture B replication.

Run from markov-nids with: ../.venv/bin/python -m experiments.analyze_fresh_b
Original downloaded files are never rewritten. Use a new output directory.
"""
import csv
import json
from pathlib import Path

from models.data import sha256
from markov.pipeline import augment_csv
from experiments.run_fewshot import run


def main():
    plan_dir = Path('experiments/plans/fresh-b-replication-001')
    plan = json.loads((plan_dir/'plan.json').read_text())
    config = plan_dir/'config.yaml'
    assert sha256(config) == plan['config_sha256']
    for name, digest in plan['fixed_artifact_sha256'].items():
        assert sha256(name) == digest, name
    output = Path('experiments/results/fresh-b-replication-001')
    output.mkdir(parents=True, exist_ok=False)
    audit = []
    manifests = []
    all_runs = set()
    capture_hashes = set()
    for planned in plan['sessions']:
        run_id = planned['run_id']
        folder = Path('data')/run_id
        final = folder/'finalized'
        source = final/'packet-dataset.json'
        status = json.loads((folder/'session-status.json').read_text())
        manifest = json.loads(source.read_text())
        assert status['status'] == 'completed', run_id
        assert status['clock_stability_checked']
        assert status['seed'] == planned['seed']
        assert status['scan_offsets_seconds'] == planned['scan_offsets_seconds']
        assert status['settings'] == planned['settings']
        assert manifest['role'] == planned['role']
        assert manifest['run_ids'] == [run_id]
        assert run_id not in all_runs
        all_runs.add(run_id)
        assert sha256(source) == status['dataset_manifest_sha256']
        assert sha256(folder/'config.yaml') == manifest['config_sha256'] == plan['config_sha256']
        checks = {'packet-dataset.csv': 'sha256', 'windows.csv': 'source_windows_sha256',
                  'capture-session.json': 'session_sha256', 'capture.sorted.pcap': 'pcap_sha256',
                  'packet-dataset-packet-audit.json': 'packet_label_audit_sha256',
                  'dataset.json': 'original_manifest_sha256'}
        for name, key in checks.items():
            assert sha256(final/name) == manifest[key], (run_id, name)
        assert sha256(folder/'capture.pcap') == manifest['original_pcap_sha256']
        assert sha256(folder/'clock.jsonl') == manifest['acquisition_clock_sha256']
        assert sha256(final/'ordering.json') == manifest['ordering_audit_sha256']
        assert manifest['original_pcap_sha256'] not in capture_hashes
        capture_hashes.add(manifest['original_pcap_sha256'])
        for entry in manifest['scan_metadata']:
            assert sha256(folder/Path(entry['path']).name) == entry['sha256']
        clock = [json.loads(line) for line in (folder/'clock.jsonl').read_text().splitlines()]
        drift = max(abs(row['error_seconds']) for row in clock)
        assert drift <= planned['settings']['max_clock_error_seconds']
        packet_audit = json.loads((final/'packet-dataset-packet-audit.json').read_text())
        scans = packet_audit['scans']
        assert len(scans) == len(planned['scan_offsets_seconds'])
        assert all(len(scan['flows']) == 24 for scan in scans)
        rows = list(csv.DictReader((final/'packet-dataset.csv').open()))
        assert len(rows) == manifest['rows']
        assert sum(int(r['IS_SCAN']) for r in rows) == manifest['positive_windows']
        assert manifest['partial_edge_windows_dropped'] == 2
        audit.append(dict(run_id=run_id, role=manifest['role'], rows=len(rows),
                          positives=manifest['positive_windows'], scans=len(scans),
                          max_clock_drift_seconds=drift, manifest_sha256=sha256(source),
                          config_sha256=manifest['config_sha256']))
        augmented = output/(run_id+'-augmented.json')
        augment_csv(source, 'models/artifacts/b-vm-markov-001.json', augmented)
        manifests.append(augmented)
    (output/'verification.json').write_text(json.dumps(audit, indent=2)+'\n')
    reports = []
    for i, evaluation in enumerate(manifests[1:], 1):
        report = run('experiments/results/a-training-repair-001/a-repaired-baseline.joblib',
                     'experiments/results/a-training-repair-001/a-repaired-enhanced.joblib',
                     manifests[0], evaluation, output/f'evaluation-{i:03d}', config)
        reports.append(report)
    records = []
    for i, report in enumerate(reports, 1):
        for condition in report['results']:
            for variant, metrics in condition['models'].items():
                records.append(dict(evaluation=i, fraction=condition['fraction'],
                                    adaptation_rows=condition['rows'], variant=variant,
                                    f1=metrics['f1'], precision=metrics['precision'], recall=metrics['recall'],
                                    **metrics['confusion']))
    with (output/'metrics.csv').open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    for name, digest in plan['fixed_artifact_sha256'].items():
        assert sha256(name) == digest
    print(json.dumps(dict(verification=audit, metrics=records), indent=2))


if __name__ == '__main__':
    main()
