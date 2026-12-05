"""Exploratory per-network count scaling from benign calibration traffic.

Each network's four count features are standardized as (raw - mean) / sd,
with mean and sd computed once from that network's benign calibration capture
and then frozen. An optional sd floor (a heuristic; 1 means one count is never
worth more than one sd) guards rare counts. The Markov column is unchanged.
"""
import numpy as np

from models.data import read_dataset
from models.mlp import FEATURES, WindowMLP


class CalibrationScaler:
    def __init__(self, network, mean, sd, manifest, raw_sd=None, sd_floor=None):
        self.network, self.manifest, self.sd_floor = network, manifest, sd_floor
        self.mean, self.sd = np.asarray(mean, dtype=float), np.asarray(sd, dtype=float)
        self.raw_sd = self.sd if raw_sd is None else np.asarray(raw_sd, dtype=float)

    @classmethod
    def fit(cls, manifest_path, network, sd_floor=None):
        x, y, manifest, _ = read_dataset(manifest_path, network, 'calibration', FEATURES)
        if y.any():
            raise ValueError('Calibration scaling must use benign-only traffic')
        if sd_floor is not None and not sd_floor > 0:
            raise ValueError('sd_floor must be null or positive')
        raw_sd = x.std(axis=0)
        sd = raw_sd if sd_floor is None else np.maximum(raw_sd, sd_floor)
        if not (sd > 0).all():
            raise ValueError('Every count needs nonzero spread in calibration traffic')
        return cls(network, x.mean(axis=0), sd, manifest, raw_sd, sd_floor)

    def transform(self, x):
        x = np.array(x, dtype=float)
        x[:, :len(FEATURES)] = (x[:, :len(FEATURES)] - self.mean) / self.sd
        return x

    def describe(self):
        return dict(network=self.network, features=list(FEATURES), mean=self.mean.tolist(), sd=self.sd.tolist(),
                    raw_sd=self.raw_sd.tolist(), sd_floor=self.sd_floor,
                    calibration_run_ids=self.manifest['run_ids'], calibration_sha256=self.manifest['sha256'])


class IdentityScaler:
    """Stands in for WindowMLP's A-fitted StandardScaler: inputs pass unchanged."""

    def fit_transform(self, x):
        return np.asarray(x, dtype=np.float64)

    def transform(self, x):
        return np.asarray(x, dtype=np.float64)


class CalibratedMLP(WindowMLP):
    """WindowMLP for calibration-scaled counts, which can be negative.

    With internal_scaler=False the A-fitted StandardScaler is replaced by an
    identity, so the network-specific calibration z-scores enter the MLP
    exactly, and the Markov column enters as the raw score -ln P(s_t | s_{t-1}).
    The default keeps the internal scaler, as in the earlier exploratory runs.
    """

    def __init__(self, variant, settings, internal_scaler=True):
        super().__init__(variant, settings)
        self.internal_scaler = internal_scaler
        if not internal_scaler:
            self.scaler = IdentityScaler()

    def _matrix(self, x):
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != len(self.features) or not len(x):
            raise ValueError(f"Expected nonempty matrix with {len(self.features)} columns")
        if not np.isfinite(x).all():
            raise ValueError("Features must be finite")
        return x
