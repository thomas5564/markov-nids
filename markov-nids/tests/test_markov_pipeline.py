import csv
import json
import math
from pathlib import Path

import numpy as np
import pytest

from markov.pipeline import augment_csv, load_model, train_csv
from models.data import sha256, training_data
from models.mlp import FEATURES
from models.train import train as train_classifier

CONFIG = Path(__file__).resolve().parents[1] / 'config.yaml'


def dataset(folder, name, role='calibration', network='network_a', attack=False):
    path = folder / (name + '.csv')
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['window_start', 'window_end', *FEATURES, 'IS_SCAN', 'run_id'])
        for i, count in enumerate([0, 1, 0, 1]):
            writer.writerow([i*10, (i+1)*10, count, count, count, 0, int(attack and count), name+str(i//2)])
    target = folder / (name + '.json')
    target.write_text(json.dumps(dict(csv=path.name, sha256=sha256(path), network=network,
                                    role=role, run_ids=[name+'0', name+'1'])))
    return target


def rewrite(path, transform):
    manifest = json.loads(path.read_text())
    csv_path = path.parent / manifest['csv']
    with csv_path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        fields, rows = reader.fieldnames, list(reader)
    transform(rows)
    with csv_path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    manifest['sha256'] = sha256(csv_path)
    path.write_text(json.dumps(manifest))


def test_end_to_end_capture_resets(tmp_path):
    cal = dataset(tmp_path, 'cal')
    model_path = tmp_path / 'model.json'
    assert train_csv(cal, CONFIG, model_path)['transition_count'] == 2
    model, _, _ = load_model(model_path)
    assert model.transition_probability(0, 39) == pytest.approx(3/83)
    assert model.transition_probability(39, 0) == pytest.approx(1/81)
    source = dataset(tmp_path, 'mixed', 'training', attack=True)
    output = tmp_path / 'out.json'
    augment_csv(source, model_path, output)
    x, y, _ = training_data(output, 'enhanced')
    np.testing.assert_allclose(x[:, -1], [math.log(81), -math.log(3/83)] * 2)
    assert y.tolist() == [0, 1, 0, 1]
    np.testing.assert_array_equal(training_data(output, 'baseline')[0], x[:, :4])
    result = train_classifier(output, CONFIG, 'enhanced', tmp_path / 'classifier.joblib')
    assert result['training_rows'] == 4
    assert result['features'][-1] == 'markov_abnormality'
    with pytest.raises(FileExistsError):
        augment_csv(source, model_path, output)


@pytest.mark.parametrize('role', ['evaluation', 'adaptation'])
def test_b_calibration_for_b_targets(tmp_path, role):
    cal = dataset(tmp_path, 'cal', network='network_b')
    model = tmp_path / 'model.json'
    train_csv(cal, CONFIG, model)
    source = dataset(tmp_path, 'target', role, 'network_b', True)
    assert augment_csv(source, model, tmp_path / 'out.json')['network'] == 'network_b'


@pytest.mark.parametrize('role,attack', [('training', False), ('evaluation', False), ('calibration', True)])
def test_calibration_rejects_wrong_role_or_attacks(tmp_path, role, attack):
    with pytest.raises(ValueError):
        train_csv(dataset(tmp_path, 'bad', role, attack=attack), CONFIG, tmp_path / 'model.json')


@pytest.mark.parametrize('kind', ['gap', 'overlap', 'alignment', 'reentry'])
def test_invalid_windows(tmp_path, kind):
    source = dataset(tmp_path, 'bad')
    def corrupt(rows):
        if kind == 'reentry':
            rows[1]['run_id'], rows[2]['run_id'] = rows[2]['run_id'], rows[1]['run_id']
        else:
            start = {'gap': 20, 'overlap': 0, 'alignment': 11}[kind]
            rows[1].update(window_start=str(start), window_end=str(start+10))
    rewrite(source, corrupt)
    with pytest.raises(ValueError):
        train_csv(source, CONFIG, tmp_path / 'model.json')


def test_wrong_network_and_overlapping_runs(tmp_path):
    cal = dataset(tmp_path, 'cal')
    model = tmp_path / 'model.json'
    train_csv(cal, CONFIG, model)
    with pytest.raises(ValueError):
        augment_csv(dataset(tmp_path, 'b', 'evaluation', 'network_b'), model, tmp_path / 'out.json')
    declaration = json.loads(cal.read_text())
    declaration['role'] = 'training'
    other = tmp_path / 'overlap.json'
    other.write_text(json.dumps(declaration))
    with pytest.raises(ValueError, match='separate runs'):
        augment_csv(other, model, tmp_path / 'out.json')


@pytest.mark.parametrize('field', ['IS_SCAN', 'markov_abnormality'])
def test_augmented_labels_and_scores_are_verified(tmp_path, field):
    model = tmp_path / 'model.json'
    train_csv(dataset(tmp_path, 'cal'), CONFIG, model)
    source = dataset(tmp_path, 'mixed', 'training', attack=True)
    out = tmp_path / 'out.json'
    augment_csv(source, model, out)
    rewrite(out, lambda rows: rows[0].update({field: '1'}))
    with pytest.raises(ValueError):
        training_data(out, 'enhanced')


def test_artifact_counts_are_verified(tmp_path):
    model = tmp_path / 'model.json'
    train_csv(dataset(tmp_path, 'cal'), CONFIG, model)
    value = json.loads(model.read_text())
    value['transition_counts'][0][0] = 99
    model.write_text(json.dumps(value))
    with pytest.raises(ValueError, match='does not match'):
        load_model(model)


def limited_config(tmp_path, limit):
    import yaml
    config = yaml.safe_load(CONFIG.read_text())
    config['markov']['calibration_windows'] = limit
    path = tmp_path / f'config-{limit}.yaml'
    path.write_text(yaml.safe_dump(config))
    return path


def test_calibration_window_limit_keeps_latest_windows(tmp_path):
    from markov.pipeline import latest_windows
    assert latest_windows([[1, 2], [3, 4, 5]], None) == [[1, 2], [3, 4, 5]]
    assert latest_windows([[1, 2], [3, 4, 5]], 4) == [[2], [3, 4, 5]]
    assert latest_windows([[1, 2], [3, 4, 5]], 2) == [[4, 5]]
    cal = dataset(tmp_path, 'cal')
    limited = train_csv(cal, limited_config(tmp_path, 2), tmp_path / 'limited.json')
    assert limited['transition_count'] == 1
    assert limited['settings']['calibration_windows'] == 2
    model, _, _ = load_model(tmp_path / 'limited.json')
    assert model.transition_probability(0, 39) == pytest.approx(2/82)
    assert train_csv(cal, CONFIG, tmp_path / 'all.json')['transition_count'] == 2


@pytest.mark.parametrize('limit', [5, 1, True, 2.5])
def test_calibration_window_limit_rejects_bad_values(tmp_path, limit):
    with pytest.raises(ValueError):
        train_csv(dataset(tmp_path, 'cal'), limited_config(tmp_path, limit), tmp_path / 'model.json')


def test_rolling_history_sums_scores():
    from markov.model import MarkovModel
    from markov.pipeline import scores_for
    model = MarkovModel().fit([0, 1, 0, 1, 2, 0])
    runs = [[0, 1, 0, 2, 2], [1, 0]]
    m = [math.log(81), *(model.score_transition(a, b) for a, b in zip(runs[0], runs[0][1:]))]
    assert scores_for(runs, model, 1) == scores_for(runs, model)
    # Window of three: partial sums (with the ln 81 initialization) then the oldest drops out; runs reset.
    expected = [m[0], m[0]+m[1], m[0]+m[1]+m[2], m[1]+m[2]+m[3], m[2]+m[3]+m[4],
                math.log(81), math.log(81) + model.score_transition(1, 0)]
    assert scores_for(runs, model, 3) == pytest.approx(expected)
    # No division: a long history is the plain sum of every score so far.
    assert scores_for(runs[:1], model, 60)[-1] == pytest.approx(sum(m))
    for bad in (0, True, 2.5):
        with pytest.raises(ValueError):
            scores_for(runs, model, bad)


def test_rolling_history_is_recorded_and_verified(tmp_path):
    model_path = tmp_path / 'model.json'
    train_csv(dataset(tmp_path, 'cal'), CONFIG, model_path)
    out = tmp_path / 'out.json'
    manifest = augment_csv(dataset(tmp_path, 'mixed', 'training', attack=True), model_path, out, history=60)
    assert (manifest['markov_history_windows'], manifest['markov_history_aggregate']) == (60, 'sum')
    x, _, _ = training_data(out, 'enhanced')
    np.testing.assert_allclose(x[:, -1], [math.log(81), math.log(81) - math.log(3/83)] * 2)
    plain = augment_csv(dataset(tmp_path, 'plain', 'training', attack=True), model_path, tmp_path / 'plain-out.json')
    assert 'markov_history_windows' not in plain
