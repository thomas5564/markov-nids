# Section B: CSV exports

All CSVs are in `report-inputs/`. Paths are relative to `markov-nids/`. Every row has a `source` column.

How these were made:
- One read-only script produced them (kept outside the repo, in the session scratchpad). It wrote nothing anywhere else.
- No model was retrained. B8 loads the saved direct H = 1 models only to call `predict_proba`.

Conventions used in every metrics CSV (B1–B3):
- **Recomputed and checked.** Precision, recall and F1 were recomputed from TP/FP/TN/FN. Every per-capture row was checked against the recorded value, to within 1e-9 for B1 and B3, and against the summaries for B2.
- **0/0 is set to 0.** This affects the collapsed exploratory runs, where precision is 0 when a model predicts no scans.
- **`capture` column.** Values 1, 2 and 3 are `b-fresh-evaluation-001`, `-002` and `-003`.
- **Pooled rows.** These sum TP/FP/TN/FN over the 3 captures (275 windows, 49 positive) and recompute the metrics.
- **`learning_rate_multiplier`** is relative to the original learning rate of 0.01. The protocol value is 0.1, which gives a learning rate of 0.001.

## B1 `direct_metrics.csv` (120 data rows)

- **Source:** `experiments/results/shared-calibration-direct-h1-exploratory-001/metrics.csv`. This is the direct per-network calibration run with H = 1.
- **Sampling:** balanced, non-contiguous.
- **Grid:** multipliers 0.1, 1.0 and 10.0 × fractions 0/1/5/10/25% × 2 variants × (3 captures + pooled).
- **Status:** exploratory.
- **Check:** `experiments/results/shared-calibration-direct-exploratory-001/metrics.csv` (0.1× only) is identical to the 0.1× rows here. All 30 per-capture rows match on TP/FP/TN/FN.
- **Not included:** the contiguous-sampling variant (`shared-calibration-direct-contiguous-exploratory-001`) is not in this file.

## B2 `afixed_metrics.csv` (120 data rows)

| `status` | Run | Multiplier (learning rate) | Source |
|---|---|---|---|
| primary | Primary run | 0.1 (0.001) | `experiments/results/fresh-b-replication-001/metrics.csv` |
| exploratory | Higher-rate 001 | 1.0 (0.01) | `experiments/results/higher-rate-exploratory-001/evaluation-00{1,2,3}/summary.json` (`results[].models[].confusion`) |
| exploratory | Higher-rate 002 | 10.0 (0.1) | `experiments/results/higher-rate-exploratory-002/evaluation-00{1,2,3}/summary.json` |

- Higher-rate 001 has no top-level `metrics.csv`, which is why its rows come from the summaries.
- The multipliers were read from `fine_tuning_learning_rate_multiplier` in each summary.
- The higher-rate 002 summary values were cross-checked against `experiments/results/higher-rate-exploratory-002/metrics.csv`. All match.
- **Sampling:** balanced, non-contiguous, in all three runs.
- **Check:** the primary pooled rows at 0% reproduce `docs/FINAL_REPORT.md` §4: baseline 26/2/224/23 (F1 0.675) and enhanced 38/4/222/11 (F1 0.835).

## B3 `history_sweep.csv` (168 data rows)

**Setup:** 0% adaptation only, both variants, 3 captures + pooled.

**A-fixed scaling** (`scaling=A_fixed_standard_scaler`):

| H | Source |
|---|---|
| 1 | `experiments/results/fresh-b-replication-001/metrics.csv` (primary) |
| 2–10 | `experiments/results/markov-rolling-sum-{H}w-exploratory-001/metrics.csv` |
| 60 | `experiments/results/markov-rolling-sum-10min-exploratory-001/metrics.csv` |

The paths are listed in `docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md` lines 159–164.

**Direct scaling** (`scaling=direct_calibration`):
- H = 1–10, from `experiments/results/shared-calibration-direct-h{H}-exploratory-001/metrics.csv` (multiplier 0.1, fraction 0).
- H = 60 was not run under direct scaling. Those rows are absent, not UNKNOWN.

**`raw_score_roc_auc`** is the ROC AUC of the raw `markov_abnormality` column against `IS_SCAN`, computed per capture with sklearn's `roc_auc_score`.
- **Data:** the augmented evaluation CSVs.
  - H = 1: `experiments/results/fresh-b-replication-001/b-fresh-evaluation-00N-augmented.csv`.
  - H > 1: `experiments/results/markov-rolling-sum-{H}w-exploratory-001/b-fresh-evaluation-00N-augmented.csv`, and `-10min-` for H = 60.
- The direct-scaling plans read the same augmented files (`b_augmented_dir` in `experiments/plans/shared-calibration-direct-h{H}-001/plan.json`).
- **The AUC is identical for both scaling schemes.** It depends only on the raw score and labels, and direct scaling passes the Markov column through unscaled. The A-fixed scaler is a monotone affine map, which doesn't change AUC either.
- **Cross-check:** every one of the 33 values (11 H × 3 captures) equals the `auc` recorded in the run's `dilution.csv`, to within 1e-9.
  - H > 1 is checked against `feature=rolling_sum` in that run's file.
  - H = 1 is checked against `feature=latest_transition` in `experiments/results/markov-rolling-sum-2w-exploratory-001/dilution.csv`.
- Pooled rows say `n/a (per capture only)`.

## B4 `partitions.csv` (18 data rows)

Each row gives windows, scan windows, scan episodes and seed for one capture, and labels it current or superseded.

**Fields for the current VM captures:**
- **Counts** come from the label manifest actually used:
  - `data/<run>/finalized/dataset.json` for the calibration captures.
  - `data/<run>/finalized/packet-dataset.json` for the B adaptation and evaluation captures.
  - `experiments/results/a-training-repair-001/a-training-packet-labels.json` for A training.
- **Seed and `generation_duration_seconds`** come from `data/<run>/session-status.json`.
- **`capture_span_seconds`** is `capture_end − capture_start` in `data/<run>/finalized/capture-session.json`.
- **Episodes** is the length of `scan_metadata`.

**Current captures:**

| Run | Seed | Windows | Scan windows | Episodes |
|---|---:|---:|---:|---:|
| a-vm-calibration-001 | 3001 | 78 | 0 | 0 |
| a-vm-training-001 | 3101 | 94 | 15 | 5 |
| b-vm-calibration-001 | 4001 | 102 | 0 | 0 |
| b-balanced-adaptation-002 | 7101 | 246 | 105 | 35 |
| b-fresh-evaluation-001 | 7201 | 95 | 15 | 5 |
| b-fresh-evaluation-002 | 7202 | 86 | 15 | 5 |
| b-fresh-evaluation-003 | 7203 | 94 | 19 | 5 |

**Superseded rows:**
- **Midterm VM pilot:**
  - `b-vm-adaptation-001` (seed 4101) and `b-vm-evaluation-001` (seed 4201).
  - With the original process-overlap labels they have 20 scan windows each.
  - The packet-SYN relabels in `data/processed/*-packet-labels.json` have 15 each, matching the midterm slide.
- **Pre-VM pilots:** these come from `data/processed/*.json` manifests. Derived files (`-enhanced`, `-augmented`, summaries and audits) were excluded.

**UNKNOWN values:**
- The pre-VM pilots have no `session-status.json`, so their seed, generation duration and capture span are UNKNOWN. Some episode counts are also UNKNOWN where `scan_metadata` isn't a list.
- **Calibration label policy:** the calibration captures' `label_policy` text is copied verbatim from their manifest ("half-open scan interval overlap"). It doesn't matter, because they contain no scans.

## B5 `profiles.csv` (49 data rows)

**Sources:**
- **Reference values:** `data/reference/parameterization.json`, `networks.<net>.reference_controls`. Raw dataset rates are from `data/reference/<net>/profile.json` (`aggregate_connection_rate_per_second`).
- **Effective values:** the frozen collection config `experiments/plans/fresh-b-replication-001/config.yaml` (`traffic.profiles.<net>` and `network.*_ports`).
- **Recorded effective rate:** `effective_expected_attempts_per_second` comes from `data/reference/parameterization.json`.

**Overrides:**
- Network B's overrides (rate 1.0/s, state probabilities 0.25/0.5/0.25, multipliers 0.2/1.0/1.8) are visible as reference ≠ effective. They're declared in `config.yaml` under `reference.generator_overrides`.
- Network A has no overrides.

## B6 `scaling_stats.csv` (19 data rows)

**Direct calibration:**
- **Values:** mean, raw SD and used SD (floor 1.0) for each count and each network, from `experiments/results/shared-calibration-direct-exploratory-001/summary.json` (`count_scaling`).
- **Calibration captures:** `a-vm-calibration-001` and `b-vm-calibration-001`.
- **Markov column:** recorded as "not scaled (enters raw)". The internal scaler is an `IdentityScaler` (`models/calibration_scaling.py`).

**A-fixed:**
- **Values:** `StandardScaler.mean_` and `scale_` from `experiments/results/a-training-repair-001/a-repaired-{baseline,enhanced}.joblib`. The enhanced row includes the Markov column.
- **SD definition:** population SD (ddof = 0).
- **Fit data:** `n_samples_seen_` = 94 for both models, the 94 A training windows.

## B7 `markov_examples.csv` (5 data rows)

**Data:**
- **Transitions:** five consecutive real transitions from `b-fresh-evaluation-001`, rows 11–15 of `experiments/results/fresh-b-replication-001/b-fresh-evaluation-001-augmented.csv`. They cover two ordinary benign steps, the scan start (row 13), and two scan-continuation steps.
- **Transition counts:** `transition_counts` in `models/artifacts/b-vm-markov-001.json` (alpha = 1).
- **State encoding:** `features.state_encoder.discretize_value` and `encode_state`.

**Formula:** P = (n + α) / (row total + 81α), and score = −ln P. All five scores match the recorded `markov_abnormality` to within 1e-9.

**Row 15:** the previous state (2,2,2,2), code 80, never occurred in B calibration (row total 0). Its P is therefore 1/81, giving a score of ln 81 ≈ 4.394.

## B8 `example_windows.csv` (2 data rows)

**Windows chosen** (both from `b-fresh-evaluation-001`):
- **Benign:** row 55, chosen because both models are correct there.
- **Scan:** row 3. It is the first of the scan windows caught by the enhanced model but missed by the baseline (rows 3, 27, 37, 39, 49), under direct scaling with H = 1 at 0%.

**Columns:**
- **Inputs:** raw counts, the raw Markov score, and the direct z-scores for the four counts. The z-scores use B's calibration mean and used SD from B6.
- **Direct-scaling outputs:** the H = 1 models' probability and prediction.
  - **Models:** `experiments/results/shared-calibration-direct-h1-exploratory-001/a-calibration-scaled-{baseline,enhanced}.joblib`.
  - **Check:** recomputed for all 95 windows and matched exactly against the saved `evaluation-001-{baseline,enhanced}-predictions.csv`.
- **A-fixed outputs:** probability and prediction from `experiments/results/fresh-b-replication-001/evaluation-001/00pct-{baseline,enhanced}-predictions.csv`. The label column was checked against the data.

**Results on the scan window (row 3):**

| Scaling | Baseline probability | Enhanced probability |
|---|---:|---:|
| Direct | 0.189 | 0.940 |
| A-fixed | 0.257 | 0.603 |

## Discrepancies

None found. Every recomputed value matched its recorded counterpart.
