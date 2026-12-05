"""Exploratory rerun of the fresh B replication with 10-minute Markov calibration.

Both Markov models are refit on only the last `markov.calibration_windows`
benign calibration windows; the enhanced MLP is retrained on the same A rows
with the same settings, and the baseline is reused unchanged.

Run from markov-nids with: ../.venv/bin/python -m experiments.analyze_markov_context
The B captures were already inspected, so these results are exploratory only.
"""
import csv
import json
from pathlib import Path

import yaml

from models.data import sha256
from models.train import train
from markov.pipeline import augment_csv, train_csv
from experiments.run_fewshot import run

FRESH = Path('experiments/plans/fresh-b-replication-001')
PRIMARY = Path('experiments/results/fresh-b-replication-001/metrics.csv')


def main():
    plan_dir = Path('experiments/plans/markov-context-10min-001')
    plan = json.loads((plan_dir/'plan.json').read_text())
    config = plan_dir/'config.yaml'
    assert sha256(config) == plan['config_sha256']
    assert sha256(plan['base_plan']) == plan['base_plan_sha256']
    assert yaml.safe_load(config.read_text())['markov']['calibration_windows'] == 60
    frozen = json.loads((FRESH/'plan.json').read_text())['fixed_artifact_sha256']
    protected = {**frozen, **plan['fixed_artifact_sha256']}
    for name, digest in protected.items():
        assert sha256(name) == digest, name
    output = Path('experiments/results/markov-context-10min-exploratory-001')
    output.mkdir(parents=True, exist_ok=False)
    markov = {network: output/f'{network[-1]}-markov-10min.json' for network in ('network_a', 'network_b')}
    for network, path in markov.items():
        train_csv(plan['calibration_manifests'][network], config, path)
    a_training = output/'a-training-augmented.json'
    augment_csv(plan['a_training_manifest'], markov['network_a'], a_training)
    enhanced = output/'a-enhanced-10min.joblib'
    train(a_training, config, 'enhanced', enhanced)
    manifests = []
    for planned in json.loads((FRESH/'plan.json').read_text())['sessions']:
        folder = Path('data')/planned['run_id']
        source = folder/'finalized/packet-dataset.json'
        status = json.loads((folder/'session-status.json').read_text())
        assert sha256(source) == status['dataset_manifest_sha256'], planned['run_id']
        augmented = output/(planned['run_id']+'-augmented.json')
        augment_csv(source, markov['network_b'], augmented)
        manifests.append(augmented)
    records = []
    for i, evaluation in enumerate(manifests[1:], 1):
        report = run('experiments/results/a-training-repair-001/a-repaired-baseline.joblib', enhanced,
                     manifests[0], evaluation, output/f'evaluation-{i:03d}', config)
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
    primary = {(r['evaluation'], r['fraction'], r['variant']): r for r in csv.DictReader(PRIMARY.open())}
    comparison = []
    for r in records:
        old = primary[(str(r['evaluation']), str(r['fraction']), r['variant'])]
        comparison.append(dict(evaluation=r['evaluation'], fraction=r['fraction'], variant=r['variant'],
                               f1_full=float(old['f1']), f1_10min=r['f1'],
                               precision_full=float(old['precision']), precision_10min=r['precision'],
                               recall_full=float(old['recall']), recall_10min=r['recall']))
    with (output/'comparison.csv').open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(comparison[0]))
        writer.writeheader()
        writer.writerows(comparison)
    for name, digest in protected.items():
        assert sha256(name) == digest, name
    transitions = {n: json.loads(p.read_text())['transition_count'] for n, p in markov.items()}
    print(json.dumps(dict(transitions=transitions, comparison=comparison), indent=2))


if __name__ == '__main__':
    main()
