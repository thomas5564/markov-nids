"""Shared deterministic CPU MLP and fixed training-set scaling."""
from __future__ import annotations

import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

FEATURES = (
    "connection_attempt_count", "distinct_destination_port_count",
    "completed_handshake_count", "rejected_attempt_count",
)
MARKOV_FEATURE = "markov_abnormality"


def feature_names(variant):
    if variant not in ("baseline", "enhanced"):
        raise ValueError("variant must be baseline or enhanced")
    return FEATURES + ((MARKOV_FEATURE,) if variant == "enhanced" else ())


class WindowMLP:
    """Binary scan classifier. fit() accepts training data only.

    SGD uses a constant learning rate and no momentum. partial_fit performs
    exactly one epoch, avoiding early stopping or implicit validation splits.
    """

    def __init__(self, variant, settings):
        self.features = feature_names(variant)
        self.variant = variant
        self.settings = dict(settings)
        self.scaler = StandardScaler()
        self.classifier = MLPClassifier(
            hidden_layer_sizes=tuple(settings["hidden_layer_sizes"]),
            activation=settings["activation"], solver="sgd",
            learning_rate="constant", learning_rate_init=settings["learning_rate"],
            momentum=0.0, nesterovs_momentum=False,
            alpha=settings["alpha"], batch_size=settings["batch_size"],
            random_state=settings["seed"], shuffle=True,
            early_stopping=False,
        )
        self.loss_history = []
        self.fitted = False
        if not 0 < settings["threshold"] < 1:
            raise ValueError("threshold must be between zero and one")
        if settings["epochs"] < 1 or settings["learning_rate"] <= 0:
            raise ValueError("epochs and learning rate must be positive")
        if settings["batch_size"] < 1 or not settings["hidden_layer_sizes"]:
            raise ValueError("batch size and hidden layers must be nonempty/positive")

    def _matrix(self, x):
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != len(self.features) or not len(x):
            raise ValueError(f"Expected nonempty matrix with {len(self.features)} columns")
        if not np.isfinite(x).all() or (x < 0).any():
            raise ValueError("Features must be finite and nonnegative")
        return x

    def fit(self, x, y):
        if self.fitted:
            raise ValueError("Create a fresh model for a new training run")
        x = self._matrix(x)
        y = np.asarray(y)
        if y.ndim != 1 or len(y) != len(x) or set(y.tolist()) != {0, 1}:
            raise ValueError("Training labels must contain both binary classes 0 and 1")
        scaled = self.scaler.fit_transform(x)
        # Avoid sklearn's small-dataset batch-size warning without changing epochs.
        self.classifier.batch_size = min(self.settings["batch_size"], len(x))
        for _ in range(self.settings["epochs"]):
            self.classifier.partial_fit(scaled, y, classes=np.array([0, 1]))
            self.loss_history.append(float(self.classifier.loss_))
        self.fitted = True
        return self

    def predict_proba(self, x):
        if not self.fitted:
            raise ValueError("Model is not trained")
        return self.classifier.predict_proba(self.scaler.transform(self._matrix(x)))[:, 1]

    def predict(self, x):
        return (self.predict_proba(x) >= self.settings["threshold"]).astype(int)
