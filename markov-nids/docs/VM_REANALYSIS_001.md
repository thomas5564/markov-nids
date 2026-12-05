# Existing B data reanalysis after A training repair

## Result

The repaired models perform better on the existing B capture. Using the same
corrected B labels for both old and new models, unadapted baseline F1 improves
from 0.500 to 0.800, and enhanced F1 improves from 0.800 to 0.929. Fine-tuning still
provides no classification improvement at any nonempty tested fraction.

This is a reanalysis of already inspected data, not an independent confirmation
or a newly collected holdout. The epoch budget, seed, threshold, packet-matching
settings and model architecture were fixed from the A-only repair before this
rerun. No B scores were used to change those settings. Slides remain unchanged.

## Consistent labels and partition separation

The packet reconstruction now accepts an explicitly declared B adaptation or
B evaluation partition; its default remains restricted to A training. The same
exclusive port 24 anchor, ordered port sequence, three-second delay, unique-flow
matching, no-payload requirement and 0.1-second tolerance used on A were applied
to B without retuning. Missing or ambiguous matches cause failure rather than
inferred labels. All 120 SYNs were attributed in each B mixed capture.

In each B partition, five startup-only windows changed from positive to benign.
The window membership, ordering and four aggregate features remain unchanged.
Raw captures and original manifests are preserved. The revised target is at least
one protocol-attributed scan SYN in the window.

| Partition | Windows | Benign | Scan-positive | Scan episodes |
|---|---:|---:|---:|---:|
| B adaptation | 90 | 75 | 15 | 5 |
| B evaluation | 92 | 77 | 15 | 5 |

The benign B Markov model is unchanged and still uses its separate calibration
capture. A scaling remains fixed. Only the separate adaptation capture supplies
fine-tuning updates. Evaluation supplies reporting only.

## Fair before/after comparison

All entries below use the **same corrected 92-window B evaluation target** and
no fine-tuning. The old models were trained under the original process-overlap
target; the repaired models use packet labels and the A-selected 2000-epoch budget.
This comparison measures the combined repair, not the isolated effect of epochs.

| Model | Version | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | Original | 1.000 | 0.333 | 0.500 | 5 | 0 | 77 | 10 |
| Baseline | Repaired | 1.000 | 0.667 | 0.800 | 10 | 0 | 77 | 5 |
| Enhanced | Original | 1.000 | 0.667 | 0.800 | 10 | 0 | 77 | 5 |
| Enhanced | Repaired | 1.000 | 0.867 | 0.929 | 13 | 0 | 77 | 2 |

The original report's 0.400/0.667 scores used 20 process-overlap positives; they are
not directly comparable to the revised 0.800/0.929 scores. Simply removing five
startup-only positives improves apparent recall even without changing the model.
Evaluating the original models on the corrected target separates that label effect
from the combined training repair.

After repair, enhanced F1 exceeds baseline F1 by 0.129 in absolute score. The
extra feature corresponds to three additional correctly classified positive
windows, with no observed false positives in this capture. Both models improve,
but the Markov advantage is smaller than the original process-label comparison.

## Repeated fine-tuning

Five epochs at learning rate 0.001 start independently from each repaired A model.
Sampling remains the same nested, label-independent permutation with seed 631.
No resampling, rebalancing, threshold adjustment or additional training follows
inspection of these results.

| Adaptation | Rows / positives | Baseline precision | Recall | F1 | Enhanced precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0 / 0 | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |
| 1% | 0 / 0 | — | — | Skipped | — | — | Skipped |
| 5% | 4 / 0 | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |
| 10% | 9 / 1 | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |
| 25% | 22 / 1 | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |

The 25% subset now has one real probe-containing positive, rather than three
process-overlap positives. Probability values change during adaptation, but every
condition retains the same hard predictions as 0%. The 1% condition still rounds to
zero rows; this reanalysis cannot establish its effectiveness.

![Reanalysis F1 by adaptation](../evaluation/figures/vm-reanalysis-001/f1-by-adaptation.png)

## Artifacts and reproduction

- Repaired-model conditions: `experiments/results/vm-reanalysis-001/summary.json`.
- Flat metric table: `experiments/results/vm-reanalysis-001/metrics.csv`.
- Original models on corrected targets:
  `experiments/results/vm-reanalysis-001-original-models/summary.json`.
- Timestamped window predictions, model files and sidecar metadata are saved for
  each evaluated condition in the repaired-model result directory.
- Derived inputs and packet audits:
  `data/processed/b-vm-{adaptation,evaluation}-001-packet-labels*.json` and `.csv`.
- Unchanged-source/slides checks:
  `experiments/results/vm-reanalysis-001/preservation-check.json`.

To repeat repaired-model reporting and adaptation into a new directory:

```sh
python -m experiments.run_fewshot \
  --baseline experiments/results/a-training-repair-001/a-repaired-baseline.joblib \
  --enhanced experiments/results/a-training-repair-001/a-repaired-enhanced.joblib \
  --adaptation data/processed/b-vm-adaptation-001-packet-labels-augmented.json \
  --evaluation data/processed/b-vm-evaluation-001-packet-labels-augmented.json \
  --config experiments/results/a-training-repair-001/selected-config.yaml \
  --output experiments/results/vm-reanalysis-reproduced
```

The paired runner now verifies shared raw A training provenance when the enhanced
model's manifest differs because of augmentation. It still accepts a pair trained
from the same augmented manifest, checks frozen settings and scalers, and rejects
partition overlap. Regression coverage includes both manifest representations and
explicit B role checks. All 95 project tests pass. Every pre-existing presentation
file, original result, repaired A model and original B session file is unchanged.

## Conclusion

The repaired pipeline produces better detection on the available B data, with an
observed Markov augmentation advantage and no measured fine-tuning gain. These
numbers supersede the old scores for the revised packet-window target. They remain
exploratory: one reused capture contains five correlated episodes, synthetic
traffic and one scan profile. They do not establish a statistically reliable or
general cross-network benefit. No additional collection was needed for this rerun.
