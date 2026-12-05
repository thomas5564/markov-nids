# Markov score history sweep: 1–10 and 60 windows (exploratory)

The original enhanced MLP scores each window using only its latest transition.
This sweep replaces that score with the **sum** of the last H window scores, for
H = 2 to 10 and 60 (10 minutes), and compares the results with the original
(H = 1) and with the baseline. The three B evaluation captures had already been
inspected, so all results are exploratory and do not replace
`fresh-b-replication-001`.

## Method

- **Fixed Markov models.** The original benign-calibrated models are reused
  unchanged: `a-vm-markov-001.json` and `b-vm-markov-001.json`, with 81 states
  and add-one smoothing. Calibration is not changed, and the transition matrix
  is not adaptive.
- **Per-window score.** m_t = −ln P(s_t | s_{t−1}). The first window of each
  capture has no observed transition, so it gets **ln 81 as an initialization
  value**.
- **Feature.** A_t = Σ m_i for i = max(1, t−H+1) … t. This is the **sum** of the
  last H scores, including the current window, with no division. H = 1 is the
  original feature. In a capture's first H−1 windows the sum has fewer terms.
  Each capture is scored on its own, and future windows are never used.
- **Applied everywhere.** The feature is used the same way for A training, B
  adaptation and B evaluation. For each H, the enhanced MLP was retrained on the
  same 94 A training windows with the original settings: hidden layers 32/16,
  2000 epochs, learning rate 0.01, seed 631, threshold 0.5, and a StandardScaler
  fit on A.
- **Baseline.** `a-repaired-baseline.joblib`, reused unchanged.
- **Fine-tuning.** The predefined sweep ran: 0/1/5/10/25%, 5 epochs, learning
  rate 0.001, balanced sampling. The main results below are at 0%.
- **Evaluation captures.** `b-fresh-evaluation-001` to `003`. These use slow,
  low-intensity scans: 8 ports on 3 servers, 3 s between probes, five scans at
  30–510 s, each covering 3–4 windows.

## Summary

| Windows summed (H) | Capture 1 F1 | Capture 2 F1 | Capture 3 F1 | Mean F1 | Pooled TP / FP / TN / FN | Pooled precision | Pooled recall | Pooled F1 |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| Baseline (no Markov) | 0.522 | 0.800 | 0.690 | 0.670 | 26 / 2 / 224 / 23 | 0.929 | 0.531 | 0.675 |
| 1 (original) | 0.786 | 0.867 | 0.848 | 0.834 | 38 / 4 / 222 / 11 | 0.905 | 0.776 | 0.835 |
| 2 (20 s) | 0.733 | 0.909 | 0.833 | 0.825 | 41 / 9 / 217 / 8 | 0.820 | 0.837 | 0.828 |
| 3 (30 s) | 0.733 | 0.968 | 0.833 | 0.845 | 41 / 7 / 219 / 8 | 0.854 | 0.837 | 0.845 |
| 4 (40 s) | 0.667 | 0.897 | 0.857 | 0.807 | 37 / 5 / 221 / 12 | 0.881 | 0.755 | 0.813 |
| 5 (50 s) | 0.560 | 0.857 | 0.733 | 0.717 | 30 / 4 / 222 / 19 | 0.882 | 0.612 | 0.723 |
| 6 (60 s) | 0.500 | 0.800 | 0.690 | 0.663 | 26 / 3 / 223 / 23 | 0.897 | 0.531 | 0.667 |
| 7 (70 s) | 0.522 | 0.800 | 0.690 | 0.670 | 26 / 2 / 224 / 23 | 0.929 | 0.531 | 0.675 |
| 8 (80 s) | 0.522 | 0.800 | 0.690 | 0.670 | 26 / 2 / 224 / 23 | 0.929 | 0.531 | 0.675 |
| 9 (90 s) | 0.522 | 0.800 | 0.690 | 0.670 | 26 / 2 / 224 / 23 | 0.929 | 0.531 | 0.675 |
| 10 (100 s) | 0.522 | 0.800 | 0.690 | 0.670 | 26 / 2 / 224 / 23 | 0.929 | 0.531 | 0.675 |
| 60 (10 min) | 0.545 | 0.800 | 0.690 | 0.678 | 26 / 1 / 225 / 23 | 0.963 | 0.531 | 0.684 |

## Per-capture results (0% adaptation)

| Capture | Model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Baseline | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 1 | H = 1 (original) | 0.846 | 0.733 | 0.786 | 11 | 2 | 78 | 4 |
| 1 | H = 2 | 0.733 | 0.733 | 0.733 | 11 | 4 | 76 | 4 |
| 1 | H = 3 | 0.733 | 0.733 | 0.733 | 11 | 4 | 76 | 4 |
| 1 | H = 4 | 0.750 | 0.600 | 0.667 | 9 | 3 | 77 | 6 |
| 1 | H = 5 | 0.700 | 0.467 | 0.560 | 7 | 3 | 77 | 8 |
| 1 | H = 6 | 0.667 | 0.400 | 0.500 | 6 | 3 | 77 | 9 |
| 1 | H = 7–10 | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 1 | H = 60 | 0.857 | 0.400 | 0.545 | 6 | 1 | 79 | 9 |
| 2 | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | H = 1 (original) | 0.867 | 0.867 | 0.867 | 13 | 2 | 69 | 2 |
| 2 | H = 2 | 0.833 | 1.000 | 0.909 | 15 | 3 | 68 | 0 |
| 2 | H = 3 | 0.938 | 1.000 | 0.968 | 15 | 1 | 70 | 0 |
| 2 | H = 4 | 0.929 | 0.867 | 0.897 | 13 | 1 | 70 | 2 |
| 2 | H = 5 | 0.923 | 0.800 | 0.857 | 12 | 1 | 70 | 3 |
| 2 | H = 6–10 | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | H = 60 | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 3 | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | H = 1 (original) | 1.000 | 0.737 | 0.848 | 14 | 0 | 75 | 5 |
| 3 | H = 2 | 0.882 | 0.789 | 0.833 | 15 | 2 | 73 | 4 |
| 3 | H = 3 | 0.882 | 0.789 | 0.833 | 15 | 2 | 73 | 4 |
| 3 | H = 4 | 0.938 | 0.789 | 0.857 | 15 | 1 | 74 | 4 |
| 3 | H = 5 | 1.000 | 0.579 | 0.733 | 11 | 0 | 75 | 8 |
| 3 | H = 6–10 | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | H = 60 | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |

## Raw feature: separation and dilution

These numbers are computed from the B Markov feature alone, before the MLP.

- **ROC AUC:** how well the feature by itself ranks scan windows above benign
  ones. 0.5 is chance.
- **Rise across a scan:** the change in the feature from the window before a
  scan to the scan's last window, divided by the benign standard deviation.
- **Correlation with position:** how strongly benign values follow how far into
  the capture the window is.

| H | Capture | ROC AUC | Rise across a scan (benign SDs) | Correlation with position (benign windows) |
|---|---|---:|---:|---:|
| 1 | 1 / 2 / 3 | 0.906 / 0.955 / 0.908 | 1.02 / 1.73 / 1.49 | −0.42 / −0.60 / −0.54 |
| 2 | 1 / 2 / 3 | 0.914 / 0.957 / 0.906 | 2.01 / 1.85 / 1.92 | −0.45 / −0.64 / −0.59 |
| 3 | 1 / 2 / 3 | 0.850 / 0.919 / 0.875 | 1.80 / 2.17 / 2.14 | −0.48 / −0.65 / −0.62 |
| 4 | 1 / 2 / 3 | 0.783 / 0.853 / 0.832 | 1.83 / 1.58 / 1.58 | −0.51 / −0.65 / −0.64 |
| 5 | 1 / 2 / 3 | 0.708 / 0.815 / 0.796 | 1.49 / 1.40 / 1.49 | −0.53 / −0.66 / −0.67 |
| 6 | 1 / 2 / 3 | 0.652 / 0.771 / 0.752 | 1.12 / 1.35 / 1.32 | −0.54 / −0.67 / −0.69 |
| 7 | 1 / 2 / 3 | 0.593 / 0.711 / 0.686 | 0.92 / 1.31 / 1.22 | −0.53 / −0.68 / −0.70 |
| 8 | 1 / 2 / 3 | 0.570 / 0.638 / 0.648 | 0.82 / 1.10 / 1.12 | −0.53 / −0.67 / −0.70 |
| 9 | 1 / 2 / 3 | 0.560 / 0.587 / 0.611 | 0.84 / 0.92 / 0.91 | −0.52 / −0.65 / −0.69 |
| 10 | 1 / 2 / 3 | 0.540 / 0.574 / 0.591 | 0.59 / 0.64 / 0.65 | −0.50 / −0.63 / −0.66 |
| 60 | 1 / 2 / 3 | 0.272 / 0.332 / 0.267 | 0.25 / 0.27 / 0.32 | 0.83 / 0.86 / 0.79 |

## Fine-tuning

- **H = 1, 4–10 and 60.** Fine-tuning changed no predictions at any fraction.
- **H = 2 and 3.** It flipped a single window at some fractions, changing F1 by
  about ±0.03:
  - H = 2, capture 2: 0.909 at 0%, then 0.938 from 1% upward (one fewer false positive).
  - H = 3, capture 1: 0.690 at 1% and 25%, against 0.733 otherwise (one more missed scan window).
  - H = 3, capture 3: 0.857 at 1% and 25%, against 0.833 otherwise (one fewer false positive).

  These are windows sitting right at the 0.5 threshold. They are noise, not an
  adaptation effect.

## Interpretation (exploratory)

- **Short histories (2–3 windows, 20–30 s) perform about the same as the
  original.** They catch 3 more scan windows pooled (41 against 38) but raise
  3–5 more false alarms. Mean F1 is 0.825 (H = 2) and 0.845 (H = 3), against
  0.834 (H = 1). These differences come from a few windows out of 275, with one
  seed. They don't show that any history is better than the original.
- **From H = 5 the benefit fades, and from H = 7 it is gone.** H = 5 keeps part
  of the gain (mean F1 0.717). H = 6 is slightly below the baseline (0.663). For
  H = 7–10, every capture's predictions are identical to the baseline's. A slow
  scan here covers 3–4 windows, so once the sum spans about twice that, the
  scan's few unusual transitions are outweighed by ordinary benign ones.
- **Results by capture go in different directions.** Capture 1 gets worse for
  every H > 1. Capture 2 improves for H = 2–4. Capture 3 stays roughly flat.
- **Separation falls as H grows.** Raw-feature ROC AUC is about the same for
  H = 1 and 2, then drops steadily: about 0.8 at H = 5, about 0.6 at H = 8, and
  0.54–0.59 at H = 10. At 60 it falls below chance. Two things
  cause this: dilution (a slow scan adds only a few unusual terms to a long sum),
  and a ramp-up effect (the sum grows during each capture's first 60 windows,
  which is also when every scan happens).
- **The original one-step score already captures nearly all of the Markov
  feature's benefit** in these captures. Several training seeds and new held-out
  captures would be needed before choosing an H other than 1, and H should be
  chosen on validation data, not on these captures.

## Checks

- In every run, the baseline rows match `fresh-b-replication-001` exactly. The
  script asserts this.
- H = 1 equals the original score. This is covered by a unit test.
- Spot check (H = 60, `b-fresh-evaluation-001`): the feature at window 70 equals
  the sum of the original scores for windows 11–70.
- Hashes of the frozen primary artifacts and the reused inputs were verified
  before and after each run.
- The test suite passes (112 tests).

## Artifacts

| H | Plan (config + plan.json) | Results |
|---|---|---|
| 1 | `experiments/plans/fresh-b-replication-001/` | `experiments/results/fresh-b-replication-001/` (primary) |
| 2 | `experiments/plans/markov-rolling-sum-2w-001/` | `experiments/results/markov-rolling-sum-2w-exploratory-001/` |
| 3 | `experiments/plans/markov-rolling-sum-3w-001/` | `experiments/results/markov-rolling-sum-3w-exploratory-001/` |
| 4 | `experiments/plans/markov-rolling-sum-4w-001/` | `experiments/results/markov-rolling-sum-4w-exploratory-001/` |
| 5–10 | `experiments/plans/markov-rolling-sum-{5..10}w-001/` | `experiments/results/markov-rolling-sum-{5..10}w-exploratory-001/` |
| 60 | `experiments/plans/markov-rolling-sum-10min-001/` | `experiments/results/markov-rolling-sum-10min-exploratory-001/` |

Each results folder contains:
- `comparison.csv`: per capture, the baseline, H = 1 and that run's H.
- `dilution.csv`: the raw-feature numbers above.
- `metrics.csv`: every capture and fine-tuning fraction.
- The retrained enhanced model and the augmented datasets.

Code is in `markov/pipeline.py` (`scores_for`'s `history` argument) and
`experiments/analyze_markov_rolling.py`. To rerun one H, run this from
`markov-nids`:

```bash
PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_markov_rolling \
  --plan experiments/plans/markov-rolling-sum-3w-001 \
  --output experiments/results/markov-rolling-sum-3w-exploratory-NEW
```

`docs/MARKOV_ROLLING_SUM_10MIN_EXPLORATORY_001.md` covers the H = 60 run in more
detail. `docs/MARKOV_CONTEXT_10MIN_EXPLORATORY_001.md` records a separate,
earlier run that shortened the calibration data instead. That run is not part
of this sweep.
