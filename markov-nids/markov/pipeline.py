"""Manifest-based benign calibration and immutable CSV feature augmentation."""
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path

import yaml

from features.state_encoder import encode_state
from markov.model import MarkovModel
from models.data import read_dataset, sha256
from models.mlp import FEATURES, MARKOV_FEATURE


def load_windows(manifest_path, network, role, width):
    x, y, manifest, path = read_dataset(manifest_path, network, role, FEATURES)
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = list(reader)
    if not {'window_start', 'window_end'} <= set(fields):
        raise ValueError('Markov data requires window_start and window_end')
    sequences, seen, current, previous_end = [], set(), None, None
    for row, counts in zip(rows, x):
        run = row['run_id']
        start, end = float(row['window_start']), float(row['window_end'])
        if not all(math.isfinite(v) for v in (start, end)) or end - start != width or start % width != 0:
            raise ValueError('Windows must be finite, aligned, and have configured duration')
        if run != current:
            if run in seen:
                raise ValueError('Each run must occupy one contiguous CSV block')
            seen.add(run)
            sequences.append([])
            current, previous_end = run, None
        if previous_end is not None and start != previous_end:
            raise ValueError('Windows within each run must be ordered and contiguous')
        previous_end = end
        sequences[-1].append(encode_state([int(value) for value in counts]))
    return sequences, rows, fields, y, manifest, path


def settings(config_path):
    config = yaml.safe_load(Path(config_path).read_text())
    spec = dict(config['markov'])
    spec['window_seconds'] = config['capture']['window_seconds']
    if spec['first_window_policy'] != 'uniform' or not math.isfinite(spec['alpha']) or spec['alpha'] <= 0:
        raise ValueError('Expected positive finite alpha and uniform first-window policy')
    if spec['window_seconds'] != 10:
        raise ValueError('This experiment requires 10-second windows')
    limit = spec.get('calibration_windows')
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 2):
        raise ValueError('calibration_windows must be null or an integer of at least 2')
    return spec


def counts_matrix(model):
    return [[model.transition_counts.get(i, {}).get(j, 0) for j in range(81)] for i in range(81)]


def latest_windows(sequences, limit):
    """Keep only the most recent `limit` windows, preserving run boundaries."""
    if limit is None:
        return sequences
    if sum(len(sequence) for sequence in sequences) < limit:
        raise ValueError('Calibration has fewer windows than calibration_windows')
    kept = []
    for sequence in reversed(sequences):
        if limit <= 0:
            break
        kept.insert(0, sequence[-limit:])
        limit -= len(sequence)
    return kept


def calibrated_model(manifest_path, network, spec):
    sequences, _, _, y, manifest, path = load_windows(manifest_path, network, 'calibration', spec['window_seconds'])
    if y.any():
        raise ValueError('Markov calibration must be benign only')
    sequences = latest_windows(sequences, spec.get('calibration_windows'))
    model = MarkovModel(alpha=spec['alpha'])
    for sequence in sequences:
        model.fit(sequence)
    if not sum(model.previous_totals.values()):
        raise ValueError('Calibration needs at least one within-run transition')
    return model, manifest, path


def train_csv(manifest_path, config_path, output):
    manifest_path, output = Path(manifest_path).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    manifest = json.loads(manifest_path.read_text())
    network = manifest.get('network')
    if network not in ('network_a', 'network_b'):
        raise ValueError('Unknown network')
    spec = settings(config_path)
    model, manifest, _ = calibrated_model(manifest_path, network, spec)
    artifact = dict(schema_version=1, network=network, settings=spec,
                    created_at_utc=datetime.now(timezone.utc).isoformat(),
                    calibration_manifest=str(manifest_path), calibration_manifest_sha256=sha256(manifest_path),
                    calibration=manifest, config_sha256=sha256(config_path),
                    transition_counts=counts_matrix(model),
                    transition_count=sum(model.previous_totals.values()))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(artifact, indent=2, allow_nan=False) + '\n')
    return artifact


def load_model(artifact_path):
    artifact = json.loads(Path(artifact_path).read_text())
    if artifact.get('schema_version') != 1 or artifact.get('network') not in ('network_a', 'network_b'):
        raise ValueError('Unsupported Markov artifact')
    spec = artifact['settings']
    if spec.get('first_window_policy') != 'uniform' or spec.get('window_seconds') != 10 or not math.isfinite(spec['alpha']) or spec['alpha'] <= 0:
        raise ValueError('Invalid artifact settings')
    path = Path(artifact['calibration_manifest'])
    if sha256(path) != artifact['calibration_manifest_sha256']:
        raise ValueError('Calibration manifest changed after training')
    # Rebuild from benign calibration to verify the artifact's recorded counts.
    model, manifest, csv_path = calibrated_model(path, artifact['network'], spec)
    if manifest != artifact['calibration'] or counts_matrix(model) != artifact['transition_counts'] or sum(model.previous_totals.values()) != artifact['transition_count']:
        raise ValueError('Artifact does not match benign calibration')
    return model, artifact, csv_path


def check_history(history):
    if history is not None and (isinstance(history, bool) or not isinstance(history, int) or history < 1):
        raise ValueError('score_history_windows must be null or a positive integer')
    return history


def scores_for(sequences, model, history=None):
    """Score every window; each run is scored on its own.

    The per-window score is m_t = -ln P(s_t | s_{t-1}). The first window of a
    run has no observed transition, so it gets the initialization value ln 81.
    With history=H the feature is the SUM (not the mean) of the last H window
    scores, including the current one; early windows sum fewer scores. Only
    current and past windows are used.
    """
    check_history(history)
    scores = []
    for sequence in sequences:
        window_scores = [math.log(81)]
        window_scores.extend(model.score_transition(a, b) for a, b in zip(sequence, sequence[1:]))
        if history is None:
            scores.extend(window_scores)
            continue
        for t in range(len(window_scores)):
            scores.append(math.fsum(window_scores[max(0, t - history + 1):t + 1]))
    return scores


def score_data(manifest_path, artifact_path, history=None):
    model, artifact, calibration_csv = load_model(artifact_path)
    manifest_path = Path(manifest_path).resolve()
    declared = json.loads(manifest_path.read_text())
    role = declared.get('role')
    if role not in ('training', 'adaptation', 'evaluation'):
        raise ValueError('Augmentation accepts training, adaptation, or evaluation only')
    if role == 'training' and artifact['network'] != 'network_a':
        raise ValueError('Classifier training must belong to network_a')
    if role in ('adaptation', 'evaluation') and artifact['network'] != 'network_b':
        raise ValueError('Cross-network adaptation/evaluation must belong to network_b')
    sequences, rows, fields, _, manifest, path = load_windows(manifest_path, artifact['network'], role, artifact['settings']['window_seconds'])
    cal = artifact['calibration']
    if path == calibration_csv or manifest['sha256'] == cal['sha256'] or set(manifest['run_ids']) & set(cal['run_ids']):
        raise ValueError('Calibration and scored data must use separate runs')
    return scores_for(sequences, model, history), rows, fields, manifest, artifact


def augment_csv(manifest_path, artifact_path, output_manifest, history=None):
    output_manifest = Path(output_manifest).resolve()
    output_csv = output_manifest.with_suffix('.csv')
    if output_manifest == output_csv or output_manifest.exists() or output_csv.exists():
        raise FileExistsError('Use a new .json manifest output path')
    if output_manifest.suffix != '.json':
        raise ValueError('Output manifest must have .json suffix')
    scores, rows, fields, source, artifact = score_data(manifest_path, artifact_path, history)
    if MARKOV_FEATURE in fields:
        raise ValueError('Input is already augmented')
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=[*fields, MARKOV_FEATURE])
        writer.writeheader()
        for row, score in zip(rows, scores):
            writer.writerow({**row, MARKOV_FEATURE: score})
    manifest = {**source, 'csv': output_csv.name, 'sha256': sha256(output_csv),
                'source_manifest': str(Path(manifest_path).resolve()),
                'source_manifest_sha256': sha256(manifest_path),
                'markov_calibration_manifest': artifact['calibration_manifest'],
                'markov_artifact': str(Path(artifact_path).resolve()),
                'markov_artifact_sha256': sha256(artifact_path),
                'first_window_policy': 'uniform',
                'created_at_utc': datetime.now(timezone.utc).isoformat()}
    if history is not None:
        manifest.update(markov_history_windows=history, markov_history_aggregate='sum')
    output_manifest.write_text(json.dumps(manifest, indent=2, allow_nan=False) + '\n')
    return manifest


def verify_augmentation(manifest_path, x, manifest):
    artifact_path = manifest.get('markov_artifact')
    source = manifest.get('source_manifest')
    if not artifact_path or not source:
        raise ValueError('Enhanced data requires verified Markov augmentation provenance')
    base = Path(manifest_path).resolve().parent
    artifact_path, source = base / artifact_path, base / source
    if sha256(artifact_path) != manifest.get('markov_artifact_sha256') or sha256(source) != manifest.get('source_manifest_sha256'):
        raise ValueError('Augmentation source/artifact hash mismatch')
    history = manifest.get('markov_history_windows')
    if history is not None and manifest.get('markov_history_aggregate') != 'sum':
        raise ValueError('Rolling Markov scores must declare the sum aggregate')
    scores, rows, _, original, artifact = score_data(source, artifact_path, history)
    if original['network'] != manifest['network'] or original['role'] != manifest['role'] or original['run_ids'] != manifest['run_ids']:
        raise ValueError('Augmented dataset changed source membership')
    _, augmented, _, _, _, _ = load_windows(manifest_path, manifest['network'], manifest['role'], artifact['settings']['window_seconds'])
    if [{k: v for k, v in row.items() if k != MARKOV_FEATURE} for row in augmented] != rows:
        raise ValueError('Augmentation must preserve source rows and labels')
    if str((base / manifest['markov_calibration_manifest']).resolve()) != str(Path(artifact['calibration_manifest']).resolve()):
        raise ValueError('Calibration provenance mismatch')
    if len(scores) != len(x) or any(not math.isclose(float(actual), expected, rel_tol=1e-12, abs_tol=1e-12) for actual, expected in zip(x[:, -1], scores)):
        raise ValueError('Augmented scores do not match calibrated model')
