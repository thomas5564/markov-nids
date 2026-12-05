# Fresh VM-only B evaluation: first complete pilot

> **Subsequent A-only audit:** See [A_TRAINING_REPAIR_001.md](A_TRAINING_REPAIR_001.md).
> Training labels and optimization have since been revised. These B scores belong
> to the original models and process-overlap labels, not the repaired models.


The independent `b-vm-evaluation-001` capture completes this pilot's separation of
A calibration/training and B calibration/adaptation/evaluation. Old Mac/uplink0
captures and their results remain separate. All classifiers, adaptation subsets,
scalers, thresholds and Markov calibration were fixed before evaluation.

## Verification and ground truth

The session has 29,728 packets and 92 full 10-second windows: 72 benign and
20 positive across five scan episodes. Two partial edge windows were excluded.
All source hashes match the copied acquisition metadata. Independent offline
finalization reproduces the stable-sorted PCAP, extracted windows and labeled CSV
byte-for-byte. Stable sorting repairs 64 adjacent timestamp reversals without
altering original record bytes or timestamp precision. Across 1,880 clock samples,
maximum measured elapsed clock error was 0.000936 seconds.

Successful scan process intervals supply ground truth via half-open window overlap.
Port-24 SYN anchors from the VM client agree with all five scan intervals. A positive
window can contain both benign and scan traffic. Window-level detection counts must
not be interpreted as counts of independently detected attacks. Ubuntu provenance
paths remain unchanged and were explicitly mapped to local imported files.

Evidence: `data/processed/b-vm-evaluation-001-verification.json`.
The frozen acquisition config matches the earlier new-VM sessions.

## Cross-network performance

Scan is the positive class. Precision, recall and F1 use threshold 0.5.

| Adaptation | Rows / positives | Baseline precision | Recall | F1 | Enhanced precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0 / 0 | 1.000 | 0.250 | 0.400 | 1.000 | 0.500 | 0.667 |
| 1% | 0 / 0 | — | — | skipped | — | — | skipped |
| 5% | 4 / 0 | 1.000 | 0.200 | 0.333 | 1.000 | 0.500 | 0.667 |
| 10% | 9 / 1 | 1.000 | 0.250 | 0.400 | 1.000 | 0.500 | 0.667 |
| 25% | 22 / 3 | 1.000 | 0.250 | 0.400 | 1.000 | 0.500 | 0.667 |

At 0%, baseline TP=5, FP=0, TN=72, FN=15. Enhanced TP=10, FP=0, TN=72, FN=10.
Enhanced F1 is 0.267 higher in absolute score, with five more positive windows
correctly classified. It still misses half the positive windows. Observing no
false positives in this capture does not imply zero population false-positive risk.

Fine-tuning yields no gain over 0% for either variant. Baseline loses one true
positive at 5%; other evaluated baseline conditions retain TP=5. Enhanced predictions
are unchanged across all evaluated fractions. Small subsets limit interpretation:
1% rounds to zero under the predefined floor policy, and the 5% subset has no scan
examples. No rounding, seed, class balance or thresholds were changed after viewing
results. No claim about the untested 1% condition is supported.

## Method and artifacts

`experiments.evaluate_saved` loads the previously saved conditions from
`experiments/results/vm-finetune-001`. It checks artifact hashes, actual adaptation
membership against the configured seeded permutation, A model provenance and
unchanged scalers. It requires a shared benign B Markov model and separate capture
partitions. Baseline and enhanced source manifests differ because augmentation
adds a feature; their source-manifest binding verifies identical A training rows.
It performs no fitting, fine-tuning, threshold adjustment or model selection.

Results are in `experiments/results/vm-evaluation-001/summary.json`, `metrics.csv`
and eight per-condition prediction CSVs with timestamps and probabilities.
No evaluation metrics were added to the pre-evaluation fine-tuning artifacts.
The enhanced evaluation input is `data/processed/b-vm-evaluation-001-augmented.json`.
Existing A models, B calibration, prepared models and old pilots were preserved.

Reproduce into a **new** output directory:

```sh
python -m experiments.evaluate_saved \
  --prepared experiments/results/vm-finetune-001 \
  --evaluation data/processed/b-vm-evaluation-001-augmented.json \
  --output experiments/results/vm-evaluation-001-reproduced
```

The F1 figure is in `evaluation/figures/vm-evaluation-001/f1-by-adaptation.pdf`
and `.png`. To regenerate on macOS with Swift Charts and command-line tools:

```sh
python -m evaluation.plots \
  --results experiments/results/vm-evaluation-001 \
  --output evaluation/figures/vm-evaluation-001/f1-by-adaptation
```

The delivered PNG/PDF work on other platforms; optional figure rendering uses
macOS frameworks and adds no Python dependencies. The updated 12-slide PowerPoint
is `presentation/output/markov-nids-vm-results-001.pptx`, with native editable tables,
a quantitative chart and an embedded data workbook. Speaker notes cite sources.
The previous preliminary presentation is preserved. Native PowerPoint visual
inspection remains unavailable on this host; structural/geometry/workbook checks
passed, and the standalone figure was visually inspected.

## Interpretation and remaining work

This completes one end-to-end controlled pilot. It supports an observed Markov
augmentation advantage on this holdout, with no measured fine-tuning improvement.
It does not establish a reliable generalization benefit: five scan episodes share
one capture, services and traffic are synthetic, only one configured scan profile
was tested, and both models still miss positive A training windows. No confidence
interval or significance claim treats correlated windows as independent samples.

No more traffic collection is needed to finish this pilot. A larger study would
need independent capture-level repetitions, a larger adaptation pool for nonempty
1% coverage, and separate A-only validation before any model-selection changes.
Do not adjust settings against these B evaluation scores.

## Validation

All 90 project tests passed across the full sandbox run and a permitted rerun of
three socket tests. The initial sandbox blocked local socket binding for those
three tests; they passed outside the sandbox. The new evaluator has regressions
for changed model artifacts, changed subset membership, and holdout evaluation
without model fitting. An independent reporting pass reproduces all condition
results and all prediction/metric CSVs exactly; evidence is saved in
`experiments/results/vm-evaluation-001/reproduction-check.json`.
