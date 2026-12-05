# Network A mixed dataset: a-training-002

Prepared labeled and Markov-augmented training datasets from the imported
`data/a-training-002-windows.csv`, completed scan metadata, and benign generator
metadata. This is a training-only run, separate from `a-calibration-001`.
The previous `a-training-001` timestamp-mismatched data was not used.

## Interval and labels

The source contains 82 continuous 10-second windows. Selected the 60 generation
windows in `[1792550830, 1792551430)`, using the benign runner's start and
600-second duration (seed 1201). Excluded 22 post-generation/draining windows,
consistent with selecting the generation interval for initial calibration.
The scan interval `[1792550862.349291, 1792550968.489303)` lies inside this range.
Half-open interval overlap labels 11 windows positive and 49 negative. No class
balancing or row shuffling was applied during dataset preparation.

The scan completed with return code zero and its configuration hash matches the
current config. Selected traffic totals are 5,518 attempts, 2,447 completed
handshakes, and 3,071 rejections. Subtracting benign-run counters (2,443 attempts,
2,432 completed sessions, 11 failures) leaves 3,075 attempts, 15 handshakes and
3,060 rejections. The attempt difference equals three targets times 1,025 ports.
This is a useful aggregate consistency check, not packet-level attribution.
Nmap reports port 53 open in addition to the five configured services, while
the additional captured handshakes total 15. Investigate that discrepancy in
the original PCAP/testbed before treating scanner service reports as packet
ground truth; labels here use the process interval, not reported port states.

## Artifacts

- `data/processed/a-training-002.csv` and `.json`: labeled rows and manifest.
- `data/processed/a-training-002-enhanced.csv` and `.json`: same rows/labels plus
  `markov_abnormality`, with model and source provenance hashes.
- `data/processed/a-training-002-summary.json`: counts, selection and validation.

Markov scores use only `models/artifacts/a-markov-calibration-001.json`.
Its hash was unchanged after scoring; no transitions were learned from the
mixed traffic. First-window score is `log(81)`; subsequent scores are negative
log transition probabilities. All 60 scores are finite, ranging approximately
from 1.5433 to 4.4427. This range is not a classifier threshold.

Verification loaded the augmented data through `models.data.training_data`,
which reconstructed the benign calibration model and recomputed all scores,
verified preserved source rows and labels, and checked disjoint calibration/run
membership. Baseline input equals the enhanced input's first four columns and
both label vectors match. No MLP was trained in this preparation step.

## Provenance limits and next step

The raw PCAP remains on Ubuntu; this Mac has the imported CSV and metadata,
not an independently verified PCAP hash. Therefore the normal PCAP-backed
`features.labels` session workflow was not used. The manifest explicitly records
this reduced provenance rather than fabricating a capture hash or modifying the
labeler's checks. Retain the original PCAP for later verification.

Labels assume complete scan metadata, a controlled capture, and aligned clocks.
First-window coverage relies on starting capture before the generator; no raw
packet start was inspected here. Process timing is approximate packet ground
truth, particularly at scan boundaries. This is a small single-scan dataset for
initial pipeline training; it provides no held-out detection result.

To train both initial MLPs on identical rows, run from `markov-nids`:

```sh
python -m models.train --manifest data/processed/a-training-002-enhanced.json --variant baseline --output models/artifacts/a-training-002-baseline.joblib
python -m models.train --manifest data/processed/a-training-002-enhanced.json --variant enhanced --output models/artifacts/a-training-002-enhanced.joblib
```

Network B still requires separate benign calibration and mixed adaptation/
evaluation captures. Do not reuse this training run for held-out performance.

## Initial MLP training completed

Trained both variants on the same 60 rows (49 benign, 11 scan), using the shared
`classifier` configuration: hidden layers [32, 16], ReLU, 50 epochs, batch size
32, constant-rate SGD at 0.01, alpha 0.0001, seed 631, and threshold 0.5.
Baseline uses four aggregate inputs; enhanced adds the verified Markov score.
Each scaler was fitted only on these A training rows. No calibration, B,
adaptation or evaluation rows were supplied to classifier fitting.

Saved artifacts:

- `models/artifacts/a-training-002-baseline.joblib`
- `models/artifacts/a-training-002-enhanced.joblib`
- Matching `.joblib.json` metadata sidecars with configuration, source hashes,
  versions, class counts, epoch losses and training diagnostics.
- `data/processed/a-training-002-mlp-summary.json`: comparison and artifact hashes.

Both models have training precision, recall and F1 of 1.0. These are in-sample
fit diagnostics from one small single-scan capture, not generalization results
or evidence that Markov improves detection. Hyperparameters were not changed
in response to these scores. No held-out evaluation or fine-tuning was performed.

Reloaded both saved bundles and verified finite predictions, metadata sidecars,
identical settings and source-manifest hashes, scaler means matching A training
rows, and identical scaling for the four shared features. The benign Markov
calibration artifact hash remained unchanged. Retain these fitted scalers for B.
Next collect separate Network B benign calibration and mixed evaluation data;
reserve independent B adaptation data for subsequent few-shot experiments.
