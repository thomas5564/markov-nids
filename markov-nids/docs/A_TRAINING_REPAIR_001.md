# A training diagnosis and repair

## Findings

The original low training recall had two demonstrated causes: an overly broad
process-overlap label definition and a prematurely short training budget.
Original models, raw captures, B results and all presentation files are preserved.
This repair reads Network A data only.

### Five positive windows contained no scan SYNs

The original labeler marks every window overlapping the Nmap process interval as
positive. In this recorded protocol, Nmap waits about three seconds before its
first probe. In each of the five A scans, the process starts in one window and
the first probe arrives in the next. Five windows therefore contained only benign
connection attempts but had positive process-overlap labels.

This is a target-definition problem, not a clock-offset problem. The original
labeler implements its declared process-overlap policy correctly, but that policy
is unsuitable for asking whether a window contains actual scan connection attempts.

A new A-only reconstruction attributes all **120 scan SYNs** (24 per episode) using
an exclusive port-24 anchor, the recorded ordered target/port scan protocol,
three-second cadence, no-retry metadata and absence of client application payload
on each candidate scan flow. The benign generator sends application payload on its
normal successful sessions. Background failed connections are excluded by the
unique per-target cadence match. The matcher requires exactly one candidate for
every expected probe and fails on ambiguity or missing packets. No predictions,
feature thresholds, rejection-count rules or B observations determine labels.

The revised target is **at least one attributed scan SYN in the window**. All94
rows and all feature values stay the same; five labels change from 1 to 0, leaving
**79 benign and 15 scan-positive windows**. No probe-containing weak edge window is
removed. This is an explicit, versioned policy revision, not a silent replacement
of the original ground truth. It is a narrow lab-protocol reconstruction, not a
general-purpose packet attack labeler.

Detailed flow matches and all changed rows are in
`experiments/results/a-training-repair-001/a-training-packet-labels-packet-audit.json`.

### Fifty epochs did not provide adequate optimization

Original training loss was still decreasing at epoch 50: baseline loss was about
0.544 and enhanced loss about 0.504. Continued A-only diagnostic training improved
fit, confirming that the original budget contributed to the problem.

The repair compares shared epoch budgets 50, 200, 500, 1000 and 2000 using five blocked
A folds. Each validation block contains 12 consecutive windows and one scan episode;
training excludes that block and its adjacent one-window margins. Each fold fits
its scaler only on its training rows. A benign-only Markov calibration stays fixed.
Each candidate uses the same architecture, seed, threshold and settings for both
variants. The criterion is mean validation F1 averaged over folds and variants,
with fewer epochs breaking ties.

| Epochs | Baseline mean blocked F1 | Enhanced mean blocked F1 | Paired mean |
|---|---:|---:|---:|
| 50 | 0.420 | 0.740 | 0.580 |
| 200 | 0.653 | 0.747 | 0.700 |
| 500 | 0.773 | 0.747 | 0.760 |
| 1000 | 0.773 | 0.720 | 0.747 |
| 2000 | 0.773 | 0.760 | 0.767 |

The rule selects 2000 epochs for both final models. These are internal validation
blocks from one previously used training capture, not independent A test runs.
The small advantage over 500 epochs should not be interpreted as a stable optimum.
No B data or evaluation scores enter selection. Final training uses all 94 A rows,
and scaling is fitted on those training inputs only.

## Results on the same corrected A training labels

The before/after comparison below evaluates both old and new models on the **same
15-positive label revision**. It separates training improvement from label changes.

| Model | Epochs | Precision | Recall | Training F1 |
|---|---:|---:|---:|---:|
| Original baseline | 50 | 0.833 | 0.333 | 0.476 |
| Repaired baseline | 2000 | 1.000 | 0.667 | 0.800 |
| Original enhanced | 50 | 1.000 | 0.667 | 0.800 |
| Repaired enhanced | 2000 | 0.917 | 0.733 | 0.815 |

These are training diagnostics, not new cross-network performance results. The
old report's A training F1 values 0.385/0.667 used the original 20-positive labels;
they must not be used as a same-target comparison against this table.

## What remains unresolved

The repaired baseline detects 10/15 positive windows and the enhanced detects 11/15.
Every remaining false negative is a final scan window containing only three
successful probes to open port 8080. With aggregate counts, this weak activity
resembles ordinary successful connections. For baseline input (25, 3, 25, 0), two
benign rows and one genuinely scan-positive row have exactly identical features.
A deterministic baseline classifier cannot classify all three correctly. Its
maximum possible training accuracy under these features is 93/94; that is an
accuracy bound, not an F1 or generalization bound. The enhanced inputs no longer
have an exact opposite-label duplicate, but similar windows remain difficult.

It would be incorrect to claim that all remaining misses are mathematically
unavoidable, or that forcing perfect memorization would establish good detection.
The repair fixes the demonstrated startup-label issue and improves optimization;
feature observability and independent validation remain limitations. The large
original gap between variants also shrinks on the revised A target. The previous
B table cannot establish a final Markov benefit for the repaired models.

## Engineering changes and artifacts

- `features/scan_packets.py`: strict A-only protocol reconstruction, unique matching
  and refusal of incomplete/ambiguous packet evidence.
- `models/diagnostics.py`: training confusion behavior, missed-positive probabilities,
  loss endpoints, contradictory feature vectors and unavoidable-error bounds.
- `models/train.py`: every newly saved model includes those diagnostics; the CLI
  prints fit warnings, so weak fit is no longer hidden behind a single F1 value.
- `experiments/repair_a_training.py`: reproducible A-only label revision, shared
  epoch selection and paired retraining. It refuses existing output directories.
- `configs/a-training-repair.yaml`: explicit reconstruction and A validation settings.
- `experiments/results/a-training-repair-001/selected-config.yaml`: selected training
  config. The legacy default and all frozen acquisition configs remain unchanged.

New model files and complete diagnostics are inside
`experiments/results/a-training-repair-001/`, including
`a-repaired-baseline.joblib`, `a-repaired-enhanced.joblib` and `summary.json`.
Saved model predictions reproduce exactly after reload and deterministic retraining.

Reproduce into a fresh directory from the project root:

```sh
python -m experiments.repair_a_training \
  --session data/a-vm-training-001 \
  --config configs/a-training-repair.yaml \
  --markov models/artifacts/a-vm-markov-001.json \
  --baseline models/artifacts/a-vm-baseline-001.joblib \
  --enhanced models/artifacts/a-vm-enhanced-001.joblib \
  --enhanced-manifest data/processed/a-vm-training-001-augmented.json \
  --output experiments/results/a-training-repair-reproduced
```

The revised models have **no fresh B evaluation**. The old B holdout has already
been inspected and retains process-overlap labels; do not attach its published
scores to these new artifacts. Future confirmation requires a consistent packet
labeling policy across partitions and an independent holdout. No new collection
was necessary to diagnose and repair A training. Slides were not modified.

## Verification

All 93 project tests pass. New regression tests cover missing or ambiguous probe
matches, startup-window label correction without feature or source changes,
refusal to use B evaluation as repair input, and contradictory-input diagnostics.
Byte-for-byte preservation checks confirm that every pre-existing presentation
file, original A model artifact and original B evaluation result is unchanged.
Evidence is in `experiments/results/a-training-repair-001/preservation-check.json`.
