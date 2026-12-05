# Shared benign calibration for count scaling and Markov (exploratory)

> **Correction (supersedes this document).** This run fed the calibration z-scores
> through the MLP's own A-fitted StandardScaler as a second stage. The intended
> pipeline replaces that scaler entirely. The corrected run is in
> `docs/calibrated_stats.md`, in the section "Direct calibration normalization
> (no A-fitted scaler)". These results are kept for the record but should not be
> cited.


This is a fairer comparison than the primary protocol, because both MLPs receive
the same benign calibration information. For each network, one benign calibration
capture supplies both the count scaling and the Markov transition matrix. The B
evaluation captures had already been inspected, so the results are exploratory and
do not replace `fresh-b-replication-001`.

## Method

1. **One calibration capture per network.**
   - A: `a-vm-calibration-001` (78 windows).
   - B: `b-vm-calibration-001` (102 windows).

   Both are benign-only. All calibration statistics are computed from these
   captures and frozen before any training or evaluation data is loaded.
2. **Count scaling, applied the same way for both models:**

   z = (x − mean_benign) / max(sd_benign, 1)

   - A training windows use A's statistics.
   - B adaptation and evaluation windows use B's statistics.
   - **The sd floor of 1 is a heuristic, fixed before running.** Counts are
     integers, so one event is never worth more than one standard deviation. It
     was not tuned on the evaluation captures.
3. **Markov model.** The 81-state transition matrix with add-one smoothing,
   estimated from the same capture. The existing `a-vm-markov-001.json` and
   `b-vm-markov-001.json` were built from exactly these captures. The script
   asserts that each model's calibration run ID and SHA-256 match the scaling
   capture.
4. **Models:**
   - The baseline uses the four scaled counts.
   - The enhanced model uses the four scaled counts plus the original H = 1
     Markov score.
   - Everything else is unchanged: hidden layers 32/16 with ReLU, 2000 epochs,
     learning rate 0.01, batch size 32, L2 0.0001, seed 631, threshold 0.5. The
     data is unchanged too: the 94 A training windows, the B adaptation capture
     and the three B evaluation captures. The predefined fine-tuning was also
     kept: 0/1/5/10/25%, 5 epochs, learning rate 0.001, balanced sampling.
   - The models' internal StandardScaler, fit on A training, still runs after
     this step. It is a fixed affine map applied to both networks alike.

### Calibration statistics

| Network | Statistic | Attempts | Ports | Handshakes | Rejects |
|---|---|---:|---:|---:|---:|
| A | Mean | 34.92 | 1.87 | 34.71 | 0.22 |
| A | Raw sd | 42.22 | 1.37 | 42.01 | 0.52 |
| A | Used sd (floor 1) | 42.22 | 1.37 | 42.01 | **1.00** |
| B | Mean | 6.48 | 0.99 | 6.44 | 0.04 |
| B | Raw sd | 7.77 | 0.99 | 7.72 | 0.19 |
| B | Used sd (floor 1) | 7.77 | **1.00** | 7.72 | **1.00** |

The floor changes only rejects on both networks, and ports on B (0.99 → 1.00).

### Separation checks

These are recorded in `summary.json` as `separation_checks`.

- **Benign-only.** Both calibration captures are checked to have no scan labels.
- **Disjoint from labeled data.** Each calibration capture is disjoint, by run ID
  and SHA-256, from every labeled capture it is used with. A calibration
  (`a-vm-calibration-001`) is disjoint from A training (`a-vm-training-001`).
  B calibration (`b-vm-calibration-001`) is disjoint from B adaptation
  (`b-balanced-adaptation-002`) and from each B evaluation capture
  (`b-fresh-evaluation-001` to `003`).
- **Same capture for scaling and Markov.** The Markov models used for A
  training and for all B data were estimated from the same capture as the
  scaler.
- **No evaluation data in calibration.** None of the calibration statistics come
  from evaluation data. The scalers read only the calibration manifests, and the
  Markov models are fixed artifacts built from those same manifests.

## Results (0% adaptation)

| Capture | Scaling | Model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | A-fixed (original) | Baseline | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 1 | A-fixed (original) | Enhanced | 0.846 | 0.733 | 0.786 | 11 | 2 | 78 | 4 |
| 1 | Shared calibration | Baseline | 1.000 | 0.400 | 0.571 | 6 | 0 | 80 | 9 |
| 1 | Shared calibration | Enhanced | 0.727 | 0.533 | 0.615 | 8 | 3 | 77 | 7 |
| 2 | A-fixed (original) | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | A-fixed (original) | Enhanced | 0.867 | 0.867 | 0.867 | 13 | 2 | 69 | 2 |
| 2 | Shared calibration | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | Shared calibration | Enhanced | 1.000 | 0.867 | 0.929 | 13 | 0 | 71 | 2 |
| 3 | A-fixed (original) | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | A-fixed (original) | Enhanced | 1.000 | 0.737 | 0.848 | 14 | 0 | 75 | 5 |
| 3 | Shared calibration | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | Shared calibration | Enhanced | 0.923 | 0.632 | 0.750 | 12 | 1 | 74 | 7 |

Pooled over the three captures:

| Scaling | Model | TP | FP | TN | FN | Precision | Recall | F1 | Mean per-capture F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A-fixed (original) | Baseline | 26 | 2 | 224 | 23 | 0.929 | 0.531 | 0.675 | 0.670 |
| A-fixed (original) | Enhanced | 38 | 4 | 222 | 11 | 0.905 | 0.776 | 0.835 | 0.834 |
| Shared calibration | Baseline | 26 | 0 | 226 | 23 | 1.000 | 0.531 | 0.693 | 0.687 |
| Shared calibration | Enhanced | 33 | 4 | 222 | 16 | 0.892 | 0.673 | 0.767 | 0.765 |

**Fine-tuning.** It changed no predictions except one window for the
shared-calibration enhanced model on capture 2 at 25% (F1 0.929 → 0.897).
Every fraction is in `metrics.csv`.

## Observations (exploratory)

- **The baseline improves slightly with shared calibration.** Its two false
  positives disappear (precision 0.929 → 1.000), but it finds exactly the same
  26 scan windows, so recall is unchanged at 0.531. Scaling attempts and
  handshakes relative to B's quiet traffic did not recover the missed scans.
- **The enhanced model drops** from mean F1 0.834 to 0.765. It finds 33 scan
  windows instead of 38, while false positives stay at 4.
- **The Markov feature still improves on the baseline when both share the same
  B calibration.** Mean F1 rises by +0.078 (0.687 → 0.765) and pooled F1 by
  +0.074. Recall rises from 0.531 to 0.673, at the cost of 4 false positives.
  The gain is smaller than with A-fixed scaling (+0.164), but positive on every
  capture: +0.044 on capture 1, +0.129 on capture 2 and +0.060 on capture 3.
- With the floor, the false alarms seen with plain calibration scaling (a single
  benign reject scaling to about 5) are gone. That earlier run is
  `docs/CALIBRATION_SCALING_EXPLORATORY_001.md`, with baseline FP 12.
- These numbers come from one seed and three small captures that had already
  been inspected. The differences between scaling schemes amount to a few
  windows per capture. This run shows that the Markov advantage holds when both
  models share the same benign calibration information. It does not identify a
  better scaling scheme.

## Artifacts

- Code:
  - `models/calibration_scaling.py`: `CalibrationScaler` with `sd_floor`, and
    `CalibratedMLP`.
  - `experiments/analyze_calibration_scaling.py`: adds `--plan` and
    `--output`, the shared-capture assertions and the separation checks.
- Config: `calibration_scaling.sd_floor` in `config.yaml`, which defaults to
  `null`. The primary protocol is unchanged.
- Plan: `experiments/plans/shared-calibration-001/`. `config.yaml` sets
  `sd_floor: 1.0`. `plan.json` holds the hashes, protocol and floor rationale.
- Results: `experiments/results/shared-calibration-exploratory-001/`. This holds
  `comparison.csv`, `metrics.csv`, both models with their scaling statistics,
  per-capture predictions, and `summary.json` with the calibration statistics
  and separation checks.
- Tests: `tests/test_calibration_scaling.py`. All 116 tests pass.
- Frozen primary artifacts and reused inputs are hash-checked before and after
  the run.
- To rerun, use this command from `markov-nids`:

  ```bash
  PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_calibration_scaling \
    --plan experiments/plans/shared-calibration-001 --output <new directory>
  ```
