# VM-only A calibration and models

Verified the imported `data/a-vm-calibration-001`: all source hashes match;
independent finalization reproduces sorted capture, raw windows and labeled CSV
byte-for-byte. Original Ubuntu paths remain preserved and were mapped explicitly
to local files for verification. Evidence:
`data/processed/a-vm-calibration-001-verification.json`.

Calibration has 78 full benign windows, no scheduled scans, 1,598 clock samples
and maximum measured clock error 0.001228 seconds. Benign status is supported by
the controlled acquisition declaration and empty scan schedule.

Fitted `models/artifacts/a-vm-markov-001.json` using only calibration: 77 transitions,
alpha 1. Augmented training is `data/processed/a-vm-training-001-augmented.json`.
Both MLPs use the verified A mixed capture: 94 windows, 74 negative and 20 positive.
Calibration and training frozen configs match. Architecture [32,16], 50 epochs,
batch32, learning rate0.01, seed631 and threshold0.5 are unchanged. Scaling is fitted
only on A training. Old pilot artifacts are preserved.

| Model | Training precision | Training recall | Training F1 |
|---|---:|---:|---:|
| Baseline | 0.8333 | 0.2500 | 0.3846 |
| Enhanced | 1.0000 | 0.5000 | 0.6667 |

These are training fit diagnostics, not cross-network evaluation. Both models
miss training positives. No B data was used and no hyperparameters were adjusted.
Saved model reloads reproduce these metrics and finite predictions.

Model files: `models/artifacts/a-vm-baseline-001.joblib` and
`models/artifacts/a-vm-enhanced-001.joblib`, each with a full metadata sidecar.
Summary: `experiments/results/a-vm-training-001/summary.json`.

Next: separate A-only validation for any model selection, and separate VM-only
B calibration, adaptation and fresh evaluation. Keep full-window policy and
capture path consistent; freeze settings before examining B evaluation results.
Do not pool old Mac/uplink0 pilots with this phase.
