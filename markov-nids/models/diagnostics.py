"""Training-only fit checks; never choose thresholds from evaluation data."""
from collections import defaultdict

import numpy as np

from evaluation.metrics import classification_metrics


def training_diagnostics(model, x, y):
    probability = model.predict_proba(x)
    pred = model.predict(x)
    groups = defaultdict(list)
    for i,row in enumerate(x):
        groups[tuple(float(v) for v in row)].append(i)
    conflicts = []
    unavoidable = 0
    for values,indices in groups.items():
        labels,counts = np.unique(y[indices],return_counts=True)
        if len(labels) > 1:
            unavoidable += int(counts.min())
            conflicts.append(dict(features=list(values),indices=indices,
                                  labels=y[indices].astype(int).tolist()))
    metrics = classification_metrics(y,pred)
    warnings = []
    if conflicts:
        warnings.append('Identical inputs have opposite labels; perfect training classification is impossible')
    if metrics['recall'] < 1:
        warnings.append('Training positives remain missed; inspect feature ambiguity and fit before transfer claims')
    history = model.loss_history
    return dict(metrics=metrics, positive_windows=int(np.sum(y==1)),
                true_positives=int(np.sum((y==1)&(pred==1))),
                false_positives=int(np.sum((y==0)&(pred==1))),
                conflicting_inputs=conflicts, minimum_unavoidable_errors=unavoidable,
                maximum_possible_training_accuracy=1-unavoidable/len(y),
                first_epoch_loss=float(history[0]),last_epoch_loss=float(history[-1]),
                final_epoch_loss_change=float(history[-2]-history[-1]) if len(history)>1 else None,
                missed_positive_rows=[dict(index=int(i),features=x[i].tolist(),
                                            probability=float(probability[i]))
                                      for i in np.flatnonzero((y==1)&(pred==0))],
                warnings=warnings,
                interpretation='Training diagnostics only. Accuracy ceiling is not an F1 ceiling or evidence of generalization.')
