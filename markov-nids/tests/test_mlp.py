"""Synthetic checks of training mechanics, never research performance claims."""
import csv
import json
from pathlib import Path

import joblib
import numpy as np
import pytest
import yaml

from evaluation.metrics import classification_metrics
from models.data import sha256, training_data
from models.mlp import FEATURES, WindowMLP
from models.train import train


@pytest.fixture
def settings():
    config = yaml.safe_load((Path(__file__).parents[1] / 'config.yaml').read_text())
    return {**config['classifier'], 'epochs': 80, 'learning_rate': 0.05}


def samples(width=4):
    rng = np.random.default_rng(123)
    x = np.vstack([rng.integers(0, 3, (48, width)), rng.integers(15, 25, (48, width))])
    return x, np.repeat([0, 1], 48)


def dataset(tmp_path, name='train', role='training', network='network_a', enhanced=False):
    x, y = samples(5 if enhanced else 4)
    if role == 'calibration':
        y[:] = 0
    columns = list(FEATURES) + (['markov_abnormality'] if enhanced else [])
    path = tmp_path / f'{name}.csv'
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(columns + ['IS_SCAN', 'run_id'])
        for row, label in zip(x, y):
            writer.writerow([*row, label, name])
    manifest = {'csv': path.name, 'sha256': sha256(path), 'network': network,
                'role': role, 'run_ids': [name]}
    manifest_path = tmp_path / f'{name}.json'
    manifest_path.write_text(json.dumps(manifest))
    return manifest_path


@pytest.mark.parametrize('variant,width', [('baseline', 4), ('enhanced', 5)])
def test_learning_repeatability_and_fixed_scaler(settings, variant, width):
    x, y = samples(width)
    a = WindowMLP(variant, settings).fit(x, y)
    b = WindowMLP(variant, settings).fit(x, y)
    assert a.loss_history[-1] < a.loss_history[0]
    assert classification_metrics(y, a.predict(x))['f1'] > .95
    np.testing.assert_array_equal(a.predict_proba(x), b.predict_proba(x))
    np.testing.assert_array_equal(a.scaler.mean_, x.mean(axis=0))
    before = a.scaler.mean_.copy()
    a.predict(x * 100)
    np.testing.assert_array_equal(a.scaler.mean_, before)
    assert len(a.loss_history) == settings['epochs']


def test_artifact_roundtrip(tmp_path, settings):
    manifest = dataset(tmp_path)
    config = tmp_path / 'config.yaml'
    config.write_text(yaml.safe_dump({'classifier': settings}))
    output = tmp_path / 'model.joblib'
    metadata = train(manifest, config, 'baseline', output)
    bundle = joblib.load(output)
    x, y, _ = training_data(manifest, 'baseline')
    assert classification_metrics(y, bundle['model'].predict(x))['f1'] > .95
    np.testing.assert_array_equal(bundle['model'].predict_proba(x), WindowMLP('baseline', settings).fit(x, y).predict_proba(x))
    assert json.loads(output.with_suffix('.joblib.json').read_text()) == metadata
    assert metadata['training_dataset']['sha256'] == sha256(tmp_path / 'train.csv')
    with pytest.raises(FileExistsError):
        train(manifest, config, 'baseline', output)


@pytest.mark.parametrize('network,role', [('network_b', 'training'), ('network_a', 'evaluation'), ('network_a', 'adaptation'), ('network_a', 'calibration')])
def test_reject_wrong_training_partition(tmp_path, network, role):
    manifest = dataset(tmp_path, network=network, role=role)
    with pytest.raises(ValueError, match='Expected network_a training'):
        training_data(manifest, 'baseline')


def test_reject_modified_csv(tmp_path):
    manifest = dataset(tmp_path)
    with (tmp_path / 'train.csv').open('a') as stream:
        stream.write('\n')
    with pytest.raises(ValueError, match='SHA-256'):
        training_data(manifest, 'baseline')


def test_enhanced_requires_benign_separate_calibration(tmp_path):
    manifest_path = dataset(tmp_path, enhanced=True)
    with pytest.raises(ValueError, match='requires markov'):
        training_data(manifest_path, 'enhanced')
    calibration = dataset(tmp_path, name='cal', role='calibration')
    manifest = json.loads(manifest_path.read_text())
    manifest['markov_calibration_manifest'] = calibration.name
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='augmentation provenance'):
        training_data(manifest_path, 'enhanced')
    # Valid hashes and a calibration role alone do not permit malicious labels.
    dataset(tmp_path, name='cal', role='training')
    cal = json.loads(calibration.read_text())
    cal['role'] = 'calibration'
    calibration.write_text(json.dumps(cal))
    with pytest.raises(ValueError, match='benign only'):
        training_data(manifest_path, 'enhanced')


def test_reject_overlapping_calibration_runs(tmp_path):
    manifest_path = dataset(tmp_path, enhanced=True)
    cal_path = dataset(tmp_path, name='cal', role='calibration')
    cal_csv = tmp_path / 'cal.csv'
    cal_csv.write_text(cal_csv.read_text().replace(',cal\n', ',train\n'))
    cal = json.loads(cal_path.read_text())
    cal.update(run_ids=['train'], sha256=sha256(cal_csv))
    cal_path.write_text(json.dumps(cal))
    manifest = json.loads(manifest_path.read_text())
    manifest['markov_calibration_manifest'] = cal_path.name
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='separate runs'):
        training_data(manifest_path, 'enhanced')


def test_reject_invalid_features_and_labels(settings):
    x, y = samples()
    x = x.astype(float)
    x[0, 0] = np.nan
    with pytest.raises(ValueError, match='finite'):
        WindowMLP('baseline', settings).fit(x, y)
    x, y = samples()
    with pytest.raises(ValueError, match='both binary classes'):
        WindowMLP('baseline', settings).fit(x, np.zeros(len(y)))
    with pytest.raises(ValueError, match='4 columns'):
        WindowMLP('baseline', settings).fit(x[:, :3], y)


def test_metrics_positive_class_and_empty_predictions():
    result = classification_metrics([0, 1, 1, 0], [0, 1, 0, 0])
    assert result == {'f1': pytest.approx(2 / 3), 'precision': 1.0, 'recall': .5}
    assert classification_metrics([0, 1], [0, 0]) == {'f1': 0.0, 'precision': 0.0, 'recall': 0.0}
