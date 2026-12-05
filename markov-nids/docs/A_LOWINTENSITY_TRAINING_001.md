# Initial matched lower-intensity A training run

Verified the supplied `data/a-lowintensity-training-001.pcap` against its raw
window CSV: replay reproduces all 74 rows exactly. Packet timestamps span
`1792559100.233849–1792559833.850503`. The original PCAP and CSV remain intact.

## Packet-grounded labels

Port 24 is neither an A benign listener choice nor a configured benign closed
port (23/25). Its unique SYN to each server anchors the scan. For each target,
matched unique SYNs to ports 21, 22, 23, 25 and 8080 at offsets -9, -6, -3, +3
and +12 seconds from its port-24 SYN, allowing 0.2-second timing tolerance for
observed scheduling. These 18 matched packet anchors follow the configured
three-second spacing. Concurrent port-80/443 traffic can be ambiguous, so those
connections were not individually claimed as scan probes.

First matched port-21 SYN: `1792559130.976188`; final matched port-8080 SYN:
`1792559152.015056`. Label half-open window overlap with this interval, extending
the endpoint by one microsecond to include the final SYN. This is the same
packet-anchor concept used for the exploratory B scan, not a shift of PCAP times
to match Mac process metadata. No labels were selected from model predictions.

Selected 59 full generation windows `[1792559110, 1792559700)`. Excluded the
packet-partial first window and the post-generation/draining tail (15 windows
excluded in total). Labels are 56 benign and three scan windows. Full capture
counts agree with the benign runner plus 24 scan attempts, 15 handshakes and
nine rejections. Seed 1301, duration 600 seconds, and config hashes were verified.

## Artifacts

- `data/processed/a-lowintensity-training-001-pcap-audit.json`: anchors and hashes.
- `data/processed/a-lowintensity-training-001.csv` and `.json`: labeled dataset.
- `data/processed/a-lowintensity-training-001-enhanced.csv` and `.json`: verified
  scores from the unchanged benign-only A Markov calibration model.
- `models/artifacts/a-lowintensity-training-001-baseline.joblib`
- `models/artifacts/a-lowintensity-training-001-enhanced.joblib`
- Matching model metadata sidecars and
  `data/processed/a-lowintensity-training-001-training-summary.json`.

Trained fresh models using the existing shared classifier settings (seed 631,
50 epochs, hidden layers 32/16, SGD learning rate 0.01, threshold 0.5). Both use
the same rows and labels. Scalers were fitted only on this A training dataset.
The enhanced source rows and scores passed the existing augmentation verifier.
Reloaded models have finite predictions and means matching training features;
shared-feature scaling matches across variants. All prior model and metadata
hashes remained unchanged. No B data was used for fitting or parameter selection.

## Training diagnostics, not detection results

| Model | Training F1 | Precision | Recall |
|---|---:|---:|---:|
| Baseline | 0.000 | 0.000 | 0.000 |
| Enhanced | 0.500 | 1.000 | 0.333 |

The baseline predicted no positives; enhanced detected one of the three training
positive windows. These are in-sample diagnostics from a highly imbalanced,
single-scan dataset, not evidence of improved cross-network detection. Settings
were not adjusted to improve these results. There is insufficient evidence to
claim stable training or broad generalization from this run.

Next assess with separately collected matched B low-intensity traffic under
fixed settings. Any reuse of the already inspected B capture is exploratory;
its outcomes motivated the follow-up and it is not a fresh confirmatory holdout.
Additional independent A training scans and a predeclared validation protocol
are preferable to repeated tuning against B. Keep adaptation data separate.
