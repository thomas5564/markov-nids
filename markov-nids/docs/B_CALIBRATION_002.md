# Initial scaled Network B calibration: b-calibration-002

Imported `data/b-calibration-002-windows.csv` contains 240 continuous 10-second
windows. Selected the 60 windows in `[1792552710, 1792553310)`, matching the
600-second generation interval in the Mac runner metadata (seed 2102). Excluded
180 trailing drain/idle windows, following the same selection policy as A.
Original input CSV and runner metadata are unchanged.

The selected counts match the runner exactly: 532 attempts, 529 completed
handshakes/successful sessions, and three rejections/failed sessions. The runner
reports zero modeled-outcome mismatches. Its effective profile and config hash
confirm the approved scaled B design: one logical client, mean offered rate
1/second, state probabilities 0.25/0.50/0.25 and multipliers 0.2/1.0/1.8.
Measured CTU port mix, duration mean and rejection probability are retained.
The original sparse B pilot is not included.

## Artifacts and verification

- `data/processed/b-calibration-002.csv`: selected rows, stable run ID, `IS_SCAN=0`.
- `data/processed/b-calibration-002.json`: source hashes, generation interval,
  effective profile, benign-label basis and provenance limitations.
- `data/processed/b-calibration-002-coverage.json`: counters, coverage, artifact hashes.
- `models/artifacts/b-markov-calibration-002.json`: initial benign B Markov model.

Trained 59 within-run transitions with additive smoothing (`alpha=1`), observing
15 distinct transition pairs. Reloading reconstructed counts from benign
calibration and verified the model artifact. Scores on observed pairs are finite.
All saved A model and metadata hashes remained unchanged; A MLP weights and
training scalers were not fitted or updated using B data.

| State digits: attempts, ports, handshakes, rejects | Windows |
|---|---:|
| (0, 0, 0, 0) | 4 |
| (1, 1, 1, 0) | 2 |
| (2, 1, 2, 0) | 12 |
| (2, 2, 2, 0) | 39 |
| (2, 2, 2, 1) | 3 |

This is initial calibration with five of 81 states observed, not proof of
calibration sufficiency or detection performance. Ternary binning collapses
many count variations, and smoothing does not create observations of unseen
transitions. Labels rely on the controlled benign-only workflow and no reported
scans; aggregate agreement alone does not establish ground truth. The raw PCAP
remains in Ubuntu and was not independently inspected/hashed here. First-window
coverage relies on capture starting before the generator.

Reserve the whole run for calibration. Do not use its excluded tail for
adaptation/evaluation. Next collect a new scaled-B mixed benign/scan evaluation
capture with a distinct run ID and seed; record scan intervals, then score it
with this B model and evaluate the fixed A MLPs using their saved A scalers.
Collect independent B adaptation traffic before few-shot fine-tuning.
