"""Regression checks for evaluating frozen artifacts without training on holdout."""
import csv
import json
from pathlib import Path

import joblib
import pytest
import yaml

from experiments.evaluate_saved import evaluate
from markov.pipeline import augment_csv, train_csv
from models.data import read_dataset, sha256
from models.finetune import finetune, select_rows
from models.mlp import FEATURES, WindowMLP, feature_names
from models.train import train


@pytest.fixture
def prepared(tmp_path):
    config = Path(__file__).parents[1] / 'config.yaml'
    settings = yaml.safe_load(config.read_text())['classifier']

    def dataset(name, network, role):
        path = tmp_path / (name + '.csv')
        with path.open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['window_start', 'window_end', *FEATURES, 'IS_SCAN', 'run_id'])
            for i in range(20):
                positive = int(i % 2 and role != 'calibration')
                writer.writerow([i*10, (i+1)*10, 2+positive, 1+positive, 2, positive, positive, name])
        manifest = tmp_path / (name + '.json')
        manifest.write_text(json.dumps(dict(csv=path.name, sha256=sha256(path),
                                            network=network, role=role, run_ids=[name])))
        return manifest

    ac = dataset('a-cal', 'network_a', 'calibration')
    bc = dataset('b-cal', 'network_b', 'calibration')
    at = dataset('a-train', 'network_a', 'training')
    ba = dataset('b-adapt', 'network_b', 'adaptation')
    be = dataset('b-eval', 'network_b', 'evaluation')
    a_markov, b_markov = tmp_path/'a-markov.json', tmp_path/'b-markov.json'
    train_csv(ac, config, a_markov)
    train_csv(bc, config, b_markov)
    ae, ab, eb = (tmp_path/name for name in ('a-enh.json', 'b-adapt-enh.json', 'b-eval-enh.json'))
    for source, model, target in ((at,a_markov,ae), (ba,b_markov,ab), (be,b_markov,eb)):
        augment_csv(source, model, target)
    x,y,am,_ = read_dataset(ab, 'network_b', 'adaptation', feature_names('enhanced'))
    bundles = {}
    for variant, manifest in (('baseline',at), ('enhanced',ae)):
        source = tmp_path / (variant+'.joblib')
        train(manifest, config, variant, source)
        bundles[variant] = (source, joblib.load(source))
    folder = tmp_path/'prepared'
    folder.mkdir()
    summary = dict(config={'classifier': settings}, adaptation_manifest=am,
                   adaptation_manifest_sha256=sha256(ab),
                   B_calibration=json.loads(b_markov.read_text()), results=[])
    for fraction,idx in select_rows(y, settings['adaptation_fractions'], settings['seed']).items():
        record = dict(fraction=fraction, rows=len(idx), indices=idx.tolist(),
                      class_counts={str(c):int((y[idx]==c).sum()) for c in (0,1)}, models={})
        if fraction and not len(idx):
            record['status']='skipped_zero_rows'
        else:
            record['status']='prepared_without_evaluation'
            for variant,(source,bundle) in bundles.items():
                model,_=finetune(bundle['model'], x[:,:4] if variant=='baseline' else x,
                                 y,idx,epochs=5,learning_rate_multiplier=.1,seed=settings['seed'])
                metadata=dict(evaluation=None, fraction=fraction, indices=idx.tolist(),
                              adaptation_manifest=str(ab), adaptation_manifest_sha256=sha256(ab),
                              source_model=str(source), source_model_sha256=sha256(source))
                path=folder/f'{int(fraction*100):02d}pct-{variant}.joblib'
                joblib.dump(dict(model=model,metadata=metadata),path)
                record['models'][variant]={'artifact_sha256':sha256(path)}
        summary['results'].append(record)
    (folder/'summary.json').write_text(json.dumps(summary))
    return folder, eb, tmp_path/'results'


def test_evaluation_does_not_fit_and_preserves_sources(prepared, monkeypatch):
    folder, holdout, output = prepared
    before = {p:sha256(p) for p in folder.glob('*.joblib')}
    def forbidden(*args, **kwargs):
        raise AssertionError('Evaluation attempted model fitting')
    monkeypatch.setattr(WindowMLP, 'fit', forbidden)
    report = evaluate(folder,holdout,output)
    assert report['results'][1]['status']=='skipped'
    assert len(list(output.glob('*-predictions.csv')))==8
    for record in report['results']:
        for metrics in record['models'].values():
            assert sum(metrics['confusion'].values())==20
    assert all(sha256(p)==digest for p,digest in before.items())


def test_rejects_changed_saved_model(prepared):
    folder,holdout,output=prepared
    path=folder/'05pct-baseline.joblib'
    path.write_bytes(path.read_bytes()+b'changed')
    with pytest.raises(ValueError,match='artifact changed'):
        evaluate(folder,holdout,output)
    assert not output.exists()


def test_rejects_changed_subset(prepared):
    folder,holdout,output=prepared
    summary=json.loads((folder/'summary.json').read_text())
    summary['results'][-1]['indices']=[]
    (folder/'summary.json').write_text(json.dumps(summary))
    with pytest.raises(ValueError,match='subset changed'):
        evaluate(folder,holdout,output)
    assert not output.exists()
