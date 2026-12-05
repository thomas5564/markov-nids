import csv
import json

import numpy as np
import pytest

from models.calibration_scaling import CalibratedMLP, CalibrationScaler
from models.data import sha256
from models.mlp import FEATURES, WindowMLP

SETTINGS = dict(hidden_layer_sizes=[4], activation='relu', epochs=5, batch_size=4,
                learning_rate=0.01, alpha=0.0001, seed=631, threshold=0.5)


def calibration(folder, counts, labels=None, role='calibration'):
    path = folder / 'cal.csv'
    labels = labels or [0] * len(counts)
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow([*FEATURES, 'IS_SCAN', 'run_id'])
        for row, label in zip(counts, labels):
            writer.writerow([*row, label, 'cal'])
    manifest = folder / 'cal.json'
    manifest.write_text(json.dumps(dict(csv=path.name, sha256=sha256(path), network='network_b',
                                        role=role, run_ids=['cal'])))
    return manifest


def test_scaler_uses_calibration_mean_and_sd(tmp_path):
    scaler = CalibrationScaler.fit(calibration(tmp_path, [[2, 1, 2, 0], [4, 3, 4, 1]]), 'network_b')
    np.testing.assert_allclose(scaler.mean, [3, 2, 3, 0.5])
    np.testing.assert_allclose(scaler.sd, [1, 1, 1, 0.5])
    # Counts become (raw - mean) / sd; the Markov column is unchanged.
    out = scaler.transform([[5, 2, 3, 2, 4.2]])
    np.testing.assert_allclose(out, [[2, 0, 0, 3, 4.2]])


def test_scaler_rejects_attacks_and_zero_spread(tmp_path):
    with pytest.raises(ValueError):
        CalibrationScaler.fit(calibration(tmp_path, [[2, 1, 2, 0], [4, 3, 4, 1]], [0, 1]), 'network_b')
    with pytest.raises(ValueError):
        CalibrationScaler.fit(calibration(tmp_path, [[2, 1, 2, 0], [4, 3, 4, 0]]), 'network_b')
    with pytest.raises(ValueError):
        CalibrationScaler.fit(calibration(tmp_path, [[2, 1, 2, 0], [4, 3, 4, 1]], role='evaluation'), 'network_b')


def test_calibrated_mlp_accepts_negative_inputs():
    x = np.array([[-1.0, 0, 1, 2], [2, 1, 0, -1]] * 4)
    y = np.array([0, 1] * 4)
    model = CalibratedMLP('baseline', SETTINGS).fit(x, y)
    assert model.predict(x).shape == (8,)
    with pytest.raises(ValueError):
        WindowMLP('baseline', SETTINGS).fit(x, y)
    with pytest.raises(ValueError):
        model.predict([[np.nan, 0, 0, 0]])


def test_sd_floor_lifts_only_small_spreads(tmp_path):
    cal = calibration(tmp_path, [[2, 1, 2, 0], [6, 3, 4, 1]])
    plain = CalibrationScaler.fit(cal, 'network_b')
    floored = CalibrationScaler.fit(cal, 'network_b', sd_floor=1.0)
    np.testing.assert_allclose(plain.sd, [2, 1, 1, 0.5])
    np.testing.assert_allclose(floored.sd, [2, 1, 1, 1])
    np.testing.assert_allclose(floored.raw_sd, plain.sd)
    np.testing.assert_allclose(floored.transform([[2, 1, 2, 1]]), [[-1, -1, -1, 0.5]])
    assert floored.describe()['sd_floor'] == 1.0
    with pytest.raises(ValueError):
        CalibrationScaler.fit(cal, 'network_b', sd_floor=0)


@pytest.mark.parametrize('variant', ['baseline', 'enhanced'])
def test_counts_enter_mlp_as_exact_calibration_z_scores(tmp_path, variant, monkeypatch):
    # Separate calibration captures per network, as in the experiment.
    a_dir, b_dir = tmp_path / 'a', tmp_path / 'b'
    a_dir.mkdir(), b_dir.mkdir()
    a_cal = calibration(a_dir, [[30, 1, 30, 0], [40, 3, 38, 1], [50, 2, 49, 0]])
    a_manifest = json.loads(a_cal.read_text()); a_manifest['network'] = 'network_a'; a_cal.write_text(json.dumps(a_manifest))
    a_scaler = CalibrationScaler.fit(a_cal, 'network_a', sd_floor=1.0)
    b_scaler = CalibrationScaler.fit(calibration(b_dir, [[5, 1, 5, 0], [7, 1, 7, 0], [9, 1, 9, 0]]), 'network_b', sd_floor=1.0)
    columns = 4 if variant == 'baseline' else 5
    a_raw = np.array([[20, 1, 20, 0, 1.5], [70, 6, 60, 5, 4.4]] * 4)[:, :columns]
    b_raw = np.array([[6, 1, 6, 0, 1.6], [18, 4, 15, 3, 4.5]])[:, :columns]
    y = np.array([0, 1] * 4)

    def formula(raw, scaler):
        expected = raw.astype(float).copy()
        expected[:, :4] = (raw[:, :4] - scaler.mean) / np.maximum(scaler.raw_sd, 1.0)
        return expected

    model = CalibratedMLP(variant, SETTINGS, internal_scaler=False)
    seen = []
    original_fit = model.classifier.partial_fit
    monkeypatch.setattr(model.classifier, 'partial_fit', lambda x, *a, **k: (seen.append(np.array(x)), original_fit(x, *a, **k))[1])
    model.fit(a_scaler.transform(a_raw), y)
    # Training input to the classifier is exactly the A formula; the Markov column is the raw score.
    np.testing.assert_array_equal(seen[0], formula(a_raw, a_scaler))
    # Evaluation input on B is exactly the B formula, with no further scaling.
    seen.clear()
    original_proba = model.classifier.predict_proba
    monkeypatch.setattr(model.classifier, 'predict_proba', lambda x: (seen.append(np.array(x)), original_proba(x))[1])
    model.predict_proba(b_scaler.transform(b_raw))
    np.testing.assert_array_equal(seen[0], formula(b_raw, b_scaler))
