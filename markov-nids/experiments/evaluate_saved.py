"""Evaluate pre-saved adaptation conditions without fitting or selecting models."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import platform

import joblib
import numpy as np
import sklearn

from evaluation.metrics import classification_metrics
from experiments.run_fewshot import disjoint, load_partition
from models.data import sha256
from models.finetune import select_rows


def evaluate(prepared, evaluation, output):
    prepared, evaluation, output = map(Path, (prepared, evaluation, output))
    if output.exists():
        raise FileExistsError('Use a new result directory')
    summary_path = prepared / 'summary.json'
    summary = json.loads(summary_path.read_text())
    ex, ey, em, ec = load_partition(evaluation, 'evaluation')
    records = summary['results']
    # Bind the adaptation pool to the actual saved augmentation, not a new pool.
    bundle = joblib.load(prepared / '00pct-enhanced.joblib')
    ap = Path(bundle['metadata']['adaptation_manifest'])
    if sha256(ap) != summary['adaptation_manifest_sha256']:
        raise ValueError('Prepared adaptation manifest changed')
    _, ay, am, ac = load_partition(ap, 'adaptation')
    if am != summary['adaptation_manifest'] or ac != summary['B_calibration'] or ac != ec:
        raise ValueError('Prepared models and evaluation must share fixed B calibration')
    disjoint(am, em)
    sampling = summary['config'].get('finetuning',{}).get('sampling','random')
    subsets = select_rows(ay, summary['config']['classifier']['adaptation_fractions'],
                          summary['config']['classifier']['seed'],
                          strategy=sampling)
    if [r['fraction'] for r in records] != list(subsets):
        raise ValueError('Prepared conditions differ from configured fractions')
    protected = {str(summary_path.resolve()): sha256(summary_path),
                 str(evaluation.resolve()): sha256(evaluation)}
    report = dict(schema_version=1, created_at_utc=datetime.now(timezone.utc).isoformat(),
                  evaluation_manifest=em, adaptation_manifest=am,
                  B_calibration=ec, config=summary['config'],
                  prepared_summary_sha256=sha256(summary_path),
                  versions=dict(python=platform.python_version(), numpy=np.__version__,
                                sklearn=sklearn.__version__),
                  note='Reporting all pre-saved conditions. No fitting, threshold tuning or model selection.',
                  results=[])
    predictions, table = [], []
    for record in records:
        fraction, idx = record['fraction'], subsets[record['fraction']]
        if record['indices'] != idx.tolist() or record['rows'] != len(idx):
            raise ValueError('Prepared subset changed')
        result = dict(fraction=fraction, rows=len(idx), class_counts=record['class_counts'], models={})
        if fraction and len(idx) < (2 if sampling=='balanced' else 1):
            if record['status'] not in ('skipped_zero_rows','skipped_too_small','skipped'):
                raise ValueError('Empty subset must be explicitly skipped')
            result.update(status='skipped', reason='Insufficient rows for configured sampling policy')
            report['results'].append(result)
            continue
        result['status'] = 'evaluated'
        baseline_training = None
        for variant in ('baseline', 'enhanced'):
            path = prepared / f'{int(fraction*100):02d}pct-{variant}.joblib'
            expected = record['models'][variant]['artifact_sha256']
            if sha256(path) != expected:
                raise ValueError('Saved adaptation artifact changed')
            protected[str(path.resolve())] = expected
            saved = joblib.load(path)
            model, meta = saved['model'], saved['metadata']
            if meta['evaluation'] is not None or meta['fraction'] != fraction or meta['indices'] != idx.tolist():
                raise ValueError('Expected pre-evaluation model with fixed adaptation membership')
            if meta['adaptation_manifest_sha256'] != sha256(ap):
                raise ValueError('Model uses another adaptation pool')
            source = Path(meta['source_model'])
            if sha256(source) != meta['source_model_sha256']:
                raise ValueError('Original A model changed')
            original = joblib.load(source)
            protected[str(source.resolve())] = sha256(source)
            if model.variant != variant or model.settings != summary['config']['classifier']:
                raise ValueError('Model settings do not match frozen protocol')
            training = original['metadata']['training_dataset']
            # Augmented and baseline manifest hashes differ legitimately. Compare
            # the enhanced source manifest binding to the baseline manifest.
            if variant == 'baseline':
                baseline_training = original['metadata']
            elif (training.get('source_manifest_sha256') != baseline_training['manifest_sha256']
                  or training['run_ids'] != baseline_training['training_dataset']['run_ids']):
                raise ValueError('Model pair must share the same underlying A training rows')
            for partition in (am, em, ac['calibration']):
                disjoint(training, partition)
            np.testing.assert_array_equal(model.scaler.mean_, original['model'].scaler.mean_)
            np.testing.assert_array_equal(model.scaler.scale_, original['model'].scaler.scale_)
            xx = ex[:, :4] if variant == 'baseline' else ex
            probability, pred = model.predict_proba(xx), model.predict(xx)
            metrics = classification_metrics(ey, pred)
            confusion = {key: int(mask.sum()) for key, mask in dict(
                TP=(ey == 1) & (pred == 1), FP=(ey == 0) & (pred == 1),
                TN=(ey == 0) & (pred == 0), FN=(ey == 1) & (pred == 0)).items()}
            result['models'][variant] = dict(**metrics, confusion=confusion,
                                             artifact_sha256=expected)
            stem = f'{int(fraction*100):02d}pct-{variant}'
            predictions.append((stem, probability, pred))
            table.append(dict(fraction=fraction, variant=variant, adaptation_rows=len(idx),
                              adaptation_positives=int(ay[idx].sum()), **metrics, **confusion))
        report['results'].append(result)
    if any(sha256(path) != digest for path, digest in protected.items()):
        raise RuntimeError('Source changed during evaluation')
    report['source_hashes'] = protected
    output.mkdir(parents=True)
    with (output / 'metrics.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    with (evaluation.parent / em['csv']).open(newline='') as stream:
        windows = list(csv.DictReader(stream))
    for stem, probability, pred in predictions:
        with (output / (stem + '-predictions.csv')).open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['window_start', 'window_end', 'IS_SCAN', 'scan_probability', 'prediction'])
            writer.writerows((r['window_start'], r['window_end'], int(y), float(p), int(c))
                             for r, y, p, c in zip(windows, ey, probability, pred))
    (output / 'summary.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', required=True)
    parser.add_argument('--evaluation', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.prepared, args.evaluation, args.output)['results'], indent=2))


if __name__ == '__main__':
    main()
