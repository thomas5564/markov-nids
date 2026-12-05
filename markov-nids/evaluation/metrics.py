"""Binary scan detection metrics; a scan is the positive class."""
import numpy as np
from sklearn.metrics import precision_recall_fscore_support


def classification_metrics(labels, predictions):
    labels, predictions = np.asarray(labels), np.asarray(predictions)
    if labels.ndim != 1 or predictions.shape != labels.shape or not len(labels):
        raise ValueError("Expected equally sized nonempty label vectors")
    if not set(labels.tolist()).issubset({0, 1}) or not set(predictions.tolist()).issubset({0, 1}):
        raise ValueError("Labels and predictions must be binary")
    precision, recall, f1, _ = precision_recall_fscore_support(
        labels, predictions, average="binary", zero_division=0,
    )
    return {"f1": float(f1), "precision": float(precision), "recall": float(recall)}
