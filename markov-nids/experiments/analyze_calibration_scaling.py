"""Exploratory four-way comparison: A-fixed scaling versus calibration scaling.

Both new models standardize the four counts as (raw - mean) / sd, using the
benign calibration capture of the network each window comes from. The Markov
feature and every training setting are unchanged; the A-fixed rows are read
from the frozen fresh-b-replication-001 results.

Run from markov-nids with: ../.venv/bin/python -m experiments.analyze_calibration_scaling
The B captures were already inspected, so these results are exploratory only.
"""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path

import joblib
import numpy as np
import yaml

from evaluation.metrics import classification_metrics
from experiments.run_fewshot import disjoint, load_partition
from markov.pipeline import load_model
from models.calibration_scaling import CalibratedMLP, CalibrationScaler
from models.data import sha256, training_data, window_starts
from models.finetune import finetune, select_rows

PLAN = Path('experiments/plans/calibration-scaling-001')
OUTPUT = Path('experiments/results/calibration-scaling-exploratory-001')
FRESH = Path('experiments/results/fresh-b-replication-001')
A_RAW = 'experiments/results/a-training-repair-001/a-training-packet-labels.json'
A_AUGMENTED = 'experiments/results/a-training-repair-001/a-training-packet-labels-augmented.json'


def confusion(y, pred):
    return {k: int(m.sum()) for k, m in dict(TP=(y == 1) & (pred == 1), FP=(y == 0) & (pred == 1),
                                             TN=(y == 0) & (pred == 0), FN=(y == 1) & (pred == 0)).items()}


def write_csv(path, records):
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main(plan_dir=PLAN, output=OUTPUT):
    plan_dir, output = Path(plan_dir), Path(output)
    plan = json.loads((plan_dir/'plan.json').read_text())
    config_path = plan_dir/'config.yaml'
    assert sha256(config_path) == plan['config_sha256']
    for name, digest in plan['fixed_artifact_sha256'].items():
        assert sha256(name) == digest, name
    config = yaml.safe_load(config_path.read_text())
    spec, settings = config['calibration_scaling'], config['classifier']
    assert spec['enabled']
    # Calibration statistics are fixed here, before any training or evaluation data is loaded.
    scalers = {network: CalibrationScaler.fit(spec[network], network, spec.get('sd_floor'))
               for network in ('network_a', 'network_b')}
    checks = []

    def separate(network, manifest, label):
        disjoint(manifest, scalers[network].manifest)
        checks.append(dict(calibration=network, data=label, run_ids=manifest['run_ids'], disjoint=True))

    def same_calibration(network, augmented_manifest):
        _, artifact, _ = load_model(Path(augmented_manifest['markov_artifact']))
        cal = scalers[network].manifest
        assert artifact['calibration']['sha256'] == cal['sha256'] and artifact['calibration']['run_ids'] == cal['run_ids'], network
        assert artifact['calibration_manifest_sha256'] == sha256(spec[network]), network
        checks.append(dict(calibration=network, data='markov_model', run_ids=cal['run_ids'], same_capture_as_scaler=True))

    # Markov-augmented inputs default to the primary H = 1 data; other plans may
    # point at previously augmented rolling-history data.
    a_augmented = plan.get('a_augmented', A_AUGMENTED)
    b_augmented = Path(plan.get('b_augmented_dir', FRESH))
    a_fixed_metrics = Path(plan.get('a_fixed_metrics', FRESH/'metrics.csv'))

    # A training rows: identical counts and labels for both variants.
    bx, by, bmanifest = training_data(A_RAW, 'baseline')
    ex, ey, emanifest = training_data(a_augmented, 'enhanced')
    np.testing.assert_array_equal(bx, ex[:, :4])
    np.testing.assert_array_equal(by, ey)
    separate('network_a', bmanifest, 'a_training')
    same_calibration('network_a', emanifest)
    train_x = scalers['network_a'].transform(ex)

    sessions = [b_augmented/f'{run}-augmented.json' for run in plan['b_sessions']]
    ax, ay, adaptation, _ = load_partition(sessions[0], 'adaptation')
    separate('network_b', adaptation, 'b_adaptation')
    same_calibration('network_b', adaptation)
    ax = scalers['network_b'].transform(ax)
    evaluations = []
    for path in sessions[1:]:
        x, y, manifest, _ = load_partition(path, 'evaluation')
        separate('network_b', manifest, 'b_evaluation')
        same_calibration('network_b', manifest)
        disjoint(manifest, adaptation)
        evaluations.append((scalers['network_b'].transform(x), y, manifest))

    output.mkdir(parents=True, exist_ok=False)
    models = {}
    for variant, cols in (('baseline', slice(0, 4)), ('enhanced', slice(0, 5))):
        model = CalibratedMLP(variant, settings, spec.get('internal_scaler', True)).fit(train_x[:, cols], ey)
        models[variant] = (model, cols)
        metadata = dict(variant=variant, settings=settings, training_rows=len(ey),
                        internal_scaler=model.internal_scaler,
                        training_metrics=classification_metrics(ey, model.predict(train_x[:, cols])),
                        count_scaling={n: s.describe() for n, s in scalers.items()},
                        training_manifest_sha256=sha256(A_RAW if variant == 'baseline' else a_augmented))
        joblib.dump(dict(model=model, metadata=metadata), output/f'a-calibration-scaled-{variant}.joblib')
        (output/f'a-calibration-scaled-{variant}.json').write_text(json.dumps(metadata, indent=2) + '\n')

    fractions, seed = settings['adaptation_fractions'], settings['seed']
    finetuning = config['finetuning']
    multipliers = finetuning.get('multipliers', [settings['finetune_learning_rate_multiplier']])
    starts = window_starts(sessions[0].parent/adaptation['csv'])
    subsets = select_rows(ay, fractions, seed, strategy=finetuning['sampling'],
                          window_starts=starts, window_seconds=config['capture']['window_seconds'])
    records = []
    for i, (x, y, manifest) in enumerate(evaluations, 1):
        for multiplier in multipliers:
            for fraction, indices in subsets.items():
                if fraction > 0 and len(set(ay[indices].tolist())) < 2:
                    continue
                for variant, (model, cols) in models.items():
                    adapted, _ = finetune(model, ax[:, cols], ay, indices, epochs=settings['finetune_epochs'],
                                          learning_rate_multiplier=multiplier, seed=seed,
                                          exploratory=finetuning.get('exploratory', False))
                    probability = adapted.predict_proba(x[:, cols])
                    pred = adapted.predict(x[:, cols])
                    if fraction == 0 and multiplier == multipliers[0]:
                        np.savetxt(output/f'evaluation-{i:03d}-{variant}-predictions.csv', np.column_stack((y, probability, pred)),
                                   delimiter=',', header='IS_SCAN,scan_probability,prediction', comments='')
                    records.append(dict(evaluation=i, learning_rate_multiplier=multiplier, fraction=fraction,
                                        adaptation_rows=len(indices), variant=variant,
                                        **classification_metrics(y, pred), **confusion(y, pred)))
    write_csv(output/'metrics.csv', records)

    primary = list(csv.DictReader(a_fixed_metrics.open()))
    comparison = []
    for i in range(1, len(evaluations) + 1):
        for scaling, rows in (('A-fixed', primary), ('calibration', records)):
            for variant in ('baseline', 'enhanced'):
                row = next(r for r in rows if int(r['evaluation']) == i and float(r['fraction']) == 0 and r['variant'] == variant)
                comparison.append(dict(evaluation=i, scaling=scaling, variant=variant,
                                       **{k: float(row[k]) for k in ('precision', 'recall', 'f1')},
                                       **{k: int(row[k]) for k in ('TP', 'FP', 'TN', 'FN')}))
    write_csv(output/'comparison.csv', comparison)
    summary = dict(created_at_utc=datetime.now(timezone.utc).isoformat(), status='exploratory',
                   config_sha256=sha256(config_path), separation_checks=checks, sampling=finetuning['sampling'],
                   adaptation_subsets={str(f): dict(rows=len(i), scan=int(ay[i].sum()),
                                                    window_starts=[float(starts[j]) for j in i]) for f, i in subsets.items()}, count_scaling={n: s.describe() for n, s in scalers.items()},
                   a_training=[A_RAW, a_augmented], a_fixed_metrics=str(a_fixed_metrics), b_sessions=[str(p) for p in sessions],
                   note='B evaluation captures were already inspected; do not select settings from these scores.')
    (output/'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    for name, digest in plan['fixed_artifact_sha256'].items():
        assert sha256(name) == digest, name
    print(json.dumps(comparison, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', dest='plan_dir', default=str(PLAN))
    parser.add_argument('--output', default=str(OUTPUT))
    main(**vars(parser.parse_args()))
