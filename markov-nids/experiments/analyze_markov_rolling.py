"""Exploratory rerun of the fresh B replication with a rolling 10-minute Markov sum.

The fixed benign-calibrated A and B Markov models are reused unchanged. The
enhanced feature becomes A_t = SUM of the last `markov.score_history_windows`
window scores m_i = -ln P(s_i | s_{i-1}), current window included; the first
window of each run contributes the ln 81 initialization value. The enhanced MLP
is retrained on the same A rows; the baseline is reused unchanged.

Run from markov-nids with: ../.venv/bin/python -m experiments.analyze_markov_rolling
(defaults to the 10-minute plan; pass --plan and --output for other histories).
The B captures were already inspected, so these results are exploratory only.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import yaml
from sklearn.metrics import roc_auc_score

from models.data import sha256
from models.train import train
from markov.pipeline import augment_csv, load_model, load_windows, scores_for
from experiments.run_fewshot import run

FRESH = Path('experiments/plans/fresh-b-replication-001')
PRIMARY = Path('experiments/results/fresh-b-replication-001/metrics.csv')
BASELINE = 'experiments/results/a-training-repair-001/a-repaired-baseline.joblib'


def write_csv(path, records):
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def scan_blocks(labels):
    """Return (start, end) index pairs of contiguous scan windows."""
    blocks, start = [], None
    for i, label in enumerate([*labels, 0]):
        if label and start is None:
            start = i
        elif not label and start is not None:
            blocks.append((start, i - 1))
            start = None
    return blocks


def dilution(run_id, source, model, history):
    sequences, _, _, y, _, _ = load_windows(source, 'network_b', 'evaluation', 10)
    assert len(sequences) == 1, run_id
    y = np.asarray(y)
    benign = y == 0
    records = []
    for name, h in (('latest_transition', None), ('rolling_sum', history)):
        feature = np.asarray(scores_for(sequences, model, h))
        blocks = scan_blocks(y.tolist())
        # Rise of the feature across each scan: value at the scan's last window
        # minus the value just before it started, in benign standard deviations.
        rises = [feature[end] - feature[start - 1] for start, end in blocks if start > 0]
        spread = feature[benign].std()
        early, late = benign & (np.arange(len(y)) < history), benign & (np.arange(len(y)) >= history)
        records.append(dict(
            capture=run_id, feature=name, windows=len(y), scan_windows=int(y.sum()), scans=len(blocks),
            mean_scan=feature[~benign].mean(), mean_benign=feature[benign].mean(), std_benign=spread,
            auc=roc_auc_score(y, feature),
            mean_rise_across_scan=float(np.mean(rises)), mean_rise_in_benign_std=float(np.mean(rises) / spread),
            mean_benign_first_60=feature[early].mean() if early.any() else '',
            mean_benign_after_60=feature[late].mean() if late.any() else '',
            benign_corr_with_position=float(np.corrcoef(np.flatnonzero(benign), feature[benign])[0, 1])))
    return records


def main(plan_dir, output):
    plan_dir, output = Path(plan_dir), Path(output)
    plan = json.loads((plan_dir/'plan.json').read_text())
    config = plan_dir/'config.yaml'
    assert sha256(config) == plan['config_sha256']
    assert sha256(plan['base_plan']) == plan['base_plan_sha256']
    history = yaml.safe_load(config.read_text())['markov']['score_history_windows']
    assert history == plan['score_history_windows']
    fresh = json.loads((FRESH/'plan.json').read_text())
    protected = {**fresh['fixed_artifact_sha256'], **plan['fixed_artifact_sha256']}
    for name, digest in protected.items():
        assert sha256(name) == digest, name
    output.mkdir(parents=True, exist_ok=False)
    markov = plan['markov_artifacts']
    a_training = output/'a-training-augmented.json'
    augment_csv(plan['a_training_manifest'], markov['network_a'], a_training, history=history)
    enhanced = output/'a-enhanced-rolling-sum.joblib'
    train(a_training, config, 'enhanced', enhanced)
    b_model, _, _ = load_model(markov['network_b'])
    manifests, dilution_records = [], []
    for planned in fresh['sessions']:
        folder = Path('data')/planned['run_id']
        source = folder/'finalized/packet-dataset.json'
        status = json.loads((folder/'session-status.json').read_text())
        assert sha256(source) == status['dataset_manifest_sha256'], planned['run_id']
        augmented = output/(planned['run_id']+'-augmented.json')
        augment_csv(source, markov['network_b'], augmented, history=history)
        manifests.append(augmented)
        if planned['role'] == 'evaluation':
            dilution_records.extend(dilution(planned['run_id'], source, b_model, history))
    records = []
    for i, evaluation in enumerate(manifests[1:], 1):
        report = run(BASELINE, enhanced, manifests[0], evaluation, output/f'evaluation-{i:03d}', config)
        for condition in report['results']:
            for variant, metrics in condition['models'].items():
                records.append(dict(evaluation=i, fraction=condition['fraction'],
                                    adaptation_rows=condition['rows'], variant=variant,
                                    f1=metrics['f1'], precision=metrics['precision'], recall=metrics['recall'],
                                    **metrics['confusion']))
    write_csv(output/'metrics.csv', records)
    primary = list(csv.DictReader(PRIMARY.open()))
    comparison = []
    for i in range(1, len(manifests)):
        def pick(rows, variant):
            return next(r for r in rows if int(r['evaluation']) == i and float(r['fraction']) == 0 and r['variant'] == variant)
        old_base, old_enh, new_base, new_enh = pick(primary, 'baseline'), pick(primary, 'enhanced'), pick(records, 'baseline'), pick(records, 'enhanced')
        for key in ('f1', 'precision', 'recall', 'TP', 'FP', 'TN', 'FN'):
            assert float(old_base[key]) == float(new_base[key]), ('baseline changed', i, key)
        for model, row in (('baseline', new_base), ('enhanced_latest_transition', old_enh), ('enhanced_rolling_sum', new_enh)):
            comparison.append(dict(evaluation=i, model=model, **{k: float(row[k]) if k in ('f1', 'precision', 'recall') else int(row[k])
                                                                for k in ('precision', 'recall', 'f1', 'TP', 'FP', 'TN', 'FN')}))
    write_csv(output/'comparison.csv', comparison)
    write_csv(output/'dilution.csv', dilution_records)
    for name, digest in protected.items():
        assert sha256(name) == digest, name
    print(json.dumps(dict(comparison=comparison, dilution=dilution_records), indent=2, default=float))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', dest='plan_dir', default='experiments/plans/markov-rolling-sum-10min-001')
    parser.add_argument('--output', default='experiments/results/markov-rolling-sum-10min-exploratory-001')
    main(**vars(parser.parse_args()))
