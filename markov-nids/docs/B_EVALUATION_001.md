# First zero-shot cross-network evaluation: b-evaluation-001

Evaluated the two saved Network A MLPs on a separate scaled Network B mixed
capture. The classifier weights, thresholds, and saved Network A feature scalers
were used unchanged. The enhanced inputs were scored by the benign-only B
Markov model from `b-calibration-002`. No fitting, fine-tuning, threshold changes
or parameter selection used this evaluation data.

## Dataset preparation and provenance

The imported `data/b-evaluation-001-windows.csv` contains 98 continuous,
epoch-aligned 10-second windows. Selected the 60 generation windows in
`[1792555750, 1792556350)`, using the benign runner metadata (seed 2201,
600 seconds), and excluded 38 trailing drain/idle windows. This selection
policy matches prior A training and A/B calibration preparation.

The completed scan interval is `[1792555812.020551, 1792555918.245989)`.
Half-open overlap labels 11 positive and 49 negative windows. Both runner and
scan config hashes match the current config. The effective B generator profile
matches B calibration except for its independent seed.

Traffic totals are 3,732 attempts, 667 completed handshakes, and 3,065 rejections.
The benign runner reports 657 events, 652 successful sessions, five failures,
and zero modeled-outcome mismatches. The differences are 3,075 attempts,
15 handshakes and 3,060 rejections, consistent with the configured scan size.
Aggregate agreement is not packet-level attribution.

Raw PCAP data remains in Ubuntu and was not independently verified/hashed here.
Manifests record the imported CSV, generator and scan hashes and this limitation;
no fake PCAP-backed capture session was created. Labels rely on aligned clocks,
complete scan metadata and the controlled capture workflow. Process intervals
approximate packet-level scan timing. First-window coverage relies on starting
capture before generation, not an independent raw packet inspection.

## Results

| Model | F1 | Precision | Recall | TP | FP | TN | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline: four counts | 1.000 | 1.000 | 1.000 | 11 | 0 | 49 | 0 |
| Enhanced: four counts + Markov | 1.000 | 1.000 | 1.000 | 11 | 0 | 49 | 0 |

Enhanced-minus-baseline F1 is zero. This capture shows no measured improvement
from the additional Markov feature. It does not establish that the methods are
equivalent or that either generalizes reliably. There is one evaluation capture
and one scan; its positive windows are correlated, not independent attacks.
The scan probes many distinct ports and closed services, unlike this lab's
benign traffic, so the raw features can already be strongly discriminative.
No scenario or hyperparameter was changed in response to the result.

## Saved artifacts and checks

- `data/processed/b-evaluation-001.csv` and `.json`: selected labeled evaluation rows.
- `data/processed/b-evaluation-001-enhanced.csv` and `.json`: B Markov scores and provenance.
- `evaluation/results/b-evaluation-001.json`: metrics, confusion counts, model,
  metadata, config/source hashes, settings, class counts and runtime versions.
- `evaluation/results/b-evaluation-001-predictions.csv`: per-window ground-truth
  labels, Markov scores, both probabilities, and both predicted labels.

Verified all window intervals/counts, complete scan containment in the selected
interval, matching profile/config metadata, and separate calibration/evaluation
run IDs. Augmentation reconstructed B calibration and recomputed scores through
`verify_augmentation`. Both classifiers share the same training-manifest hash
and settings; prediction uses the saved feature order and threshold 0.5.
Scaler means/scales and classifier weights were checked before/after prediction,
and all saved model artifact hashes remained unchanged. No held-out rows were
used for normalization. Model training settings remain those chosen on A.

The original timestamp-mismatched A run and sparse B pilot were not included.
Keep this entire B capture reserved for evaluation, including its excluded tail.
Further work should report additional independent evaluation captures under the
fixed protocol and separate adaptation data for the predefined few-shot study.
Do not tune using this evaluation capture or modify scenarios merely to obtain
an apparent Markov advantage. Initial small calibration and training coverage
remain limitations.
