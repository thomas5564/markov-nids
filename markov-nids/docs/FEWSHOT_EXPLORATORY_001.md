# First exploratory few-shot adaptation sweep

Ran the predefined fine-tuning sweep using the original A low-intensity model
pair, the provisional `b-adaptation-001` pool, and the separate, previously
inspected `b-lowintensity-evaluation-001` capture. This is exploratory; it is not
a fresh confirmatory evaluation or a repair of the capture clock problems.

## Fixed protocol

- Adaptation: 129 packet-labeled windows from four scans, 116 benign and 13 scan.
- Evaluation: exactly the same 103 interior windows and packet labels used in
  the earlier exploratory comparison: 100 benign and three scan windows.
- One label-independent seeded permutation (seed 631), nested fraction subsets.
- Each model/fraction starts from an independent copy of the original A model.
- Five epochs at learning rate 0.001 for each nonzero fraction; no updates at 0%.
- Original A scalers, threshold 0.5 and B benign Markov calibration stay fixed.
- No timestamp shifting, class rebalancing, threshold search or parameter tuning.

The evaluation CSV was wrapped in a hash-verified manifest and augmented with
B Markov scores for the generic runner. Its windows, labels and recomputed scores
match the prior exploratory prediction artifact. Adaptation, B calibration,
evaluation and A training have separate run/source identities under the existing
split checks. The evaluation data never enters gradient updates or scaler fitting.

## Results

| Adaptation fraction | Rows | Scan rows | Baseline F1 | Enhanced F1 |
|---|---:|---:|---:|---:|
| 0% | 0 | 0 | 0.000 | 0.500 |
| 1% | 1 | 0 | 0.000 | 0.500 |
| 5% | 6 | 1 | 0.000 | 0.500 |
| 10% | 12 | 4 | 0.000 | 0.500 |
| 25% | 32 | 5 | 0.000 | 0.500 |

At every fraction, baseline has TP=0, FP=0, TN=100, FN=3; precision and recall
are reported as zero (precision uses the zero-division convention because there
are no predicted positives). Enhanced has TP=1, FP=0, TN=100, FN=2; precision=1,
recall=1/3 and F1=0.5. Fine-tuning changes no thresholded decisions on this capture.
The enhanced model's difference was already present at 0%; it is not an
improvement caused by B adaptation in this sweep.

## Update and integrity verification

Reloaded all ten model artifacts. Every adapted scaler mean/scale equals its
original A model's scaler. Paired variants share selected adaptation indices.
All original models and metadata remained byte-for-byte unchanged by hash.
The 0% metrics exactly reproduce the previous matched-A exploratory result.

Nonzero conditions have five recorded epoch losses, reduced active SGD rate
0.001, and nonzero coefficient changes: optimization actually ran. At 25%,
coefficient L2 changes are approximately 0.002599 (baseline) and 0.002576
(enhanced). Maximum probability changes relative to 0% are about 0.002446 and
0.004117 respectively; neither changes a decision at the fixed 0.5 threshold.
The unchanged F1 is not evidence that weights failed to update.

## Artifacts and reproduction

Results are in `experiments/results/fewshot-lowintensity-exploratory-001/`:

- `summary.json`: full configuration, source hashes, class counts, row indices,
  losses, metrics, confusion counts and runtime versions.
- Ten fraction/variant joblib models with matching metadata and prediction CSVs.
- `exploratory-context.json`: input/result hashes and explicit limitations.
- `update-verification.json`: coefficient/probability changes and decision counts.

Evaluation manifests are
`data/processed/b-lowintensity-evaluation-001-packetlabels.json` and its
`-enhanced.json` companion. Raw source capture data and prior results are retained.
To reproduce to a new output directory from `markov-nids`:

```sh
python -m experiments.run_fewshot \
  --baseline models/artifacts/a-lowintensity-training-001-baseline.joblib \
  --enhanced models/artifacts/a-lowintensity-training-001-enhanced.joblib \
  --adaptation data/processed/b-adaptation-001-enhanced.json \
  --evaluation data/processed/b-lowintensity-evaluation-001-packetlabels-enhanced.json \
  --output experiments/results/fewshot-lowintensity-exploratory-reproduction
```

## Limits and interpretation

The adaptation collection has a large and changing Mac/VM clock discrepancy;
packet-time labels identify scans but do not establish correct wall-clock window
durations. Evaluation was inspected before this follow-up was designed. There
are four adaptation scans, only one evaluation scan, and three correlated positive
evaluation windows. The 1% subset has just one benign sample; even 25% supplies
only five scan-labeled rows. A training also contains only three positive windows.
No subset was altered to force additional positives or obtain a preferred result.

This sweep shows no detection improvement from the specified fine-tuning protocol
on these particular datasets. It does not establish that fine-tuning is generally
ineffective or that Markov's one-window difference is reliable. Do not choose
new learning rates/epochs by trying to improve this reused evaluation capture.
A stronger study needs stable acquisition timing, more independent training and
adaptation scans, a predeclared validation protocol, and fresh evaluation captures.
