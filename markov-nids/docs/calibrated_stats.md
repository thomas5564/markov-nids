# Shared benign calibration for count scaling and Markov (exploratory)

> **Correction (supersedes the two sections below).** Both the single shared-calibration
> run and the H = 1–10 sweep below fed the calibration z-scores through the MLP's own
> A-fitted StandardScaler as a second stage. The intended pipeline replaces that scaler
> entirely. The corrected run is in the section "Direct calibration normalization
> (no A-fitted scaler)", and the corrected sweep is in the last section. The
> earlier results are kept for the record but should not be cited.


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

---

# Sweep: Markov history H = 1–10 and fine-tuning rate under shared calibration (exploratory)

This sweep keeps the shared-calibration scaling above:
z = (x − mean_benign) / max(sd_benign, 1), using the same A and B calibration
captures and the same fixed Markov models.

Two things vary:
- **Markov history H.** The enhanced feature is the **sum of the last H window
  scores** m_i = −ln P(s_i | s_{i−1}), including the current window. H = 1 is
  the original score. The first window of a capture keeps the ln 81
  initialization value. The augmented data is reused from the A-fixed history
  sweep (`markov-rolling-sum-{H}w-exploratory-001`), because the Markov feature
  does not depend on count scaling.
- **Fine-tuning learning-rate multiplier.** The multipliers are 0.1 (the
  protocol, learning rate 0.001), 1.0 (0.01) and 10.0 (0.1), matching
  `higher-rate-exploratory-001` and `-002`. Each multiplier ran at the
  predefined fractions 0/1/5/10/25%, for 5 epochs with balanced sampling.

The rest is unchanged: seed 631, threshold 0.5, the same data, and a retrain
of both models for each H. The baseline does not use the Markov feature, so it
is identical for every H. H = 1 reproduces the single shared-calibration run
above exactly. All results are exploratory, because the B evaluation captures
were already inspected, and nothing here was used to choose settings.

## Results at 0% adaptation

Mean F1 is the mean over the three captures. "A-fixed enhanced" is the same H
from the earlier A-fixed sweep (`docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md`).

| H | Enhanced F1, captures 1 / 2 / 3 | Enhanced mean F1 | Shared baseline mean F1 | Markov gain | A-fixed enhanced mean F1 |
|---|---|---:|---:|---:|---:|
| 1 | 0.615 / 0.929 / 0.750 | 0.765 | 0.687 | +0.078 | 0.834 |
| 2 | 0.690 / 0.875 / 0.857 | **0.807** | 0.687 | +0.120 | 0.825 |
| 3 | 0.690 / 0.828 / 0.824 | 0.780 | 0.687 | +0.093 | 0.845 |
| 4 | 0.640 / 0.741 / 0.688 | 0.689 | 0.687 | +0.002 | 0.807 |
| 5 | 0.583 / 0.800 / 0.690 | 0.691 | 0.687 | +0.004 | 0.717 |
| 6 | 0.609 / 0.846 / 0.643 | 0.699 | 0.687 | +0.012 | 0.663 |
| 7 | 0.476 / 0.750 / 0.593 | 0.606 | 0.687 | −0.081 | 0.670 |
| 8 | 0.476 / 0.696 / 0.593 | 0.588 | 0.687 | −0.099 | 0.670 |
| 9 | 0.476 / 0.571 / 0.593 | 0.547 | 0.687 | −0.140 | 0.670 |
| 10 | 0.476 / 0.750 / 0.593 | 0.606 | 0.687 | −0.081 | 0.670 |

Shared-calibration baseline at every H: captures 0.571 / 0.800 / 0.690. Pooled
it is TP 26, FP 0, TN 226, FN 23, with precision 1.000, recall 0.531 and
F1 0.693.

Pooled enhanced results at 0%:

| H | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 33 | 4 | 222 | 16 | 0.892 | 0.673 | 0.767 |
| 2 | 39 | 8 | 218 | 10 | 0.830 | 0.796 | 0.812 |
| 3 | 36 | 7 | 219 | 13 | 0.837 | 0.735 | 0.783 |
| 4 | 29 | 6 | 220 | 20 | 0.829 | 0.592 | 0.690 |
| 5 | 27 | 2 | 224 | 22 | 0.931 | 0.551 | 0.692 |
| 6 | 27 | 1 | 225 | 22 | 0.964 | 0.551 | 0.701 |
| 7 | 22 | 1 | 225 | 27 | 0.957 | 0.449 | 0.611 |
| 8 | 21 | 1 | 225 | 28 | 0.955 | 0.429 | 0.592 |
| 9 | 19 | 1 | 225 | 30 | 0.950 | 0.388 | 0.551 |
| 10 | 22 | 1 | 225 | 27 | 0.957 | 0.449 | 0.611 |

Enhanced results per capture at 0%:

| H | Capture | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0.727 | 0.533 | 0.615 | 8 | 3 | 77 | 7 |
| 1 | 2 | 1.000 | 0.867 | 0.929 | 13 | 0 | 71 | 2 |
| 1 | 3 | 0.923 | 0.632 | 0.750 | 12 | 1 | 74 | 7 |
| 2 | 1 | 0.714 | 0.667 | 0.690 | 10 | 4 | 76 | 5 |
| 2 | 2 | 0.824 | 0.933 | 0.875 | 14 | 3 | 68 | 1 |
| 2 | 3 | 0.938 | 0.789 | 0.857 | 15 | 1 | 74 | 4 |
| 3 | 1 | 0.714 | 0.667 | 0.690 | 10 | 4 | 76 | 5 |
| 3 | 2 | 0.857 | 0.800 | 0.828 | 12 | 2 | 69 | 3 |
| 3 | 3 | 0.933 | 0.737 | 0.824 | 14 | 1 | 74 | 5 |
| 4 | 1 | 0.800 | 0.533 | 0.640 | 8 | 2 | 78 | 7 |
| 4 | 2 | 0.833 | 0.667 | 0.741 | 10 | 2 | 69 | 5 |
| 4 | 3 | 0.846 | 0.579 | 0.688 | 11 | 2 | 73 | 8 |
| 5 | 1 | 0.778 | 0.467 | 0.583 | 7 | 2 | 78 | 8 |
| 5 | 2 | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 5 | 3 | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 6 | 1 | 0.875 | 0.467 | 0.609 | 7 | 1 | 79 | 8 |
| 6 | 2 | 1.000 | 0.733 | 0.846 | 11 | 0 | 71 | 4 |
| 6 | 3 | 1.000 | 0.474 | 0.643 | 9 | 0 | 75 | 10 |
| 7 | 1 | 0.833 | 0.333 | 0.476 | 5 | 1 | 79 | 10 |
| 7 | 2 | 1.000 | 0.600 | 0.750 | 9 | 0 | 71 | 6 |
| 7 | 3 | 1.000 | 0.421 | 0.593 | 8 | 0 | 75 | 11 |
| 8 | 1 | 0.833 | 0.333 | 0.476 | 5 | 1 | 79 | 10 |
| 8 | 2 | 1.000 | 0.533 | 0.696 | 8 | 0 | 71 | 7 |
| 8 | 3 | 1.000 | 0.421 | 0.593 | 8 | 0 | 75 | 11 |
| 9 | 1 | 0.833 | 0.333 | 0.476 | 5 | 1 | 79 | 10 |
| 9 | 2 | 1.000 | 0.400 | 0.571 | 6 | 0 | 71 | 9 |
| 9 | 3 | 1.000 | 0.421 | 0.593 | 8 | 0 | 75 | 11 |
| 10 | 1 | 0.833 | 0.333 | 0.476 | 5 | 1 | 79 | 10 |
| 10 | 2 | 1.000 | 0.600 | 0.750 | 9 | 0 | 71 | 6 |
| 10 | 3 | 1.000 | 0.421 | 0.593 | 8 | 0 | 75 | 11 |

## Fine-tuning results

Mean F1 over the three captures at each adaptation fraction.

Baseline (the same for every H):

| Multiplier (learning rate) | 0% | 1% | 5% | 10% | 25% |
|---|---:|---:|---:|---:|---:|
| 0.1 (0.001, protocol) | 0.687 | 0.687 | 0.687 | 0.687 | 0.687 |
| 1.0 (0.01) | 0.687 | 0.687 | 0.687 | 0.687 | 0.678 |
| 10.0 (0.1) | 0.687 | 0.672 | 0.660 | 0.679 | 0.620 |

Enhanced:

| H | Multiplier | 0% | 1% | 5% | 10% | 25% |
|---|---|---:|---:|---:|---:|---:|
| 1 | 0.1 | 0.765 | 0.765 | 0.765 | 0.765 | 0.754 |
| 1 | 1.0 | 0.765 | 0.698 | 0.741 | 0.754 | 0.729 |
| 1 | 10.0 | 0.765 | 0.774 | 0.670 | 0.665 | 0.651 |
| 2 | 0.1 | 0.807 | 0.807 | 0.807 | 0.807 | 0.807 |
| 2 | 1.0 | 0.807 | 0.800 | 0.815 | 0.807 | 0.815 |
| 2 | 10.0 | 0.807 | 0.493 | 0.713 | 0.771 | 0.709 |
| 3 | 0.1 | 0.780 | 0.765 | 0.793 | 0.793 | 0.793 |
| 3 | 1.0 | 0.780 | 0.667 | 0.801 | 0.820 | 0.823 |
| 3 | 10.0 | 0.780 | 0.560 | 0.679 | 0.740 | 0.678 |
| 4 | 0.1 | 0.689 | 0.689 | 0.689 | 0.696 | 0.696 |
| 4 | 1.0 | 0.689 | 0.632 | 0.723 | 0.742 | 0.736 |
| 4 | 10.0 | 0.689 | 0.699 | 0.686 | 0.692 | 0.668 |
| 5 | 0.1 | 0.691 | 0.681 | 0.681 | 0.681 | 0.696 |
| 5 | 1.0 | 0.691 | 0.717 | 0.725 | 0.725 | 0.725 |
| 5 | 10.0 | 0.691 | 0.670 | 0.706 | 0.730 | 0.670 |
| 6 | 0.1 | 0.699 | 0.699 | 0.699 | 0.699 | 0.699 |
| 6 | 1.0 | 0.699 | 0.706 | 0.699 | 0.715 | 0.715 |
| 6 | 10.0 | 0.699 | 0.688 | 0.691 | 0.681 | 0.686 |
| 7 | 0.1 | 0.606 | 0.629 | 0.629 | 0.629 | 0.629 |
| 7 | 1.0 | 0.606 | 0.646 | 0.629 | 0.646 | 0.646 |
| 7 | 10.0 | 0.606 | 0.581 | 0.646 | 0.679 | 0.670 |
| 8 | 0.1 | 0.588 | 0.588 | 0.588 | 0.588 | 0.588 |
| 8 | 1.0 | 0.588 | 0.608 | 0.581 | 0.614 | 0.621 |
| 8 | 10.0 | 0.588 | 0.541 | 0.607 | 0.627 | 0.657 |
| 9 | 0.1 | 0.547 | 0.568 | 0.568 | 0.568 | 0.568 |
| 9 | 1.0 | 0.547 | 0.646 | 0.606 | 0.629 | 0.646 |
| 9 | 10.0 | 0.547 | 0.546 | 0.646 | 0.655 | 0.670 |
| 10 | 0.1 | 0.606 | 0.606 | 0.606 | 0.606 | 0.606 |
| 10 | 1.0 | 0.606 | 0.663 | 0.606 | 0.629 | 0.646 |
| 10 | 10.0 | 0.606 | 0.554 | 0.663 | 0.637 | 0.700 |

Per-capture results for every H, multiplier and fraction are in each run's
`metrics.csv`.

## Observations (exploratory)

- **Short histories help most under shared calibration.** H = 2 gives the
  highest enhanced mean F1 (0.807, a gain of +0.120 over the shared baseline),
  followed by H = 3 (0.780) and H = 1 (0.765). From H = 4 to 6 the Markov
  feature adds almost nothing (+0.002 to +0.012). From H = 7 the enhanced model
  falls below the baseline: recall drops to 0.39–0.45, while precision stays
  around 0.95.
- **The pattern matches the A-fixed sweep.** Benefit at H = 1–3 and none once
  the sum spans much more than a slow scan's 3–4 windows. Under shared
  calibration, long histories actively hurt rather than matching the baseline.
- **The protocol fine-tuning rate (0.1×) barely changes anything**, as in the
  primary experiment. Mean F1 moves by at most about 0.03 across fractions.
- **Higher rates add noise, not consistent improvement.** At 1.0× the results
  are mixed: H = 3 rises to 0.82 at 10–25%, while H = 1 falls at 1%. At 10.0×
  results are erratic. For example, H = 2 drops to 0.493 at 1%, and the
  baseline degrades steadily, to 0.620 at 25%. With 2–61 adaptation rows and
  one seed, none of these fine-tuning changes is distinguishable from noise.
- **Do not use this sweep to pick a setting.** It repeatedly evaluates the same
  three inspected captures, so choosing the best H or rate here would be tuning
  on the test set. The defensible reading is that the Markov feature helps for
  short histories (H ≤ 3) under both scaling schemes, and that fine-tuning
  shows no reliable benefit at any tested rate.

## Sweep artifacts

- Plans: `experiments/plans/shared-calibration-h{1..10}-001/`. Each
  `config.yaml` is the shared-calibration config with
  `finetuning: {exploratory: true, multipliers: [0.1, 1.0, 10.0]}`. Each
  `plan.json` records H, the augmented data source and its hashes.
- Results: `experiments/results/shared-calibration-h{1..10}-exploratory-001/`.
  Each holds `metrics.csv` (every capture, multiplier and fraction),
  `comparison.csv` (shared versus A-fixed at the same H, 0%), both models with
  their scaling statistics, 0% predictions, and `summary.json` with the
  separation checks.
- Code: `experiments/analyze_calibration_scaling.py` now reads optional
  `a_augmented`, `b_augmented_dir`, `a_fixed_metrics` and
  `finetuning.multipliers` from the plan or config. The defaults reproduce the
  earlier runs.
- All 116 tests pass. Every run verified the input hashes before and after,
  checked that each calibration capture is separate from the labeled data, and
  checked that the Markov model and the scaler share the same calibration
  capture.

---

# Direct calibration normalization (no A-fitted scaler) — corrected run (exploratory)

## What was wrong and what changed

`WindowMLP` (`models/mlp.py`) always runs its own `StandardScaler`, fit on the A
training rows, on **every** input column before the classifier sees it. The
earlier shared-calibration runs fed the calibration z-scores into that scaler, so
the counts were scaled twice: first by the network-specific calibration, then by
an A-fitted affine map.

In this run, that internal scaler is **replaced by an identity**
(`CalibratedMLP(..., internal_scaler=False)` in `models/calibration_scaling.py`).
The pipeline is now:

- **Network A:** raw counts → z = (x − mean_A,benign) / max(sd_A,benign, 1) → MLP
- **Network B:** raw counts → z = (x − mean_B,benign) / max(sd_B,benign, 1) → MLP

The baseline and enhanced MLPs use exactly this normalization. There is no
second scaling stage for the counts in either model.

**The Markov score.** The internal scaler also used to standardize the Markov
column, using the mean (2.475) and sd (1.027) of the A training rows' Markov
scores. With the internal scaler removed, the enhanced MLP receives the Markov
feature exactly as defined, the raw m_t = −ln P(s_t | s_{t−1}) from the fixed
benign-calibrated model of the window's own network. The first window of each
capture gets ln 81, and the score is not scaled. It is already a log-probability
measured against the network's own benign traffic. In the primary experiment, by
contrast, the Markov column was standardized with A-training statistics like
every other input.

Everything else is unchanged:
- **Calibration statistics.** The same captures and floor as above. A: mean
  34.92 / 1.87 / 34.71 / 0.22, used sd 42.22 / 1.37 / 42.01 / 1.00. B: mean
  6.48 / 0.99 / 6.44 / 0.04, used sd 7.77 / 1.00 / 7.72 / 1.00.
- **The H = 1 Markov models** are the same as before.
- **Classifier settings** are unchanged: 32/16 ReLU, 2000 epochs, learning rate
  0.01, batch size 32, L2 0.0001, seed 631, threshold 0.5.
- **The data and the protocol fine-tuning** are also unchanged: 0/1/5/10/25%,
  learning rate 0.001, balanced sampling.
- **No sweep.** No history-length or fine-tuning-rate sweep was run.

### Verification of the inputs

- **Unit test.** `test_counts_enter_mlp_as_exact_calibration_z_scores` in
  `tests/test_calibration_scaling.py` covers both variants. It intercepts the
  arrays passed to the classifier's `partial_fit` (A training) and
  `predict_proba` (B evaluation). It asserts that the four count columns equal
  (x − mean_benign) / max(sd_benign, 1) for that network exactly, and that the
  Markov column is the raw score.
- **Real-data check on the saved model.** For `b-fresh-evaluation-001`, the
  inputs reaching the saved enhanced classifier equal the B formula exactly, and
  the Markov column equals the raw score. For example, the scan window with raw
  counts 27, 6, 18, 9 and Markov 4.522 enters as 2.640, 5.010, 1.497, 8.961, 4.522.
- **Saved models.** Both saved models use `IdentityScaler`, and
  `internal_scaler` is false in their metadata.
- **Separation checks.** These are unchanged and recorded in `summary.json`.
  Both calibration captures are benign-only and disjoint from the A training
  data, the B adaptation data and each evaluation capture. Each network's Markov
  model was estimated from the same capture as its scaler. No evaluation data
  enters any calibration statistic.

## Results (0% adaptation)

| Capture | Scaling | Model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | A-fixed (original) | Baseline | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 1 | A-fixed (original) | Enhanced | 0.846 | 0.733 | 0.786 | 11 | 2 | 78 | 4 |
| 1 | Direct calibration | Baseline | 1.000 | 0.333 | 0.500 | 5 | 0 | 80 | 10 |
| 1 | Direct calibration | Enhanced | 0.667 | 0.667 | 0.667 | 10 | 5 | 75 | 5 |
| 2 | A-fixed (original) | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | A-fixed (original) | Enhanced | 0.867 | 0.867 | 0.867 | 13 | 2 | 69 | 2 |
| 2 | Direct calibration | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | Direct calibration | Enhanced | 1.000 | 1.000 | 1.000 | 15 | 0 | 71 | 0 |
| 3 | A-fixed (original) | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | A-fixed (original) | Enhanced | 1.000 | 0.737 | 0.848 | 14 | 0 | 75 | 5 |
| 3 | Direct calibration | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | Direct calibration | Enhanced | 0.833 | 0.789 | 0.811 | 15 | 3 | 72 | 4 |

Pooled over the three captures:

| Scaling | Model | TP | FP | TN | FN | Precision | Recall | F1 | Mean per-capture F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A-fixed (original) | Baseline | 26 | 2 | 224 | 23 | 0.929 | 0.531 | 0.675 | 0.670 |
| A-fixed (original) | Enhanced | 38 | 4 | 222 | 11 | 0.905 | 0.776 | 0.835 | 0.834 |
| Direct calibration | Baseline | 25 | 0 | 226 | 24 | 1.000 | 0.510 | 0.676 | 0.663 |
| Direct calibration | Enhanced | 40 | 8 | 218 | 9 | 0.833 | 0.816 | 0.825 | 0.826 |

**Protocol fine-tuning.** It changed nothing for the baseline. For the enhanced
model it moved single windows: capture 1 at 25% goes to 0.710, and capture 3
goes to 0.800 at 1% and 0.833 at 5%. Every fraction is in `metrics.csv`.

## Observations (exploratory)

- **The Markov gain holds when both models get only network-specific
  calibration.** Mean F1 goes from 0.663 to 0.826 (+0.163) and pooled F1 from
  0.676 to 0.825. The gain is positive on every capture: +0.167, +0.200 and
  +0.121. That is about the same size as the gain in the primary A-fixed
  experiment (+0.164).
- **The baseline barely changes** compared with A-fixed scaling: mean F1 0.663
  against 0.670. It has no false alarms but still misses about half the scan
  windows (recall 0.510). Normalizing the counts against B's own benign traffic
  did not let it recover the missed scans.
- **The enhanced model trades precision for recall** compared with the A-fixed
  original. It finds 40 scan windows instead of 38 and raises 8 false alarms
  instead of 4. Pooled F1 is about the same: 0.825 against 0.835.
- **These numbers replace the two-stage results above.** The two-stage version
  gave a smaller gain (+0.078). The two runs differ in two ways: the second
  A-fitted stage on the counts, and the Markov score being standardized
  instead of raw. This run does not separate those two effects.
- This is one seed and three small captures that had already been inspected.
  It shows the Markov advantage holds under a fair, shared calibration. It does
  not show that either scaling scheme is better.

## Artifacts

- Code:
  - `models/calibration_scaling.py`: `IdentityScaler`, and
    `CalibratedMLP(internal_scaler=...)`.
  - `experiments/analyze_calibration_scaling.py`: passes
    `calibration_scaling.internal_scaler` and records it in the model metadata.
  - `config.yaml`: `calibration_scaling.internal_scaler`, default `true`. This
    keeps the earlier exploratory runs reproducible and doesn't affect the
    primary pipeline.
- Plan: `experiments/plans/shared-calibration-direct-001/`. `config.yaml` sets
  `sd_floor: 1.0` and `internal_scaler: false`. `plan.json` holds the hashes and
  the protocol.
- Results: `experiments/results/shared-calibration-direct-exploratory-001/`.
  This holds `comparison.csv`, `metrics.csv`, both models and their metadata,
  0% predictions, and `summary.json` with the calibration statistics and
  separation checks.
- Tests: 118 pass, including the new exact-input test.
- The primary experiment and its artifacts are unchanged; their hashes are
  verified before and after the run.

---

# Direct calibration sweep: Markov history H = 1–10 and fine-tuning rate (exploratory)

This replaces the two-stage sweep earlier in this file. The pipeline is the
corrected direct calibration from the previous section:

- **Counts:** they enter both MLPs as z = (x − mean_benign) / max(sd_benign, 1),
  using A's benign calibration statistics for A and B's for B. There is **no
  A-fitted StandardScaler**.
- **Markov feature:** it enters the enhanced MLP **raw**, as the sum of the last H
  window scores m_i = −ln P(s_i | s_{i−1}), including the current window. The
  first window of a capture gets the ln 81 initialization value. H = 1 is the
  original score. The fixed Markov models are the ones built from the same
  calibration captures.

The sweep varies H from 1 to 10 and the fine-tuning learning-rate multiplier:
0.1 (protocol, learning rate 0.001), 1.0 (0.01) and 10.0 (0.1). Each multiplier
ran at fractions 0/1/5/10/25%, for 5 epochs with balanced sampling.

Everything else is unchanged: seed 631, threshold 0.5, the same data, and both
models retrained for each H. The baseline doesn't use the Markov feature, so it
is identical for every H, and the script output confirms this. H = 1 reproduces
the single direct-calibration run above exactly. All results are exploratory,
because the B evaluation captures were already inspected, and nothing here was
used to choose settings.

## Results at 0% adaptation

Direct-calibration baseline at every H: F1 is 0.500 / 0.800 / 0.690 on the three
captures, mean 0.663. Pooled it is TP 25, FP 0, TN 226, FN 24, with precision
1.000, recall 0.510 and F1 0.676.

| H | Enhanced F1, captures 1 / 2 / 3 | Enhanced mean F1 | Baseline mean F1 | Markov gain |
|---|---|---:|---:|---:|
| 1 | 0.667 / 1.000 / 0.811 | **0.826** | 0.663 | +0.163 |
| 2 | 0.690 / 0.903 / 0.824 | 0.805 | 0.663 | +0.142 |
| 3 | 0.621 / 0.875 / 0.811 | 0.769 | 0.663 | +0.106 |
| 4 | 0.600 / 0.848 / 0.737 | 0.728 | 0.663 | +0.065 |
| 5 | 0.560 / 0.769 / 0.710 | 0.680 | 0.663 | +0.016 |
| 6 | 0.538 / 0.815 / 0.667 | 0.673 | 0.663 | +0.010 |
| 7 | 0.545 / 0.846 / 0.690 | 0.694 | 0.663 | +0.031 |
| 8 | 0.538 / 0.815 / 0.606 | 0.653 | 0.663 | −0.010 |
| 9 | 0.545 / 0.636 / 0.643 | 0.608 | 0.663 | −0.055 |
| 10 | 0.522 / 0.696 / 0.690 | 0.636 | 0.663 | −0.028 |

Pooled enhanced results at 0%:

| H | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 40 | 8 | 218 | 9 | 0.833 | 0.816 | 0.825 |
| 2 | 38 | 7 | 219 | 11 | 0.844 | 0.776 | 0.809 |
| 3 | 38 | 11 | 215 | 11 | 0.776 | 0.776 | 0.776 |
| 4 | 37 | 15 | 211 | 12 | 0.712 | 0.755 | 0.733 |
| 5 | 28 | 5 | 221 | 21 | 0.848 | 0.571 | 0.683 |
| 6 | 28 | 6 | 220 | 21 | 0.824 | 0.571 | 0.675 |
| 7 | 27 | 1 | 225 | 22 | 0.964 | 0.551 | 0.701 |
| 8 | 28 | 9 | 217 | 21 | 0.757 | 0.571 | 0.651 |
| 9 | 22 | 1 | 225 | 27 | 0.957 | 0.449 | 0.611 |
| 10 | 24 | 2 | 224 | 25 | 0.923 | 0.490 | 0.640 |

Enhanced results per capture at 0%:

| H | Capture | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0.667 | 0.667 | 0.667 | 10 | 5 | 75 | 5 |
| 1 | 2 | 1.000 | 1.000 | 1.000 | 15 | 0 | 71 | 0 |
| 1 | 3 | 0.833 | 0.789 | 0.811 | 15 | 3 | 72 | 4 |
| 2 | 1 | 0.714 | 0.667 | 0.690 | 10 | 4 | 76 | 5 |
| 2 | 2 | 0.875 | 0.933 | 0.903 | 14 | 2 | 69 | 1 |
| 2 | 3 | 0.933 | 0.737 | 0.824 | 14 | 1 | 74 | 5 |
| 3 | 1 | 0.643 | 0.600 | 0.621 | 9 | 5 | 75 | 6 |
| 3 | 2 | 0.824 | 0.933 | 0.875 | 14 | 3 | 68 | 1 |
| 3 | 3 | 0.833 | 0.789 | 0.811 | 15 | 3 | 72 | 4 |
| 4 | 1 | 0.600 | 0.600 | 0.600 | 9 | 6 | 74 | 6 |
| 4 | 2 | 0.778 | 0.933 | 0.848 | 14 | 4 | 67 | 1 |
| 4 | 3 | 0.737 | 0.737 | 0.737 | 14 | 5 | 70 | 5 |
| 5 | 1 | 0.700 | 0.467 | 0.560 | 7 | 3 | 77 | 8 |
| 5 | 2 | 0.909 | 0.667 | 0.769 | 10 | 1 | 70 | 5 |
| 5 | 3 | 0.917 | 0.579 | 0.710 | 11 | 1 | 74 | 8 |
| 6 | 1 | 0.636 | 0.467 | 0.538 | 7 | 4 | 76 | 8 |
| 6 | 2 | 0.917 | 0.733 | 0.815 | 11 | 1 | 70 | 4 |
| 6 | 3 | 0.909 | 0.526 | 0.667 | 10 | 1 | 74 | 9 |
| 7 | 1 | 0.857 | 0.400 | 0.545 | 6 | 1 | 79 | 9 |
| 7 | 2 | 1.000 | 0.733 | 0.846 | 11 | 0 | 71 | 4 |
| 7 | 3 | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 8 | 1 | 0.636 | 0.467 | 0.538 | 7 | 4 | 76 | 8 |
| 8 | 2 | 0.917 | 0.733 | 0.815 | 11 | 1 | 70 | 4 |
| 8 | 3 | 0.714 | 0.526 | 0.606 | 10 | 4 | 71 | 9 |
| 9 | 1 | 0.857 | 0.400 | 0.545 | 6 | 1 | 79 | 9 |
| 9 | 2 | 1.000 | 0.467 | 0.636 | 7 | 0 | 71 | 8 |
| 9 | 3 | 1.000 | 0.474 | 0.643 | 9 | 0 | 75 | 10 |
| 10 | 1 | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 10 | 2 | 1.000 | 0.533 | 0.696 | 8 | 0 | 71 | 7 |
| 10 | 3 | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |

## Fine-tuning results

Mean F1 over the three captures at each adaptation fraction. A mean of 0.000
means the fine-tuned model detected no scan windows in any capture.

Baseline (the same for every H):

| Multiplier (learning rate) | 0% | 1% | 5% | 10% | 25% |
|---|---:|---:|---:|---:|---:|
| 0.1 (0.001, protocol) | 0.663 | 0.663 | 0.663 | 0.663 | 0.663 |
| 1.0 (0.01) | 0.663 | 0.663 | 0.687 | 0.687 | 0.687 |
| 10.0 (0.1) | 0.663 | 0.811 | 0.678 | 0.660 | 0.636 |

Enhanced:

| H | Multiplier | 0% | 1% | 5% | 10% | 25% |
|---|---|---:|---:|---:|---:|---:|
| 1 | 0.1 | 0.826 | 0.822 | 0.833 | 0.826 | 0.840 |
| 1 | 1.0 | 0.826 | 0.791 | 0.844 | 0.823 | 0.842 |
| 1 | 10.0 | 0.826 | 0.466 | 0.687 | 0.472 | 0.800 |
| 2 | 0.1 | 0.805 | 0.544 | 0.826 | 0.805 | 0.802 |
| 2 | 1.0 | 0.805 | 0.299 | 0.446 | 0.814 | 0.670 |
| 2 | 10.0 | 0.805 | 0.464 | 0.472 | 0.634 | 0.479 |
| 3 | 0.1 | 0.769 | 0.472 | 0.735 | 0.769 | 0.753 |
| 3 | 1.0 | 0.769 | 0.472 | 0.417 | 0.496 | 0.670 |
| 3 | 10.0 | 0.769 | 0.000 | 0.420 | 0.000 | 0.423 |
| 4 | 0.1 | 0.728 | 0.623 | 0.697 | 0.717 | 0.681 |
| 4 | 1.0 | 0.728 | 0.000 | 0.341 | 0.394 | 0.645 |
| 4 | 10.0 | 0.728 | 0.000 | 0.253 | 0.000 | 0.654 |
| 5 | 0.1 | 0.680 | 0.647 | 0.665 | 0.681 | 0.673 |
| 5 | 1.0 | 0.680 | 0.427 | 0.414 | 0.438 | 0.650 |
| 5 | 10.0 | 0.680 | 0.111 | 0.153 | 0.000 | 0.687 |
| 6 | 0.1 | 0.673 | 0.673 | 0.651 | 0.644 | 0.673 |
| 6 | 1.0 | 0.673 | 0.230 | 0.423 | 0.436 | 0.612 |
| 6 | 10.0 | 0.673 | 0.000 | 0.000 | 0.000 | 0.624 |
| 7 | 0.1 | 0.694 | 0.721 | 0.619 | 0.596 | 0.681 |
| 7 | 1.0 | 0.694 | 0.167 | 0.477 | 0.571 | 0.639 |
| 7 | 10.0 | 0.694 | 0.000 | 0.000 | 0.000 | 0.000 |
| 8 | 0.1 | 0.653 | 0.750 | 0.588 | 0.561 | 0.671 |
| 8 | 1.0 | 0.653 | 0.042 | 0.537 | 0.491 | 0.797 |
| 8 | 10.0 | 0.653 | 0.377 | 0.000 | 0.000 | 0.000 |
| 9 | 0.1 | 0.608 | 0.694 | 0.656 | 0.555 | 0.658 |
| 9 | 1.0 | 0.608 | 0.253 | 0.606 | 0.410 | 0.493 |
| 9 | 10.0 | 0.608 | 0.000 | 0.000 | 0.000 | 0.000 |
| 10 | 0.1 | 0.636 | 0.628 | 0.634 | 0.551 | 0.658 |
| 10 | 1.0 | 0.636 | 0.493 | 0.441 | 0.408 | 0.799 |
| 10 | 10.0 | 0.636 | 0.044 | 0.000 | 0.000 | 0.000 |

Per-capture results for every H, multiplier and fraction are in each run's
`metrics.csv`.

## Observations (exploratory)

- **Without fine-tuning, H = 1 is best and the gain shrinks steadily as H
  grows.** The gain is +0.163 at H = 1, then +0.142, +0.106 and +0.065 for H = 2
  to 4. It is about +0.01 to +0.03 for H = 5 to 7, and slightly negative for
  H = 8 to 10. Recall falls from 0.82 at H = 1 to 0.45–0.57 for H ≥ 5. This
  matches the earlier sweeps: the original one-step score keeps nearly all the
  benefit, and longer sums dilute the 3–4-window slow scans.
- **Fine-tuning is unstable for H > 1, even at the protocol rate.** At 0.1×, H = 1
  stays steady (0.822–0.840), but H = 2 and 3 drop to 0.544 and 0.472 at 1%. At
  1.0× and 10.0× many enhanced models collapse, down to detecting no scan
  windows (mean F1 0.000), especially for H ≥ 3. The baseline stays within
  0.64–0.69 except for one jump to 0.811 (10.0×, 1%). With 2 adaptation rows at
  1% and one seed, that jump is noise.
- **Likely cause: the raw Markov sum is on a much larger scale than the
  counts.** Under direct calibration, the counts are z-scores, while the Markov
  sum enters raw. Its A-training mean grows with H: 2.48 (sd 1.03) at H = 1, 4.93
  at H = 2, 12.2 at H = 5, and 24.0 (sd 6.75) at H = 10. Large unscaled inputs
  make each SGD step on a few adaptation rows move the decision boundary a lot.
  This is a consequence of feeding the Markov feature raw. A version that
  standardizes the Markov sum with A-calibration statistics would be needed to
  separate this effect from H itself. That was not run.
- **The two-stage sweep earlier in this file showed the same 0% trend**, but
  stable fine-tuning, because it standardized every input. Its numbers are
  superseded.
- **Do not use this sweep to choose H or a fine-tuning rate.** It repeatedly
  evaluates the same three inspected captures. The defensible reading is that
  the original H = 1 feature gives the largest and most stable Markov gain under
  direct calibration, and that fine-tuning gives no reliable benefit.

## Sweep artifacts

- Plans: `experiments/plans/shared-calibration-direct-h{1..10}-001/`. Each
  `config.yaml` has `sd_floor: 1.0`, `internal_scaler: false` and
  `finetuning: {exploratory: true, multipliers: [0.1, 1.0, 10.0]}`.
- Results: `experiments/results/shared-calibration-direct-h{1..10}-exploratory-001/`.
  Each holds `metrics.csv`, `comparison.csv`, both models, 0% predictions, and
  `summary.json` with the calibration statistics and separation checks.
- Every run verified the input hashes before and after, checked that each
  calibration capture is separate from the labeled data, and checked that the
  Markov model and the scaler share the same calibration capture. The primary
  experiment is unchanged.

## Contiguous balanced fine-tuning samples (direct calibration, H = 1)

The earlier fine-tuning runs drew balanced subsets by picking benign and scan
windows independently at random. Those rows come from scattered moments of the
35-minute adaptation capture. This run instead draws each subset as one
unbroken stretch of consecutive 10-s windows that is still balanced.

**Sampling rule (`sampling: contiguous_balanced`, `models/finetune.py`).**

- A block of n rows must hold ceil(n/2) benign and floor(n/2) scan windows, the
  same balance as before. If no such block exists, the run fails rather than
  relaxing the balance.
- A block never crosses a gap in `window_start`, so it is real contiguous
  traffic. Rows must be in time order.
- Blocks are nested. The 25% block start is drawn with seed 631 from every valid
  start. Each smaller block is drawn from inside the next larger one.
- The adaptation capture scans every 60 s (3 scan windows, 3 benign), so
  balanced blocks exist at every fraction.

Blocks selected (offsets from the capture start):

| Fraction | Rows | Scan rows | Time span |
|---|---:|---:|---|
| 1% | 2 | 1 | 640–660 s |
| 5% | 12 | 6 | 640–760 s |
| 10% | 24 | 12 | 580–820 s |
| 25% | 61 | 30 | 250–860 s |

Everything else is identical to `shared-calibration-direct-h1-001`: the same
direct calibration scaling, the H = 1 Markov feature, 5 epochs, multipliers 0.1
(protocol), 1.0 and 10.0, and the same A training and B captures.

### Results: mean F1 over the three evaluation captures

| Multiplier | Fraction | Baseline, scattered | Baseline, contiguous | Enhanced, scattered | Enhanced, contiguous |
|---|---|---:|---:|---:|---:|
| 0.1 | 0% | 0.663 | 0.663 | 0.826 | 0.826 |
| 0.1 | 1% | 0.663 | 0.663 | 0.822 | 0.807 |
| 0.1 | 5% | 0.663 | 0.663 | 0.833 | 0.843 |
| 0.1 | 10% | 0.663 | 0.663 | 0.826 | 0.815 |
| 0.1 | 25% | 0.663 | 0.663 | 0.840 | 0.826 |
| 1.0 | 1% | 0.663 | 0.687 | 0.791 | 0.783 |
| 1.0 | 5% | 0.687 | 0.687 | 0.844 | 0.769 |
| 1.0 | 10% | 0.687 | 0.687 | 0.823 | 0.790 |
| 1.0 | 25% | 0.687 | 0.687 | 0.842 | 0.845 |
| 10.0 | 1% | 0.811 | 0.597 | 0.466 | 0.423 |
| 10.0 | 5% | 0.678 | 0.678 | 0.687 | 0.741 |
| 10.0 | 10% | 0.660 | 0.660 | 0.472 | 0.752 |
| 10.0 | 25% | 0.636 | 0.636 | 0.800 | 0.823 |

0% is unchanged by construction. Per-capture rows are in `metrics.csv`.

### Observations (exploratory)

- **At the protocol rate (0.1×), contiguous sampling changes little.** The
  baseline does not move at all. The enhanced model stays within 0.807–0.843,
  against 0.822–0.840 for scattered sampling. The Markov gain over the baseline
  stays at +0.14 to +0.18 at every fraction.
- **The baseline does not benefit from fine-tuning under either sampling**,
  except for one 1% outlier at 10.0× with scattered rows (0.811), which
  contiguous sampling does not reproduce (0.597). With 2 rows, that outlier was
  noise.
- **At 1.0×, contiguous blocks give slightly lower enhanced F1 at 5–10%**,
  with more false positives (15–18 pooled, against 8 at 0%). One stretch of
  traffic covers fewer kinds of benign windows than scattered rows. At 25% the
  two agree (0.845 vs 0.842).
- **At 10.0×, both are unstable.** Contiguous sampling avoids the scattered run's
  collapse at 10% (0.752 vs 0.472), but this is a single seed and block.
- The conclusion does not change: fine-tuning gives no reliable benefit, and the
  Markov gain comes from the 0% model. The draw is one seed of one block per
  fraction, on inspected captures, so these differences cannot select a sampling
  scheme.

### Artifacts

- Code: `contiguous_blocks` in `models/finetune.py` (via
  `select_rows(..., strategy='contiguous_balanced', window_starts=...,
  window_seconds=...)`), `window_starts` in `models/data.py`, and
  `experiments/analyze_calibration_scaling.py`, which records `sampling` and
  each subset's rows, scan count and window starts in `summary.json`.
- Tests: `tests/test_finetune.py` checks that blocks are unbroken, nested,
  balanced and deterministic, never span a time gap, and fail instead of
  relaxing balance. All 120 tests pass.
- Plan: `experiments/plans/shared-calibration-direct-contiguous-001/`.
- Results: `experiments/results/shared-calibration-direct-contiguous-exploratory-001/`.
- The input hashes were verified before and after. The primary experiment and
  the earlier sweeps are unchanged.

## Contiguous balanced sampling: direct calibration, H = 1–10

This reruns the direct-calibration history sweep (H = 1–10, multipliers 0.1,
1.0 and 10.0) with contiguous balanced fine-tuning samples, as described in the
previous section. Each plan is identical to its `shared-calibration-direct-h{H}-001`
counterpart except `sampling: contiguous_balanced`. The selected blocks are the
same for every H, because they depend only on the adaptation labels, the window
times and seed 631: 1% = 640–660 s, 5% = 640–760 s, 10% = 580–820 s and
25% = 250–860 s.

The 0% column does not depend on sampling, so it appears once. The other cells
show mean F1 over the three evaluation captures, as scattered / contiguous.

**Enhanced, 0.1×** (scattered / contiguous)

| H | 0% | 1% | 5% | 10% | 25% |
|---|---:|---:|---:|---:|---:|
| 1 | 0.826 | 0.822 / 0.807 | 0.833 / 0.843 | 0.826 / 0.815 | 0.840 / 0.826 |
| 2 | 0.805 | 0.544 / 0.802 | 0.826 / 0.816 | 0.805 / 0.802 | 0.802 / 0.802 |
| 3 | 0.769 | 0.472 / 0.778 | 0.735 / 0.811 | 0.769 / 0.735 | 0.753 / 0.735 |
| 4 | 0.728 | 0.623 / 0.751 | 0.697 / 0.727 | 0.717 / 0.697 | 0.681 / 0.689 |
| 5 | 0.680 | 0.647 / 0.679 | 0.665 / 0.681 | 0.681 / 0.687 | 0.673 / 0.695 |
| 6 | 0.673 | 0.673 / 0.651 | 0.651 / 0.642 | 0.644 / 0.651 | 0.673 / 0.667 |
| 7 | 0.694 | 0.721 / 0.646 | 0.619 / 0.642 | 0.596 / 0.653 | 0.681 / 0.666 |
| 8 | 0.653 | 0.750 / 0.596 | 0.588 / 0.665 | 0.561 / 0.665 | 0.671 / 0.695 |
| 9 | 0.608 | 0.694 / 0.658 | 0.656 / 0.671 | 0.555 / 0.671 | 0.658 / 0.671 |
| 10 | 0.636 | 0.628 / 0.658 | 0.634 / 0.671 | 0.551 / 0.671 | 0.658 / 0.671 |

**Enhanced, 1.0×** (scattered / contiguous)

| H | 0% | 1% | 5% | 10% | 25% |
|---|---:|---:|---:|---:|---:|
| 1 | 0.826 | 0.791 / 0.783 | 0.844 / 0.769 | 0.823 / 0.790 | 0.842 / 0.845 |
| 2 | 0.805 | 0.299 / 0.662 | 0.446 / 0.817 | 0.814 / 0.858 | 0.670 / 0.861 |
| 3 | 0.769 | 0.472 / 0.816 | 0.417 / 0.787 | 0.496 / 0.826 | 0.670 / 0.837 |
| 4 | 0.728 | 0.000 / 0.812 | 0.341 / 0.573 | 0.394 / 0.680 | 0.645 / 0.728 |
| 5 | 0.680 | 0.427 / 0.646 | 0.414 / 0.670 | 0.438 / 0.717 | 0.650 / 0.638 |
| 6 | 0.673 | 0.230 / 0.705 | 0.423 / 0.704 | 0.436 / 0.643 | 0.612 / 0.778 |
| 7 | 0.694 | 0.167 / 0.725 | 0.477 / 0.796 | 0.571 / 0.612 | 0.639 / 0.612 |
| 8 | 0.653 | 0.042 / 0.706 | 0.537 / 0.670 | 0.491 / 0.670 | 0.797 / 0.663 |
| 9 | 0.608 | 0.253 / 0.400 | 0.606 / 0.153 | 0.410 / 0.042 | 0.493 / 0.667 |
| 10 | 0.636 | 0.493 / 0.406 | 0.441 / 0.186 | 0.408 / 0.120 | 0.799 / 0.662 |

**Enhanced, 10.0×** (scattered / contiguous)

| H | 0% | 1% | 5% | 10% | 25% |
|---|---:|---:|---:|---:|---:|
| 1 | 0.826 | 0.466 / 0.423 | 0.687 / 0.741 | 0.472 / 0.752 | 0.800 / 0.823 |
| 2 | 0.805 | 0.464 / 0.613 | 0.472 / 0.638 | 0.634 / 0.472 | 0.479 / 0.643 |
| 3 | 0.769 | 0.000 / 0.000 | 0.420 / 0.789 | 0.000 / 0.514 | 0.423 / 0.562 |
| 4 | 0.728 | 0.000 / 0.111 | 0.253 / 0.670 | 0.000 / 0.000 | 0.654 / 0.636 |
| 5 | 0.680 | 0.111 / 0.000 | 0.153 / 0.000 | 0.000 / 0.000 | 0.687 / 0.000 |
| 6 | 0.673 | 0.000 / 0.702 | 0.000 / 0.000 | 0.000 / 0.301 | 0.624 / 0.563 |
| 7 | 0.694 | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| 8 | 0.653 | 0.377 / 0.000 | 0.000 / 0.302 | 0.000 / 0.000 | 0.000 / 0.000 |
| 9 | 0.608 | 0.000 / 0.296 | 0.000 / 0.303 | 0.000 / 0.302 | 0.000 / 0.061 |
| 10 | 0.636 | 0.044 / 0.302 | 0.000 / 0.000 | 0.000 / 0.302 | 0.000 / 0.302 |

**Baseline** (scattered / contiguous; identical for every H because it has no Markov input)

| Multiplier | 0% | 1% | 5% | 10% | 25% |
|---|---:|---:|---:|---:|---:|
| 0.1 | 0.663 | 0.663 / 0.663 | 0.663 / 0.663 | 0.663 / 0.663 | 0.663 / 0.663 |
| 1.0 | 0.663 | 0.663 / 0.687 | 0.687 / 0.687 | 0.687 / 0.687 | 0.687 / 0.687 |
| 10.0 | 0.663 | 0.811 / 0.597 | 0.678 / 0.678 | 0.660 / 0.660 | 0.636 / 0.636 |

Enhanced runs that collapsed (mean F1 below 0.2), out of the four fine-tuned
fractions per H:

| Multiplier | H | Scattered | Contiguous |
|---|---|---:|---:|
| 0.1 | 1–10 | 0 / 40 | 0 / 40 |
| 1.0 | 1 | 0 / 4 | 0 / 4 |
| 1.0 | 2–4 | 1 / 12 | 0 / 12 |
| 1.0 | 5–10 | 2 / 24 | 4 / 24 |
| 10.0 | 1 | 0 / 4 | 0 / 4 |
| 10.0 | 2–4 | 4 / 12 | 3 / 12 |
| 10.0 | 5–10 | 21 / 24 | 14 / 24 |

### Observations (exploratory)

- **The ranking of H is unchanged.** Without fine-tuning, H = 1 is best (0.826)
  and F1 falls as H grows. Contiguous sampling cannot change this, because 0%
  uses no adaptation rows. With fine-tuning at the protocol rate, H = 1 is
  still best at every fraction under both sampling schemes.
- **At the protocol rate (0.1×), contiguous sampling removes the 1% drops for
  H = 2 and 3** (0.544 → 0.802 and 0.472 → 0.778). Elsewhere the two schemes
  differ by a few hundredths in either direction. Those 1% subsets are only two
  rows, so the drops depended on which two windows were drawn.
- **At 1.0×, contiguous samples are much steadier for H = 2–4.** For example,
  H = 3 gives 0.787–0.837 against 0.417–0.670 with scattered rows, and H = 4 at
  1% gives 0.812 against 0.000. For H = 9 and 10 the reverse happens, with
  contiguous runs falling to 0.04–0.19 at 5–10%.
- **At 10.0×, both schemes mostly collapse for H ≥ 5** (14 of 24 contiguous runs,
  21 of 24 scattered). Sampling does not fix the instability that comes from
  the raw, large-scale Markov sum.
- **The baseline does not depend on H**, since it has no Markov input. Its
  numbers are identical in every run, and fine-tuning still does not help it
  (0.597–0.687, from 0.663 at 0%).
- The conclusion is unchanged: the original H = 1 feature gives the largest
  and most stable gain, and fine-tuning gives no reliable benefit under either
  sampling scheme. These are one seed and one block per fraction, on inspected
  captures, so they cannot select H, a rate or a sampling scheme.

### Artifacts

- Plans: `experiments/plans/shared-calibration-direct-contiguous-h{2..10}-001/`.
  H = 1 is `shared-calibration-direct-contiguous-001`.
- Results:
  `experiments/results/shared-calibration-direct-contiguous-h{2..10}-exploratory-001/`.
  Each `summary.json` records the sampling scheme and the selected blocks.
- Every run verified the input hashes before and after, checked that each
  calibration capture is separate from the labeled data, and checked that the
  Markov model and the scaler share the same calibration capture. The earlier
  sweeps and the primary experiment are unchanged.
