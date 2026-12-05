# Fresh Network B replication 001

Analysis completed 27 October 2026. Three new, separately collected B evaluation
captures test the previously fixed repaired A model pair. Protocol settings and
artifact hashes were recorded before these evaluations in
`experiments/plans/fresh-b-replication-001/plan.json`. Earlier B results remain
separate. Failed clock-check attempts were excluded; these results use only the
completed captures downloaded under the specified run IDs.

## Main finding

Markov augmentation improves F1 and recall in all three fresh captures.
Five-epoch balanced fine-tuning produces no change in predicted labels at any
predefined fraction. The improvement is observed in this laboratory setup; three
captures with the same A training run and one topology do not establish broad
cross-network generalization or statistical significance.

| Capture | Windows / positive | Baseline F1 | Precision | Recall | Enhanced F1 | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| 001 | 95 / 15 | 0.522 | 0.750 | 0.400 | 0.786 | 0.846 | 0.733 |
| 002 | 86 / 15 | 0.800 | 1.000 | 0.667 | 0.867 | 0.867 | 0.867 |
| 003 | 94 / 19 | 0.690 | 1.000 | 0.526 | 0.848 | 1.000 | 0.737 |

Enhanced-minus-baseline F1 differences are +0.264, +0.067 and +0.159.
Mean capture F1 is 0.670 baseline and 0.834 enhanced. These metrics apply at
0%, 1%, 5%, 10% and 25%, since the fine-tuned predictions are unchanged.

As a secondary descriptive summary, pooling the three captures gives:

| Model | TP | FP | TN | FN | F1 | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 26 | 2 | 224 | 23 | 0.675 | 0.929 | 0.531 |
| Enhanced | 38 | 4 | 222 | 11 | 0.835 | 0.905 | 0.776 |

Across 275 windows and 15 scan episodes, enhanced detection finds 12 more positive
windows and produces two additional false positives. In capture 002 its precision
is lower despite higher F1. Correlated windows are not independent replications;
pooled F1 differs from mean capture F1.

## Adaptation

The separate adaptation run `b-balanced-adaptation-002` contains 246 full windows:
141 benign and 105 positive, from 35 scan episodes. Seeded balanced nested
subsets use unique rows and are identical for both model variants.

| Fraction | Selected rows | Benign | Positive |
|---|---:|---:|---:|
| 0% | 0 | 0 | 0 |
| 1% | 2 | 1 | 1 |
| 5% | 12 | 6 | 6 |
| 10% | 24 | 12 | 12 |
| 25% | 61 | 31 | 30 |

Every nonzero fraction is evaluated. Five epochs at learning rate 0.001 change
probabilities (largest absolute shift approximately 0.01452), but no probability
crosses the fixed 0.5 decision threshold. This establishes no measured
classification benefit from this fine-tuning protocol; it does not imply the
weights or probabilities were unchanged. Balanced fractions describe the share
of an already-labeled pool used for updates, not total labeling cost.

## Verification and frozen settings

- Original downloaded manifests, CSVs and PCAPs were preserved. Dataset, packet
  audit, scan metadata, config, clock log and PCAP hashes match their declarations.
- All sessions report completed with clock checks. Maximum recorded clock drift
  is 1.706 ms for adaptation and 2.444, 0.438, 0.301 ms for evaluation 001–003,
  below the unchanged 100 ms threshold.
- All captures match the frozen config, seeds and schedules. Packet audits contain
  24 attributed SYN flows per episode. Two partial capture-edge windows are
  excluded in each run. Complete draining windows remain included.
- A/B share the existing low-intensity scan behavior. No slower profile is used.
- The fixed benign-only `b-vm-markov-001.json` supplies B scores; no new calibration
  is fitted. The scoring pipeline rebuilds and verifies calibration counts.
- Repaired A model hashes match the recorded plan before and after analysis.
  Both models retain the same classifier settings and original A scaling.
- The paired runner checks separate calibration/adaptation/evaluation sources,
  matching A training provenance and frozen feature scalers. Each condition starts
  from the original A model, independently of other fractions and captures.
- Evaluation labels and results were not used to change parameters or thresholds.
  One A training capture, one adaptation pool and one B calibration capture remain
  shared across all three evaluation sessions. No alternate adaptation seeds or
  independent A retrainings are tested.

## Artifacts and reproduction

`experiments/results/fresh-b-replication-001/` contains:

- `verification.json`: per-run provenance and clock checks.
- `metrics.csv`: all 30 capture/fraction/model metric rows.
- `aggregate.json`: secondary pooled metrics and probability/prediction changes.
- `*-augmented.json` and CSV: immutable-source B Markov augmentation.
- `evaluation-001/` through `evaluation-003/`: full settings, source hashes,
  nested subset indices, model artifacts and per-window predictions for every
  condition. Prediction rows align with the corresponding augmented CSV.

`experiments/analyze_fresh_b.py` performs verification, scoring and paired
experiments. Run from `markov-nids` with the parent environment:

```sh
PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_fresh_b
```

It refuses to overwrite the existing output directory. Reproduction requires a
new output directory set in the script, or an isolated checkout; retain these
results. Historical absolute VM paths in source manifests are preserved as
acquisition provenance; the analysis verifies their local downloaded equivalents.

The next reporting step is to include these fresh results alongside the pilot,
with separate balanced-adaptation labeling and the precision/recall tradeoff.
Additional tuning against these evaluation captures would require a new holdout.
