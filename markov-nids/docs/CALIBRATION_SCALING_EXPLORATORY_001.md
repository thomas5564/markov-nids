# Calibration scaling: both models calibrated to their own network (exploratory)

In the primary protocol, the four count features are scaled with statistics from
Network A training, while only the enhanced model's Markov score is calibrated to
B. This experiment lets **both** models calibrate to B. Each count is scaled as
(raw − mean) / sd, using the benign calibration capture of the network the
window comes from. The B evaluation captures had already been inspected, so the
results are exploratory and do not replace `fresh-b-replication-001`.

## Method

- **Scaling statistics.** These are computed once from each network's benign
  calibration capture and then frozen. These are the same captures used to build
  the Markov models. They are unlabeled, benign-only, and separate from the
  training and evaluation data.

  | Calibration capture | Attempts mean / sd | Ports mean / sd | Handshakes mean / sd | Rejects mean / sd |
  |---|---|---|---|---|
  | A: `a-vm-calibration-001` (78 windows) | 34.92 / 42.22 | 1.87 / 1.37 | 34.71 / 42.01 | 0.22 / 0.52 |
  | B: `b-vm-calibration-001` (102 windows) | 6.48 / 7.77 | 0.99 / 0.99 | 6.44 / 7.72 | 0.04 / 0.19 |

- **Which statistics scale what.** A training windows are scaled with A's
  statistics. B adaptation and evaluation windows are scaled with B's.
- **The rest of the pipeline is unchanged.**
  - The model's internal StandardScaler, fit on A training, still runs after
    this step. It is a fixed affine map, applied to both networks alike.
  - The Markov score is the original latest-transition score from the original
    A and B models.
  - Both models were retrained with the original settings: hidden layers 32/16,
    2000 epochs, learning rate 0.01, seed 631, threshold 0.5. They used the same
    94 A training windows.
  - Fine-tuning followed the predefined protocol: 0/1/5/10/25%, 5 epochs,
    learning rate 0.001, balanced sampling. It changed no predictions for either
    model.
- **The A-fixed rows** come from the frozen `fresh-b-replication-001` results.

## Results (0% adaptation)

| Capture | Scaling | Model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | A-fixed | Baseline | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 1 | A-fixed | Enhanced | 0.846 | 0.733 | 0.786 | 11 | 2 | 78 | 4 |
| 1 | Calibration | Baseline | 0.600 | 0.400 | 0.480 | 6 | 4 | 76 | 9 |
| 1 | Calibration | Enhanced | 0.727 | 0.533 | 0.615 | 8 | 3 | 77 | 7 |
| 2 | A-fixed | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | A-fixed | Enhanced | 0.867 | 0.867 | 0.867 | 13 | 2 | 69 | 2 |
| 2 | Calibration | Baseline | 0.667 | 0.667 | 0.667 | 10 | 5 | 66 | 5 |
| 2 | Calibration | Enhanced | 0.867 | 0.867 | 0.867 | 13 | 2 | 69 | 2 |
| 3 | A-fixed | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | A-fixed | Enhanced | 1.000 | 0.737 | 0.848 | 14 | 0 | 75 | 5 |
| 3 | Calibration | Baseline | 0.769 | 0.526 | 0.625 | 10 | 3 | 72 | 9 |
| 3 | Calibration | Enhanced | 0.923 | 0.632 | 0.750 | 12 | 1 | 74 | 7 |

Pooled over the three captures:

| Scaling | Model | TP | FP | TN | FN | Precision | Recall | F1 | Mean per-capture F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A-fixed | Baseline | 26 | 2 | 224 | 23 | 0.929 | 0.531 | 0.675 | 0.670 |
| A-fixed | Enhanced | 38 | 4 | 222 | 11 | 0.905 | 0.776 | 0.835 | 0.834 |
| Calibration | Baseline | 26 | 12 | 214 | 23 | 0.684 | 0.531 | 0.598 | 0.591 |
| Calibration | Enhanced | 33 | 6 | 220 | 16 | 0.846 | 0.673 | 0.750 | 0.744 |

## What happened

- **Calibration scaling made both models worse.** Neither model gained recall.
  The baseline found exactly the same 26 scan windows, and the enhanced model
  found 5 fewer. The baseline also raised 10 more false alarms.
- **Every new baseline false alarm is a benign B window with 1–2 rejected
  connections**, usually with 3 distinct ports. For example, 23 attempts,
  3 ports, 22 handshakes and 1 reject.
- **The cause is the tiny reject sd in B's calibration capture.** Only 4 of its
  102 windows had any reject, so the sd is 0.19.
  - On B's scale, a single reject becomes (1 − 0.04) / 0.19 ≈ **5.0**.
  - On A's scale, a single reject is only about 1.5. A training scan windows
    usually have 3–6 rejects, which scale to about 5.4–11.
  - So one ordinary benign reject on B looks like a scan to a model trained on
    A. The calibration capture was too short to estimate how often benign B
    traffic produces rejects.
- **The Markov feature still helps under calibration scaling.** Mean F1 rises
  from 0.591 to 0.744, and pooled F1 from 0.598 to 0.750. With both models
  calibrated to B, the Markov score still adds 7 true positives and removes
  6 false positives. It just doesn't reach the A-fixed enhanced model's 0.834.

## Interpretation (exploratory)

- With these calibration captures, plain (raw − mean) / sd scaling per network
  is not a fair upgrade for the baseline. It is worse than A-fixed scaling,
  because B's rare-count statistics come from too little data.
- The Markov advantage holds in both scaling schemes: +0.164 mean F1 with
  A-fixed scaling and +0.153 with calibration scaling. That makes the main
  finding look less like an artifact of giving only the enhanced model B
  information.
- A longer B calibration period, or a scaling method that is less sensitive to
  rare counts, would be needed to give the baseline a stronger B-calibrated
  version. Any such method has to be chosen on A or separate B validation data,
  not on these captures.
- This is one seed and three small, already-inspected captures.

## Checks

- Hashes of every reused input, the frozen primary results and the calibration
  captures were verified before and after the run.
- The calibration captures are checked as benign-only and as disjoint from the A
  training data, the B adaptation data and each B evaluation capture.
- The A training counts and labels are identical for the two variants.
- The test suite passes (115 tests). That includes
  `tests/test_calibration_scaling.py`, which checks the scaling formula, the
  unchanged Markov column, the rejection of labeled or zero-spread calibration
  data, and that negative inputs are accepted.

## Artifacts

- Code: `models/calibration_scaling.py` (`CalibrationScaler`, `CalibratedMLP`)
  and `experiments/analyze_calibration_scaling.py`.
- Config: `calibration_scaling` in `config.yaml`. It is `enabled: false`, so the
  primary protocol is unchanged.
- Plan: `experiments/plans/calibration-scaling-001/` (`config.yaml`, `plan.json`).
- Results: `experiments/results/calibration-scaling-exploratory-001/`. This holds
  `comparison.csv` (four arms per capture), `metrics.csv` (all fractions), both
  models with their scaling statistics, per-capture predictions and
  `summary.json`.
- Rerun with `PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_calibration_scaling`
  from `markov-nids`. It refuses to overwrite an existing output directory.
