"""Audit A labels, select a shared epoch budget using blocked A validation, retrain.

Never loads B data and never updates slides or previous model artifacts.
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
from features.scan_packets import reconstruct
from markov.pipeline import augment_csv
from models.data import sha256, training_data
from models.diagnostics import training_diagnostics
from models.mlp import WindowMLP
from models.train import train


def repair(session, config_path, markov, baseline, enhanced, enhanced_manifest, output):
    session, config_path, output = Path(session), Path(config_path), Path(output)
    if output.exists():
        raise FileExistsError('Use a new repair output directory')
    config = yaml.safe_load(config_path.read_text())
    spec, settings = config['training_repair'], config['classifier']
    output.mkdir(parents=True)
    source = session/'finalized/dataset.json'
    raw = output/'a-training-packet-labels.json'
    reconstructed = reconstruct(session,raw,config_path)
    augmented = output/'a-training-packet-labels-augmented.json'
    augment_csv(raw,markov,augmented)
    data = {v:training_data(p,v) for v,p in (('baseline',raw),('enhanced',augmented))}
    with (source.parent/'dataset.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    original, original_on_corrected = {}, {}
    for variant,path in (('baseline',baseline),('enhanced',enhanced)):
        bundle = joblib.load(path)
        manifest = source if variant=='baseline' else Path(enhanced_manifest)
        ox,oy,_ = training_data(manifest,variant)
        if bundle['metadata']['manifest_sha256'] != sha256(manifest):
            raise ValueError('Historical training input changed')
        original[variant] = training_diagnostics(bundle['model'],ox,oy)
        corrected_x,corrected_y,_ = data[variant]
        original_on_corrected[variant] = training_diagnostics(bundle['model'],corrected_x,corrected_y)
    folds=[]
    for block in range(spec['validation_blocks']):
        start=block*spec['validation_block_windows']
        end=start+spec['validation_block_windows']
        val=np.arange(start,end)
        if end>len(rows):
            raise ValueError('Not enough windows for configured A blocks')
        mask=np.ones(len(rows),dtype=bool)
        mask[max(0,start-spec['gap_windows']):min(len(rows),end+spec['gap_windows'])]=False
        for _,y,_ in data.values():
            if set(y[mask])!={0,1} or set(y[val])!={0,1}:
                raise ValueError('Each A training/validation fold needs both classes')
        folds.append((np.flatnonzero(mask),val))
    scores=[]
    for epochs in spec['epoch_candidates']:
        candidate=dict(epochs=epochs,folds=[],variant_mean_f1={})
        for variant,(x,y,_) in data.items():
            per_fold=[]
            for fold,(indices,validation) in enumerate(folds):
                model=WindowMLP(variant,{**settings,'epochs':epochs}).fit(x[indices],y[indices])
                metrics=classification_metrics(y[validation],model.predict(x[validation]))
                per_fold.append(metrics['f1'])
                candidate['folds'].append(dict(variant=variant,fold=fold,
                    training_indices=indices.tolist(),validation_indices=validation.tolist(),
                    metrics=metrics,scaler_mean=model.scaler.mean_.tolist()))
            candidate['variant_mean_f1'][variant]=float(np.mean(per_fold))
        candidate['paired_mean_f1']=float(np.mean(list(candidate['variant_mean_f1'].values())))
        scores.append(candidate)
    chosen=max(scores,key=lambda r:(r['paired_mean_f1'],-r['epochs']))
    selected={**config,'classifier':{**settings,'epochs':chosen['epochs']}}
    selected_path=output/'selected-config.yaml'
    selected_path.write_text(yaml.safe_dump(selected,sort_keys=False))
    result={}
    for variant,manifest in (('baseline',raw),('enhanced',augmented)):
        path=output/f'a-repaired-{variant}.joblib'
        metadata=train(manifest,selected_path,variant,path)
        saved=joblib.load(path)['model']
        x,y,_=data[variant]
        np.testing.assert_array_equal(saved.predict_proba(x),
            WindowMLP(variant,selected['classifier']).fit(x,y).predict_proba(x))
        result[variant]=dict(artifact=str(path.resolve()),sha256=sha256(path),
                             diagnostics=metadata['training_diagnostics'])
    report=dict(created_at_utc=datetime.now(timezone.utc).isoformat(),
        scope='A-only repair; no B data loaded and no slides modified',
        config_sha256=sha256(config_path),source_manifest_sha256=sha256(source),
        label_policy=reconstructed['label_policy'],corrected_positive_windows=reconstructed['positive_windows'],
        original=original,original_on_corrected_labels=original_on_corrected,
        epoch_validation=scores,selected_epochs=chosen['epochs'],
        selection='Highest paired mean F1 over the fixed blocked A folds, lower epochs on ties',
        validation_limit='Internal temporal blocks from one previously used A training capture; not independent validation or a new test',
        repaired=result,
        warning='Feature/label overlap remains. These new models have no fresh B evaluation. Do not combine new fit metrics with old B scores.')
    (output/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session',required=True)
    parser.add_argument('--config',dest='config_path',required=True)
    parser.add_argument('--markov',required=True)
    parser.add_argument('--baseline',required=True)
    parser.add_argument('--enhanced',required=True)
    parser.add_argument('--enhanced-manifest',required=True)
    parser.add_argument('--output',required=True)
    report=repair(**vars(parser.parse_args()))
    print(json.dumps(dict(selected_epochs=report['selected_epochs'],
        models={v:r['diagnostics']['metrics'] for v,r in report['repaired'].items()}),indent=2))


if __name__=='__main__':
    main()
