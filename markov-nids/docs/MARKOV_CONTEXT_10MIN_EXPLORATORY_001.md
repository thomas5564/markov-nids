# Ten-minute Markov calibration context (exploratory)

Reran the fresh B replication with each Markov model fit on only the last 10
minutes (60 windows) of its benign calibration capture, instead of the whole
capture. Everything else matches `fresh-b-replication-001`. No new traffic was
captured. The three B evaluation captures had already been inspected, so these
results are exploratory and do not replace the primary results.

## Fixed protocol

- Network A Markov model: last 60 of 78 windows of `a-vm-calibration-001`
  (59 transitions, previously 77).
- Network B Markov model: last 60 of 102 windows of `b-vm-calibration-001`
  (59 transitions, previously 101).
- Add-one smoothing, uniform first-window score `ln 81`, and 10-second windows
  are unchanged.
- The enhanced MLP was retrained on the same 94 A training windows
  (`a-training-packet-labels.json`, 15 scan windows), rescored with the new A
  model, using the selected A settings: hidden layers 32/16, 2000 epochs,
  learning rate 0.01, seed 631, threshold 0.5. There was no new epoch selection.
- The baseline is `a-repaired-baseline.joblib`, reused unchanged. It does not use
  the Markov feature.
- Adaptation (`b-balanced-adaptation-002`) and evaluation
  (`b-fresh-evaluation-001` to `003`) were rescored with the new B model. The
  predefined fine-tuning sweep was used: 0/1/5/10/25%, 5 epochs, learning rate
  0.001, balanced sampling.
- Config: `experiments/plans/markov-context-10min-001/config.yaml`. It is the
  fresh replication config plus `markov.calibration_windows: 60`.

## Results

At 0% adaptation:

| B capture | Baseline F1 | Enhanced F1, full calibration | Enhanced F1, last 10 min |
|---|---:|---:|---:|
| 1 | 0.522 | 0.786 | 0.710 |
| 2 | 0.800 | 0.867 | 0.867 |
| 3 | 0.690 | 0.848 | 0.857 |
| Mean | 0.670 | 0.834 | 0.811 |

Pooled over the three captures:

| Model | TP | FP | TN | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 26 | 2 | 224 | 23 | 0.929 | 0.531 | 0.675 |
| Enhanced, full calibration | 38 | 4 | 222 | 11 | 0.905 | 0.776 | 0.835 |
| Enhanced, last 10 min | 39 | 8 | 218 | 10 | 0.830 | 0.796 | 0.812 |

Fine-tuning changed no predictions at any fraction, as in the primary run.

## Interpretation

The Markov feature still improves on the baseline when its context is limited to
10 minutes: mean F1 rises by 0.141 instead of 0.164. With 59 transitions spread
over 81 states, more ordinary benign transitions look unusual. That added four
false positives, mostly on capture 1, and caught one more scan window. Using
more benign calibration data appears to help slightly. This is one seed and three
small captures, so the difference between the two Markov variants is within the
range a different seed or capture could change.

## Checks

- Baseline rows match `fresh-b-replication-001` exactly. This confirms that the
  data and pipeline are otherwise unchanged.
- Hashes of the frozen primary artifacts and the reused inputs were verified
  before and after the run.
- The full test suite passed (110 tests). This includes new tests for
  `markov.calibration_windows`.

## Artifacts

- Code: `markov/pipeline.py` (`latest_windows`, the optional
  `calibration_windows` setting) and `experiments/analyze_markov_context.py`.
- Plan: `experiments/plans/markov-context-10min-001/` (`config.yaml`, `plan.json`).
- Results: `experiments/results/markov-context-10min-exploratory-001/`. This
  holds both Markov models (`a-markov-10min.json`, `b-markov-10min.json`), the
  retrained `a-enhanced-10min.joblib`, the augmented datasets, `evaluation-001`
  to `003`, `metrics.csv`, and `comparison.csv` (the full and 10-minute results
  side by side).
- Rerun with `PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_markov_context`
  from `markov-nids`. It refuses to overwrite an existing output directory.
