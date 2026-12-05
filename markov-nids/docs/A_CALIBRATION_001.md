# Initial Network A calibration: a-calibration-001

The imported `data/a-calibration-001-windows.csv` contains 325 continuous
10-second windows. Selected the 60 windows in `[1792534760, 1792535360)`, the
600-second generation interval recorded in the Mac runner's metadata (seed
1101). Excluded 265 post-generation windows rather than allowing the extended
capture/draining period to overweight idle transitions. The source CSV is intact.

Selected counters match the runner exactly: 2,109 attempts, 2,093 completed
handshakes/successful sessions, and 16 rejections/failed sessions. The runner
reported zero modeled-outcome mismatches. Labels are benign based on the
controlled benign-only run and no reported scans, not inferred from the counters.
The PCAP remains on Ubuntu; its contents and hash were not independently
verified on this Mac. Aggregate agreement is a consistency check, not proof of
packet identity or absence of unrelated traffic.

## Artifacts

- `data/processed/a-calibration-001.csv`: selected rows, `IS_SCAN=0`, stable run ID.
- `data/processed/a-calibration-001.json`: calibration manifest, source and runner
  hashes, selection policy, labeling basis and provenance limitations.
- `data/processed/a-calibration-001-coverage.json`: counts, coverage and hashes.
- `models/artifacts/a-markov-calibration-001.json`: additive-smoothed initial model.

To reproduce the model with a fresh output filename, run from `markov-nids`:

```sh
python -m markov.train --manifest data/processed/a-calibration-001.json --output models/artifacts/a-markov-calibration-001-reproduced.json
```

The model was loaded again through the pipeline, which reconstructed its counts
from the calibration dataset and checked artifact integrity. It contains 59
within-run transitions and 15 distinct transition pairs. Scores for observed
pairs were checked to be finite.

## Coverage and interpretation

| Encoded state digits: attempts, ports, handshakes, rejects | Windows |
|---|---:|
| (2, 1, 2, 0) | 11 |
| (2, 2, 2, 0) | 37 |
| (2, 2, 2, 1) | 8 |
| (2, 2, 2, 2) | 4 |

Only four of 81 possible states appear. Attempts and handshakes are at least two
in every selected window; ternary encoding intentionally collapses their count
variation. Smoothing provides probabilities for unseen transitions but does not
supply evidence about them. This is an initial model, not a calibration-sufficiency
or detection-performance result. Preserve the specified representation and assess
stability with additional independent benign calibration captures before final
experiments. Keep this entire capture reserved for calibration; do not reuse its
excluded tail in training, adaptation or evaluation.

Next acquire a separate Network A mixed benign/scan capture with a new run ID,
record scan intervals, label the windows, and augment using this initial model
for pipeline validation. Network B still needs its own benign lab calibration.
