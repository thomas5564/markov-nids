# Rolling 10-minute Markov sum (exploratory)

Reran the fresh B replication with a rolling Markov feature. Each window's
transition score is summed over the last 10 minutes, instead of using only the
latest transition. The transition matrices did not change, and no new traffic
was captured. The three B evaluation captures had already been inspected, so
these results are exploratory and do not replace `fresh-b-replication-001`.

## Formulation

- The fixed, benign-calibrated Markov models are the original ones:
  `a-vm-markov-001.json` (78 A calibration windows) and `b-vm-markov-001.json`
  (102 B calibration windows). They use 81 states and add-one smoothing.
  Calibration is not changed, and the transition matrix is not adaptive.
- Per-window score: m_t = −ln P(s_t | s_{t−1}). The first window of each capture
  has no observed transition, so it gets **ln 81 as an initialization value**,
  as before.
- Feature: **A_t = Σ m_i for i = max(1, t−59) … t**. This is the **sum** of up
  to 60 window scores (10 minutes), including the current window. It is not
  divided by the number of scores. Each 10-second step adds the newest score and
  drops the oldest.
- Each capture is scored on its own, and only current and past windows are used.
  During a capture's first 60 windows, the sum has t terms, so it grows as the
  window fills. The ln 81 initialization value stays in the sum until window 61.
- Setting: `markov.score_history_windows: 60`, with `null` meaning the original
  latest-transition score. Each augmented manifest records
  `markov_history_windows: 60` and `markov_history_aggregate: sum`, and the
  existing verification step recomputes the sums.
- The enhanced MLP was retrained on the same 94 A training windows, with A scores
  computed the same way and the same settings: hidden layers 32/16, 2000 epochs,
  learning rate 0.01, seed 631, threshold 0.5, and a StandardScaler fit on A. The
  baseline is `a-repaired-baseline.joblib`, reused unchanged.
- The fine-tuning sweep (0/1/5/10/25%, 5 epochs, learning rate 0.001, balanced
  sampling) ran as predefined.

## Results

Results at 0% adaptation. Fine-tuning changed no F1 at any fraction for any model.

| Capture | Model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Baseline | 0.750 | 0.400 | 0.522 | 6 | 2 | 78 | 9 |
| 1 | Enhanced, latest transition | 0.846 | 0.733 | 0.786 | 11 | 2 | 78 | 4 |
| 1 | Enhanced, rolling sum | 0.857 | 0.400 | 0.545 | 6 | 1 | 79 | 9 |
| 2 | Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 2 | Enhanced, latest transition | 0.867 | 0.867 | 0.867 | 13 | 2 | 69 | 2 |
| 2 | Enhanced, rolling sum | 1.000 | 0.667 | 0.800 | 10 | 0 | 71 | 5 |
| 3 | Baseline | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |
| 3 | Enhanced, latest transition | 1.000 | 0.737 | 0.848 | 14 | 0 | 75 | 5 |
| 3 | Enhanced, rolling sum | 1.000 | 0.526 | 0.690 | 10 | 0 | 75 | 9 |

Pooled over the three captures:

| Model | TP | FP | TN | FN | Precision | Recall | F1 | Mean per-capture F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 26 | 2 | 224 | 23 | 0.929 | 0.531 | 0.675 | 0.670 |
| Enhanced, latest transition | 38 | 4 | 222 | 11 | 0.905 | 0.776 | 0.835 | 0.834 |
| Enhanced, rolling sum | 26 | 1 | 225 | 23 | 0.963 | 0.531 | 0.684 | 0.678 |

The rolling-sum model performs almost exactly like the baseline. It finds the
same scan windows and misses the same ones. On captures 2 and 3 its predictions
match the baseline exactly. On capture 1 it raises one fewer false alarm. None of
the recall gain from the latest-transition feature carries over.

## Does the 10-minute sum dilute the slow scans?

All three captures use the low-intensity scan profile: 8 ports on 3 servers,
3 s between probes, and five scans starting at 30, 150, 270, 390 and 510 s.
Each scan covers 3–4 windows. The table below is computed from the raw B
feature, before the MLP (`dilution.csv`).

| Capture | Feature | Mean on scan windows | Mean on benign windows | ROC AUC | Rise across a scan (benign SDs) | Correlation with window position (benign windows) |
|---|---|---:|---:|---:|---:|---:|
| 1 | Latest transition | 4.00 | 1.89 | 0.906 | 1.02 | −0.42 |
| 1 | Rolling sum | 73.3 | 112.2 | 0.272 | 0.25 | 0.83 |
| 2 | Latest transition | 4.50 | 2.01 | 0.955 | 1.73 | −0.60 |
| 2 | Rolling sum | 89.4 | 117.7 | 0.332 | 0.27 | 0.86 |
| 3 | Latest transition | 3.94 | 1.85 | 0.908 | 1.49 | −0.54 |
| 3 | Rolling sum | 77.2 | 117.6 | 0.267 | 0.32 | 0.79 |

"Rise across a scan" is the change in the feature from the window before a scan
to the scan's last window, averaged over scans and divided by the benign standard
deviation.

- **Dilution: yes.** A slow scan adds only a few unusual transitions to a sum of
  up to 60 terms. Its rise is about a quarter to a third of a benign standard
  deviation, compared with one to almost two standard deviations for the
  latest-transition score. The raised value then stays in the sum for 10
  minutes, so it can't point to which windows contain the scan.
- **Position effect: stronger than the scan signal.** During the first 60
  windows the sum has fewer terms, so its value mostly tracks how far into the
  capture a window is (correlation 0.79–0.86 on benign windows). Every scan falls
  in the first ~9 minutes, inside this ramp-up, while most benign windows come
  later. As a result, scan windows have *lower* sums than benign windows, and the
  ROC AUC is below 0.5 (0.27–0.33). The A training capture has the same layout,
  so the MLP learns little from the feature beyond the four counts. That fits the
  rolling-sum model matching the baseline.
- With equal capture lengths and these fixed scan offsets, this experiment can't
  separate dilution from the position effect. A capture with scans spread across
  a longer, fully warmed-up period would be needed for that.

## Conclusion (exploratory)

Under this protocol, summing the Markov score over 10 minutes removed the
benefit of the Markov feature. Mean F1 was 0.678, against 0.834 for the
latest-transition feature and 0.670 for the baseline. That rests on three small
captures, one seed and evaluation data already inspected. It also depends on
the scan timing and on how the start of each capture is handled. It shows that
this formulation did not help here, not that rolling context can never help.

## Checks

- Baseline rows match `fresh-b-replication-001` exactly. The script asserts this.
- Spot check on `b-fresh-evaluation-001`: the feature at window 70 (158.444)
  equals the sum of the original scores for windows 11–70, and window 1 equals
  ln 81.
- Hashes of the frozen primary artifacts and the reused inputs (both Markov
  models, the baseline and the A training manifest) were verified before and
  after the run.
- The full test suite passed (112 tests). The new tests cover partial sums at the
  start, the oldest score dropping out, reset between runs, no division, history
  1 matching the original score, invalid values, and the manifest recording and
  verifying the history.

## Artifacts

- Code: `markov/pipeline.py` (`scores_for`, `score_data`, and `augment_csv`'s
  `history` argument) and `experiments/analyze_markov_rolling.py`.
- Plan: `experiments/plans/markov-rolling-sum-10min-001/` (`config.yaml`,
  `plan.json`).
- Results: `experiments/results/markov-rolling-sum-10min-exploratory-001/`. This
  holds `comparison.csv`, `dilution.csv`, `metrics.csv`, the retrained
  `a-enhanced-rolling-sum.joblib`, the augmented datasets, and
  `evaluation-001` to `003`.
- Rerun with `PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_markov_rolling`
  from `markov-nids`. It refuses to overwrite an existing output directory.
