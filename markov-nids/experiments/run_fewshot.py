"""Paired few-shot adaptation with frozen A scaling and a separate B holdout."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform

import joblib
import numpy as np
import sklearn
import yaml

from evaluation.metrics import classification_metrics
from markov.pipeline import verify_augmentation, load_model
from models.data import read_dataset, sha256
from models.finetune import finetune, select_rows
from models.mlp import feature_names
from traffic.benign_generator import DEFAULT_CONFIG


def disjoint(a, b):
    if set(a['run_ids']) & set(b['run_ids']) or a['sha256'] == b['sha256']:
        raise ValueError('Dataset partitions must use disjoint runs and different data')
    for key in ('pcap_sha256', 'source_windows_sha256'):
        if a.get(key) and a.get(key) == b.get(key):
            raise ValueError('Dataset partitions share source capture/windows')


def load_partition(path, role):
    x, y, manifest, _ = read_dataset(path, 'network_b', role, feature_names('enhanced'))
    verify_augmentation(path, x, manifest)
    artifact_path = Path(path).resolve().parent / manifest['markov_artifact']
    _, artifact, _ = load_model(artifact_path)
    disjoint(manifest, artifact['calibration'])
    return x, y, manifest, artifact


def run(baseline_path, enhanced_path, adaptation_path, evaluation_path, output, config_path=DEFAULT_CONFIG):
    config = yaml.safe_load(Path(config_path).read_text())
    settings = config['classifier']
    fractions = settings['adaptation_fractions']
    exploratory = config.get('finetuning', {}).get('exploratory', False)
    multiplier = settings['finetune_learning_rate_multiplier']
    if not math.isfinite(multiplier) or multiplier <= 0:
        raise ValueError('Fine-tuning multiplier must be positive and finite')
    if fractions != [0., .01, .05, .10, .25] or settings['finetune_epochs'] != 5 or (multiplier != .1 and not exploratory):
        raise ValueError('Configuration must match the predefined few-shot protocol')
    ax, ay, adaptation, acal = load_partition(adaptation_path, 'adaptation')
    ex, ey, evaluation, ecal = load_partition(evaluation_path, 'evaluation')
    disjoint(adaptation, evaluation)
    if acal != ecal:
        raise ValueError('Adaptation and evaluation must use the same fixed B calibration artifact')
    if set(ay.tolist()) != {0, 1} or set(ey.tolist()) != {0, 1}:
        raise ValueError('Full adaptation and evaluation pools must contain both classes')
    paths = {'baseline': Path(baseline_path), 'enhanced': Path(enhanced_path)}
    bundles = {name: joblib.load(path) for name, path in paths.items()}
    for name, bundle in bundles.items():
        model, meta = bundle['model'], bundle['metadata']
        if model.variant != name or tuple(model.features) != feature_names(name) or meta['training_dataset']['network'] != 'network_a' or meta['training_dataset']['role'] != 'training':
            raise ValueError('Expected original A-trained baseline/enhanced models')
        if getattr(model, 'adaptation', None) or meta.get('adaptation'):
            raise ValueError('Source must be an original A model, not previously fine-tuned')
        for dataset in (adaptation, evaluation, acal['calibration']):
            disjoint(meta['training_dataset'], dataset)
    a, b = bundles['baseline'], bundles['enhanced']
    same_manifest = a['metadata']['manifest_sha256'] == b['metadata']['manifest_sha256']
    augmented_source = b['metadata']['training_dataset'].get('source_manifest_sha256')
    same_source = augmented_source == a['metadata']['manifest_sha256']
    expected_settings = dict(settings)
    if exploratory:
        expected_settings['finetune_learning_rate_multiplier'] = a['model'].settings['finetune_learning_rate_multiplier']
    if (a['model'].settings != b['model'].settings or a['model'].settings != expected_settings
            or not (same_manifest or same_source)):
        raise ValueError('Model pair must have identical settings and A training rows')
    np.testing.assert_array_equal(a['model'].scaler.mean_, b['model'].scaler.mean_[:4])
    np.testing.assert_array_equal(a['model'].scaler.scale_, b['model'].scaler.scale_[:4])
    seed = settings['seed']
    sampling = config.get('finetuning', {}).get('sampling', 'random')
    subsets = select_rows(ay, fractions, seed, strategy=sampling)
    output = Path(output)
    if output.exists():
        raise FileExistsError('Use a new experiment output directory')
    protected = {str(path): sha256(path) for path in [*paths.values(), Path(adaptation_path), Path(evaluation_path)]}
    report = dict(schema_version=1, created_at_utc=datetime.now(timezone.utc).isoformat(), seed=seed,
                  config=config, config_sha256=sha256(config_path), source_hashes=protected,
                  adaptation_manifest=adaptation, evaluation_manifest=evaluation,
                  B_calibration_manifest=acal['calibration'],
                  versions=dict(python=platform.python_version(), numpy=np.__version__, sklearn=sklearn.__version__),
                  exploratory=exploratory, fine_tuning_learning_rate_multiplier=multiplier,
                  sampling_strategy=sampling,
                  sampling=('Seeded class-balanced nested prefixes without replacement; odd subsets have one extra benign row.'
                            if sampling=='balanced' else 'One label-independent seeded permutation; nested floor(fraction * N) prefixes. No class rebalancing.'),
                  note='Evaluation is for reporting all predefined conditions; do not select parameters against these scores.', results=[])
    output.mkdir(parents=True)
    for fraction, indices in subsets.items():
        record = dict(fraction=fraction, rows=len(indices), indices=indices.tolist(),
                      class_counts={str(c): int((ay[indices] == c).sum()) for c in (0, 1)}, models={})
        if fraction > 0 and not len(indices):
            record.update(status='skipped', reason='Nonzero fraction rounds to zero rows; collect a larger adaptation pool')
            report['results'].append(record)
            continue
        if fraction > 0 and sampling == 'balanced' and any(record['class_counts'][str(c)] == 0 for c in (0,1)):
            record.update(status='skipped', reason='Balanced adaptation requires at least one unique example per class; fraction selects fewer than two rows')
            report['results'].append(record)
            continue
        record['status'] = 'evaluated'
        for name, bundle in bundles.items():
            original = bundle['model']
            train_x, test_x = (ax[:, :4], ex[:, :4]) if name == 'baseline' else (ax, ex)
            adapted, losses = finetune(original, train_x, ay, indices, epochs=5, learning_rate_multiplier=multiplier, seed=seed, exploratory=exploratory)
            np.testing.assert_array_equal(original.scaler.mean_, adapted.scaler.mean_)
            np.testing.assert_array_equal(original.scaler.scale_, adapted.scaler.scale_)
            probability = adapted.predict_proba(test_x)
            pred = adapted.predict(test_x)
            metrics = classification_metrics(ey, pred)
            confusion = {key: int(mask.sum()) for key, mask in dict(TP=(ey==1)&(pred==1), FP=(ey==0)&(pred==1), TN=(ey==0)&(pred==0), FN=(ey==1)&(pred==0)).items()}
            stem = f'{int(fraction*100):02d}pct-{name}'
            metadata = dict(source_model_sha256=sha256(paths[name]), original_training=bundle['metadata'],
                            fraction=fraction, indices=indices.tolist(), losses=losses,
                            adaptation=adaptation, evaluation=evaluation,
                            epochs=0 if fraction == 0 else 5,
                            learning_rate=None if fraction == 0 else original.settings['learning_rate']*multiplier,
                            seed=seed, metrics=metrics, confusion=confusion)
            metadata['sampling_strategy'] = sampling
            artifact = output / (stem + '.joblib')
            joblib.dump(dict(model=adapted, metadata=metadata), artifact)
            (output / (stem + '.json')).write_text(json.dumps(metadata, indent=2) + '\n')
            np.savetxt(output / (stem + '-predictions.csv'), np.column_stack((ey, probability, pred)),
                       delimiter=',', header='IS_SCAN,scan_probability,prediction', comments='')
            record['models'][name] = dict(**metrics, confusion=confusion, losses=losses,
                                         artifact_sha256=sha256(artifact))
        report['results'].append(record)
    if any(sha256(Path(path)) != digest for path, digest in protected.items()):
        raise RuntimeError('Source model or partition changed during experiment')
    (output / 'summary.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('baseline', 'enhanced', 'adaptation', 'evaluation', 'output'):
        parser.add_argument('--' + option, required=True)
    parser.add_argument('--config', default=DEFAULT_CONFIG)
    args = parser.parse_args()
    report = run(args.baseline, args.enhanced, args.adaptation, args.evaluation, args.output, args.config)
    print(json.dumps(report['results'], indent=2))


if __name__ == '__main__':
    main()
