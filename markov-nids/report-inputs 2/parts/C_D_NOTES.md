# Sections C and D: analyses and ablations

All of C uses saved predictions only. D is **exploratory**: it was run after the B evaluation captures had already been inspected, it is one seed, and it must not be used to select settings. No file under `experiments/results/`, `models/artifacts/`, `data/` or `docs/` was modified. The D script checked the hashes of the frozen inputs it read, before and after the run (`report-inputs/ablations/d_run_summary.json`, `frozen_hashes_unchanged: true`).

Scripts (not part of the repo) are in `/private/tmp/claude-501/-Users-thomaschoo-Downloads-COMP-631/e029646f-31ed-490a-b816-e658f15f03bf/scratchpad/c_analyses.py` and `d_ablations.py`.

## Sources and checks

- **Direct run at 0%:** `experiments/results/shared-calibration-direct-h1-exploratory-001/evaluation-00{1,2,3}-{baseline,enhanced}-predictions.csv`. These are the protocol 0.1× rows; 0% is identical for every multiplier.
- **A-fixed run at 0%:** `experiments/results/fresh-b-replication-001/evaluation-00{1,2,3}/00pct-{baseline,enhanced}-predictions.csv`. The per-window predictions were saved, so no model had to be reloaded for C.
- **Row order:** each predictions file has the same number of rows as `experiments/results/fresh-b-replication-001/b-fresh-evaluation-00N-augmented.csv` (95/86/94), and its `IS_SCAN` column matches row for row.
- **Confusion counts:** recomputing TP/FP/TN/FN from the per-window predictions reproduces `metrics.csv` at fraction 0 for all 12 run × capture × variant cells.
- **Episodes:** episode *e* of capture *N* is the set of windows that contain at least one packet-attributed scan SYN of scan *e*. The SYN timestamps come from `data/b-fresh-evaluation-00N/finalized/packet-dataset-packet-audit.json` (`scans[e].flows[].timestamp`, 24 SYNs per scan). The scan process start comes from `data/b-fresh-evaluation-00N/scan-*.json` (`start_timestamp`), matched by `scan_id`. The union of episode windows equals exactly the set of `IS_SCAN = 1` windows in every capture (asserted). Each episode spans 3 or 4 windows.
- **Delay definition:** delay = `window_end` of the first flagged window in the episode − the timestamp of the episode's first scan SYN. This is the earliest time a window-level detector could raise an alarm. It is about 10 s when the first window is flagged and the scan started near that window's start; values under 10 s mean the scan started partway through the window. Both scan process start and first SYN are in `c1_episodes.csv`.

## C1. Episode-level detection (`c1_episodes.csv`)

| Run | Model | Episodes detected (≥1 window flagged) | Per capture | First flag on window 1 / 2 | Delay, mean (median, min–max) |
|---|---|---|---|---|---|
| Direct | Baseline | 15 / 15 | 5 / 5 / 5 | 6 / 9 | 10.68 s (10.08, 9.71–12.33) |
| Direct | Enhanced | 15 / 15 | 5 / 5 / 5 | 8 / 7 | 9.35 s (9.99, 2.01–12.33) |
| A-fixed | Baseline | 15 / 15 | 5 / 5 / 5 | 6 / 9 | 10.68 s (10.08, 9.71–12.33) |
| A-fixed | Enhanced | 15 / 15 | 5 / 5 / 5 | 7 / 8 | 10.02 s (10.01, 2.10–12.33) |

- **Every episode is detected by every model.** The Markov feature's gain is entirely within-episode coverage (more windows of each episode flagged), not more episodes found.
- No model ever first flagged an episode later than its second window.
- The direct and A-fixed baselines have identical episode flags.
- The per-window flag strings for each episode (for example `0111`) are in the `baseline_flags` and `enhanced_flags` columns.

## C2. Position of enhanced-only detections (`c2_enhanced_only_position.csv`)

| Run | Enhanced-only scan windows | First | Middle | Last | Only (1-window episode) |
|---|---|---|---|---|---|
| Direct | 15 | 2 | 0 | 13 | 0 |
| A-fixed | 12 | 1 | 0 | 11 | 0 |

Most extra catches are the **last** window of an episode, the tail where the scan's last few probes fall into a mostly benign window. Each row lists the window's counts and Markov score.

## C3. Paired disagreements and McNemar (`c3_disagreements.csv`)

Disagreements are counted over all windows. b = enhanced correct and baseline wrong; c = baseline correct and enhanced wrong.

| Run | Capture 1 (b / c) | Capture 2 | Capture 3 | Pooled b / c | Exact McNemar p (two-sided, pooled) |
|---|---|---|---|---|---|
| Direct | 5 / 5 | 5 / 0 | 5 / 3 | 15 / 8 | **0.210** |
| A-fixed | 5 / 0 | 3 / 2 | 4 / 0 | 12 / 2 | **0.0129** |

- Every b is a scan window the enhanced model caught. Every c is a benign window where the enhanced model raised a false alarm.
- The p-value is the exact binomial test on b vs c. `math.comb` and `scipy.stats.binomtest` agree.
- **Caveat:** windows within an episode, and adjacent windows generally, are correlated, so McNemar's independence assumption does not hold. Treat these p-values as descriptive.

## C4. Feature identity of baseline misses (`c4_feature_identity.csv`)

For each scan window the baseline missed, its 4-count vector (attempts, ports, handshakes, rejects) was compared with the benign windows in the same capture and with all 102 windows of `data/b-vm-calibration-001/finalized/` (the CSV named in `dataset.json`).

| Run | Baseline-missed scan windows | Identical to a benign window, same capture | Identical to a B calibration window | Either | Also missed by enhanced |
|---|---|---|---|---|---|
| Direct | 24 | 4 | 5 | 6 | 9 |
| A-fixed | 23 | 4 | 5 | 6 | 11 |

So 6 of the baseline's misses are literally indistinguishable from real benign windows on the four counts alone. No 4-count model can separate them; only context, such as the Markov transition, can. The remaining misses (18 and 17) have count vectors not seen in benign traffic, but the baseline still scored them below 0.5. The missed vectors are listed per capture.

## C5. Within-network reference (A validation folds)

- **A-fixed scaling: exists.** `experiments/results/a-training-repair-001/summary.json` → `epoch_validation`, documented in `docs/A_TRAINING_REPAIR_001.md` lines 44–66. It uses five blocked A folds, each with 12 consecutive windows containing one scan episode, a one-window margin, and a StandardScaler fit per fold. At the selected 2000 epochs, mean blocked validation F1 is **0.773 for the baseline and 0.760 for the enhanced model**. At 50 epochs it was 0.420 and 0.740. These folds are internal blocks of one previously used A training capture, not an independent test.
- **Direct (calibration) scaling: UNKNOWN.** No A validation-fold results under direct scaling are recorded in `experiments/results/` or `docs/`.

## D. Exploratory ablations (`d_ablations.csv`, `d_markov_score_summary.csv`, `report-inputs/ablations/`)

### Common settings

- Direct calibration scaling: z = (x − benign calibration mean) / max(sd, 1), with A statistics for A rows and B statistics for B rows. There is no internal StandardScaler.
- Classifier settings from `experiments/plans/shared-calibration-direct-001/config.yaml`: 32/16 ReLU, SGD with constant learning rate 0.01, batch 32, α = 0.0001, 2000 epochs, seed 631, threshold 0.5.
- The reference rows (`reference_direct_h1`) come from `experiments/results/shared-calibration-direct-h1-exploratory-001/metrics.csv` at multiplier 0.1.
- `mean` rows give the mean of the per-capture precision, recall and F1, and the pooled TP/FP/TN/FN.
- Runtimes: D1 1.2 s, D2 under 0.1 s, D3 14 s.

### D1. Baseline plus the previous window's 4 counts (8 inputs)

- Inputs are the current and previous window counts, both z-scored with the network's calibration statistics.
- For the first window of each capture, the "previous" counts are its own counts. No transitions cross captures.
- A training rows were checked to be a single run in consecutive 10-s order.
- The model is saved in `ablations/d1-previous-window-baseline-exploratory/model.joblib`.

| Model | Capture 1 | Capture 2 | Capture 3 | Mean F1 | Pooled TP / FP |
|---|---|---|---|---|---|
| Baseline (4 counts), reference | 0.500 | 0.800 | 0.690 | 0.663 | 25 / 0 |
| Enhanced (4 counts + Markov), reference | 0.667 | 1.000 | 0.811 | 0.826 | 40 / 8 |
| **D1: 4 counts + previous 4 counts** | **0.800** | **0.929** | **0.813** | **0.847** | **36 / 0** |

Giving the baseline the raw previous-window counts recovered all of the Markov gain in this run (0.847 vs 0.826), with zero false positives. This suggests much of the Markov feature's benefit comes from temporal context, the previous window, rather than from benign-calibrated probabilities as such. It is one seed and exploratory, and it should be reported as such.

### D2. Enhanced model with B scored by A's Markov model

- This reuses the saved direct enhanced model (`a-calibration-scaled-enhanced.joblib`) with prediction only, no retraining.
- B evaluation windows were rescored with `models/artifacts/a-vm-markov-001.json` instead of B's model.
- Rescoring with B's model reproduced the saved Markov column, and the saved model reproduced the saved predictions (both checked).

| Markov model used for B | Capture 1 | Capture 2 | Capture 3 | Mean F1 | Pooled TP / FP |
|---|---|---|---|---|---|
| B's own (reference) | 0.667 | 1.000 | 0.811 | 0.826 | 40 / 8 |
| **A's (mismatched)** | **0.417** | **0.786** | **0.667** | **0.623** | **26 / 7** |

With the wrong network's Markov model, the enhanced model falls below even the 4-count baseline (0.663). Network-specific calibration matters. Mean scores of scan / benign windows were 3.27–3.77 / 2.16–2.23 under A's model, against 3.94–4.50 / 1.85–2.00 under B's, so A's model separates the two less.

### D3. Target-only control

- Fresh models were trained from scratch only on the B adaptation subsets, scaled with B calibration statistics, with all settings as above.
- The subsets are the same nested subsets the fine-tuning experiments used, under both samplings: `balanced` (scattered, seed 631) and `contiguous_balanced`. Sizes: 2 / 12 / 24 / 61 rows, with 1 / 6 / 12 / 30 scan windows.
- Models are saved in `ablations/d3-target-only-exploratory/`.

Mean F1 over the three captures:

| Fraction (rows) | Baseline, scattered | Enhanced, scattered | Baseline, contiguous | Enhanced, contiguous | Reference: A-trained enhanced, fine-tuned 0.1× |
|---|---|---|---|---|---|
| 1% (2) | 0.476 | 0.440 | 0.530 | 0.554 | 0.822 |
| 5% (12) | 0.324 | 0.253 | 0.671 | 0.765 | 0.833 |
| 10% (24) | 0.805 | 0.662 | 0.820 | 0.633 | 0.826 |
| 25% (61) | 0.822 | 0.591 | 0.828 | 0.490 | 0.840 |

- With 1–5% target data, models trained only on B are poor; they flag most windows (pooled FP 20–171).
- With 24–61 labeled B windows, a target-only **baseline** reaches 0.805–0.828. That is close to the A-trained enhanced model (0.826–0.840), which uses no labeled B data.
- Target-only **enhanced** models are worse than target-only baselines at 10–25%, and unstable. The raw Markov score is not standardized, and with few rows this likely hurts SGD, but that was not tested.
- These are single-seed results on small subsets.

## UNKNOWN

- **C5:** within-network A validation under direct scaling was never run or recorded.
