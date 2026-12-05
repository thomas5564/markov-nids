# More scan coverage and balanced fine-tuning

This is an explicit new protocol, enabled by
`configs/balanced-finetuning.yaml`. Historical configs, captures, results and
slides remain unchanged. It uses the repaired A models with 2,000 training epochs.

## Changes

| Setting | Earlier protocol | New protocol |
|---|---|---|
| Adaptation generation | 600 seconds | 2,100 seconds (35 minutes) |
| Adaptation scan spacing | 120 seconds | 60 seconds |
| Adaptation scan episodes | 5 | 35 |
| Scan behavior per episode | Low-intensity, 24 probes | Unchanged |
| Fine-tuning subset selection | Label-independent random | Class-balanced, seeded, unique rows |
| Evaluation schedule | 5 scans over 600 seconds | Unchanged |
| Calibration | Benign only | Unchanged |

The collection override applies only to adaptation. It increases scan frequency
without changing benign traffic parameters or making each scan more aggressive.
There is no claim that the resulting window labels are exactly 50/50: actual
window membership depends on packet timing and draining. The **selected learning
subsets** are balanced explicitly.

The longer run is designed to supply at least 200 full windows. Under the existing
floor(fraction*N) rule, 1% needs at least 200 windows to select two rows and include
one example per class. Actual duration/coverage and class counts must be checked
after collection; no counts are fabricated to meet that requirement. Capture can
continue for up to 10 additional minutes while existing sessions drain.

## Selection rules

Fractions remain 0%, 1%, 5%, 10% and 25%. Within each class, rows are permuted using
seed 631, then alternated benign/scan to form nested prefixes without replacement.
An odd-sized subset has one extra benign row. Both models use exactly the same
indices. Empty subsets and balanced subsets smaller than two rows are explicitly
skipped. Insufficient unique examples for the largest balanced subset cause an
error; minority examples are never duplicated.

Five epochs, learning rate 0.001, threshold 0.5, A scaling and benign B Markov
calibration remain fixed. Balanced selection uses known adaptation labels. Its
fraction measures the part of an already-labeled pool used for updates, not the
annotation cost of finding those examples. This is a different sampling protocol
from the earlier random-subset experiment and must be reported separately.

Evaluation windows are never balanced, selected by label, or used for fitting.

## Automatic packet labels

The new config sets `collection.label_policy: scan_syn`. Finalization retains
the original process-overlap dataset for audit, then creates
`finalized/packet-dataset.json` and its CSV with protocol-attributed scan SYN labels.
Successful completion points to that packet manifest. Calibration remains benign
and uses its ordinary finalized dataset. Packet matching retains the anchor,
ordering, timing and ambiguity checks used in the A repair.

## Collect on Ubuntu

First sync the changed collector, finalizer, packet-label module and config from
this Mac. From the Mac's project directory:

```sh
sudo scp traffic/collect_session.py traffic/finalize_session.py \
  thomas@192.168.64.5:~/markov-nids/traffic/
sudo scp features/scan_packets.py \
  thomas@192.168.64.5:~/markov-nids/features/
sudo scp configs/balanced-finetuning.yaml \
  thomas@192.168.64.5:~/markov-nids/balanced-finetuning.yaml
```

Then on Ubuntu:

```sh
cd ~/markov-nids
sudo .venv/bin/python -m traffic.collect_session \
  --network network_b \
  --role adaptation \
  --run-id b-balanced-adaptation-001 \
  --seed 5101 \
  --config balanced-finetuning.yaml \
  --output data/collections/b-balanced-adaptation-001
```

Wait for `Completed`, then copy from the Mac project directory:

```sh
sudo scp -r \
  thomas@192.168.64.5:~/markov-nids/data/collections/b-balanced-adaptation-001 \
  data/
```

This collection has not been executed by the coding agent: the present workspace
is macOS, while namespace collection requires the user's Linux VM. The 35-scan
plan passed dry-run checks. New live packet attribution can reject incomplete or
ambiguous scan matches; the raw capture remains available if finalization fails.

## Diagnostic using existing data

Balanced selection was already tested on the available 90-window adaptation pool,
using its corrected labels and the existing B evaluation capture:

| Fraction | Selected benign | Selected scan | Baseline F1 | Enhanced F1 |
|---|---:|---:|---:|---:|
| 0% | 0 | 0 | 0.800 | 0.929 |
| 1% | 0 | 0 | Skipped | Skipped |
| 5% | 2 | 2 | 0.800 | 0.929 |
| 10% | 5 | 4 | 0.800 | 0.929 |
| 25% | 11 | 11 | 0.800 | 0.929 |

The selected examples are now balanced, but five-epoch updates still do not change
classification metrics on this reused evaluation capture. This shows that scarce
positive coverage alone does not establish why the earlier updates failed to help.
The longer, denser adaptation capture has not yet produced a performance result;
increasing frequency and balancing examples cannot guarantee improvement.

Saved results: `experiments/results/vm-balanced-reanalysis-001/summary.json`,
with config hashes, class counts, indices, model artifacts and predictions.
`context.json` distinguishes this existing-data diagnostic from new collection,
and `preservation.json` verifies the earlier slides/models/results are unchanged.

To repeat into a new output directory:

```sh
python -m experiments.run_fewshot \
  --baseline experiments/results/a-training-repair-001/a-repaired-baseline.joblib \
  --enhanced experiments/results/a-training-repair-001/a-repaired-enhanced.joblib \
  --adaptation data/processed/b-vm-adaptation-001-packet-labels-augmented.json \
  --evaluation data/processed/b-vm-evaluation-001-packet-labels-augmented.json \
  --config configs/balanced-finetuning.yaml \
  --output experiments/results/vm-balanced-reanalysis-reproduced
```

The diagnostic does not simulate extra scans or longer recordings. A larger,
denser pool requires the separate collection above. For an independent future
performance claim, use a fresh evaluation session with the evaluation schedule
fixed in advance; do not choose subsequent settings against its scores.

## Verification

All 103 project tests pass. Coverage includes nested balanced selection without
replacement, insufficient minority-class data, single-row skips, paired sampling
and frozen scalers, adaptation-only scan overrides, unchanged evaluation schedules,
scan-free calibration, and end-to-end finalization returning the packet-labeled
manifest. A dry run produces 35 adaptation scan commands at offsets 30 through 2070
seconds. Collection itself still requires Linux; no new live capture is claimed.
