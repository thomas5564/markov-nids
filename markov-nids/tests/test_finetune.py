import csv
import json
from pathlib import Path

import joblib
import numpy as np
import pytest
import yaml

from experiments.run_fewshot import disjoint, run
from markov.pipeline import augment_csv, train_csv
from models.data import sha256, read_dataset
from models.finetune import finetune, select_rows
from models.mlp import FEATURES, WindowMLP, feature_names
from models.train import train

CONFIG = Path(__file__).parents[1] / 'config.yaml'


def dataset(folder, name, role, network, n=100):
    path = folder / (name + '.csv')
    with path.open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['window_start', 'window_end', *FEATURES, 'IS_SCAN', 'run_id'])
        for i in range(n):
            label = int(i % 2 == 1 and role != 'calibration')
            w.writerow([i*10, (i+1)*10, i%3, i%3, i%3, 0, label, name])
    manifest = folder / (name + '.json')
    manifest.write_text(json.dumps(dict(csv=path.name, sha256=sha256(path), role=role, network=network, run_ids=[name])))
    return manifest


def test_nested_selection_and_small_pool():
    fractions = [0., .01, .05, .1, .25]
    a = select_rows(np.tile([0, 1], 100), fractions, 631)
    b = select_rows(np.tile([0, 1], 100), fractions, 631)
    assert [len(a[f]) for f in fractions] == [0, 2, 10, 20, 50]
    for f in fractions:
        np.testing.assert_array_equal(a[f], b[f])
        assert set(a[f]) <= set(a[.25])
    assert len(select_rows([0, 1], [.01], 1)[.01]) == 0


def test_balanced_subsets_are_nested_unique_and_cover_both_classes():
    y=np.r_[np.zeros(150,dtype=int),np.ones(50,dtype=int)]
    fractions=[0.,.01,.05,.1,.25]
    subsets=select_rows(y,fractions,631,strategy='balanced')
    repeated=select_rows(y,fractions,631,strategy='balanced')
    for fraction,indices in subsets.items():
        np.testing.assert_array_equal(indices,repeated[fraction])
        assert len(indices)==int(fraction*len(y))
        assert len(set(indices))==len(indices)
        assert set(indices)<=set(subsets[.25])
        if len(indices):
            assert abs(int((y[indices]==0).sum())-int((y[indices]==1).sum()))<=1
        if len(indices)>=2:
            assert set(y[indices])=={0,1}
    assert len(subsets[.01])==2


def test_balancing_never_duplicates_missing_scan_examples():
    with pytest.raises(ValueError,match='Insufficient unique'):
        select_rows(np.r_[np.zeros(99),1], [0.,.25],631,strategy='balanced')
    with pytest.raises(ValueError,match='Unknown'):
        select_rows([0,1],[.25],631,strategy='invalid')


def test_contiguous_balanced_blocks_are_unbroken_nested_and_balanced():
    # Mirrors the adaptation capture: 3 benign then 3 scan windows, repeated.
    y=np.tile([0,0,0,1,1,1],40)
    starts=np.arange(len(y))*10.
    fractions=[0.,.01,.05,.1,.25]
    subsets=select_rows(y,fractions,631,'contiguous_balanced',starts,10)
    repeated=select_rows(y,fractions,631,'contiguous_balanced',starts,10)
    for fraction,indices in subsets.items():
        np.testing.assert_array_equal(indices,repeated[fraction])
        n=int(fraction*len(y))
        assert len(indices)==n
        if n:
            np.testing.assert_array_equal(indices,np.arange(indices[0],indices[0]+n))
            assert set(indices)<=set(subsets[.25])
            assert int(y[indices].sum())==n//2
    assert len(subsets[.01])==2 and set(y[subsets[.01]])=={0,1}


def test_contiguous_blocks_never_span_gaps_or_relax_balance():
    y=np.array([0,1,0,1,0,1,0,1])
    starts=np.array([0,10,20,30,100,110,120,130.])
    # Only the two 4-row runs on either side of the gap are valid 50% blocks.
    for seed in range(20):
        block=select_rows(y,[.5],seed,'contiguous_balanced',starts,10)[.5]
        assert block.tolist() in ([0,1,2,3],[4,5,6,7])
    with pytest.raises(ValueError,match='No contiguous balanced'):
        select_rows(np.r_[np.zeros(6,dtype=int),np.ones(6,dtype=int)],[.5],1,'contiguous_balanced',
                    np.r_[np.arange(6)*10.,np.arange(6)*10.+500],10)
    with pytest.raises(ValueError,match='requires window_starts'):
        select_rows(y,[.5],1,'contiguous_balanced')
    with pytest.raises(ValueError,match='increasing time'):
        select_rows(y,[.5],1,'contiguous_balanced',starts[::-1],10)


def test_finetune_continues_weights_and_freezes_scaler():
    settings = yaml.safe_load(CONFIG.read_text())['classifier']
    x = np.tile([[0, 0, 0, 0], [3, 3, 3, 0]], (30, 1))
    y = np.tile([0, 1], 30)
    source = WindowMLP('baseline', settings).fit(x, y)
    original_weights = [w.copy() for w in source.classifier.coefs_]
    original_t = source.classifier.t_
    indices = np.array([0, 2, 4])  # Single-class subset is intentional.
    a, losses = finetune(source, x, y, indices, epochs=5, learning_rate_multiplier=.1, seed=631)
    b, _ = finetune(source, x, y, indices, epochs=5, learning_rate_multiplier=.1, seed=631)
    with pytest.raises(ValueError):
        finetune(source, x, y, indices, epochs=5, learning_rate_multiplier=1.0, seed=631)
    higher, _ = finetune(source, x, y, indices, epochs=5,
                         learning_rate_multiplier=1.0, seed=631, exploratory=True)
    assert higher.classifier._optimizer.learning_rate == pytest.approx(.01)
    assert higher.adaptation['learning_rate'] == pytest.approx(.01)
    np.testing.assert_array_equal(higher.scaler.mean_, source.scaler.mean_)
    np.testing.assert_array_equal(higher.scaler.scale_, source.scaler.scale_)
    assert len(losses) == 5
    assert a.classifier.t_ == original_t + 5*len(indices)
    assert a.classifier.learning_rate_init == pytest.approx(.001)
    assert a.classifier._optimizer.learning_rate == pytest.approx(.001)
    assert any(not np.array_equal(w, old) for w, old in zip(a.classifier.coefs_, original_weights))
    for old, now in zip(original_weights, source.classifier.coefs_):
        np.testing.assert_array_equal(old, now)
    np.testing.assert_array_equal(a.predict_proba(x), b.predict_proba(x))
    np.testing.assert_array_equal(a.scaler.mean_, source.scaler.mean_)
    np.testing.assert_array_equal(a.scaler.scale_, source.scaler.scale_)
    zero, loss = finetune(source, x, y, np.array([], dtype=int), epochs=5, learning_rate_multiplier=.1, seed=631)
    np.testing.assert_array_equal(zero.predict_proba(x), source.predict_proba(x))
    assert loss == []
    with pytest.raises(ValueError, match='five epochs'):
        finetune(source, x, y, indices, epochs=1, learning_rate_multiplier=.1, seed=631)


@pytest.mark.parametrize('pool_size', [4, 100])
@pytest.mark.parametrize('baseline_augmented', [False, True])
@pytest.mark.parametrize('sampling', ['random','balanced'])
def test_runner_all_fractions_and_rejects_leakage(tmp_path, pool_size, baseline_augmented, sampling):
    # Create genuinely separate, hash-verified synthetic calibration partitions.
    am = tmp_path / 'am.json'
    bm = tmp_path / 'bm.json'
    train_csv(dataset(tmp_path, 'acal', 'calibration', 'network_a'), CONFIG, am)
    train_csv(dataset(tmp_path, 'bcal', 'calibration', 'network_b'), CONFIG, bm)
    atrain = tmp_path / 'atrain_aug.json'
    adapt = tmp_path / 'adapt_aug.json'
    evaluation = tmp_path / 'eval_aug.json'
    augment_csv(dataset(tmp_path, 'atrain', 'training', 'network_a'), am, atrain)
    augment_csv(dataset(tmp_path, 'adapt', 'adaptation', 'network_b', n=pool_size), bm, adapt)
    augment_csv(dataset(tmp_path, 'eval', 'evaluation', 'network_b'), bm, evaluation)
    baseline, enhanced = tmp_path / 'baseline.joblib', tmp_path / 'enhanced.joblib'
    train(atrain if baseline_augmented else tmp_path/'atrain.json', CONFIG, 'baseline', baseline)
    train(atrain, CONFIG, 'enhanced', enhanced)
    original_hashes = sha256(baseline), sha256(enhanced)
    config=tmp_path/'protocol.yaml'
    controls=yaml.safe_load(CONFIG.read_text())
    controls['finetuning']={'sampling':sampling}
    config.write_text(yaml.safe_dump(controls))
    report = run(baseline, enhanced, adapt, evaluation, tmp_path / 'results', config)
    assert report['sampling_strategy']==sampling
    assert [r['rows'] for r in report['results']] == [int(f*pool_size) for f in [0, .01, .05, .1, .25]]
    for result in report['results']:
        if result['fraction'] > 0 and (result['rows'] == 0 or sampling=='balanced' and result['rows']<2):
            assert result['status'] == 'skipped'
            continue
        assert result['status'] == 'evaluated'
        for variant, source in [('baseline', baseline), ('enhanced', enhanced)]:
            filename = f"{int(result['fraction']*100):02d}pct-{variant}.joblib"
            bundle = joblib.load(tmp_path / 'results' / filename)
            original = joblib.load(source)['model']
            np.testing.assert_array_equal(bundle['model'].scaler.mean_, original.scaler.mean_)
            np.testing.assert_array_equal(bundle['model'].scaler.scale_, original.scaler.scale_)
            assert bundle['metadata']['indices'] == result['indices']
            ax, ay, _, _ = read_dataset(adapt, 'network_b', 'adaptation', feature_names(variant))
            expected, _ = finetune(original, ax, ay, np.array(result['indices'], dtype=int),
                                    epochs=5, learning_rate_multiplier=.1, seed=report['seed'])
            for actual, wanted in zip(bundle['model'].classifier.coefs_, expected.classifier.coefs_):
                np.testing.assert_array_equal(actual, wanted)
            assert len(result['models'][variant]['losses']) == (0 if result['fraction'] == 0 else 5)
    assert (sha256(baseline), sha256(enhanced)) == original_hashes
    with pytest.raises(ValueError, match='adaptation'):
        run(baseline, enhanced, evaluation, evaluation, tmp_path / 'bad', CONFIG)
    with pytest.raises(FileExistsError):
        run(baseline, enhanced, adapt, evaluation, tmp_path / 'results', CONFIG)
    # Explicit source provenance comparison, including copied captures under different IDs.
    with pytest.raises(ValueError, match='source capture'):
        disjoint(dict(run_ids=['one'], sha256='a', pcap_sha256='shared'),
                 dict(run_ids=['two'], sha256='b', pcap_sha256='shared'))
    with pytest.raises(ValueError, match='disjoint'):
        disjoint(dict(run_ids=['same'], sha256='a'), dict(run_ids=['same'], sha256='b'))
