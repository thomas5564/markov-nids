# Few-shot fine-tuning protocol and implementation

`models/finetune.py` and `experiments/run_fewshot.py` implement the predefined
adaptation study. No real fine-tuning experiment has been run yet: there is no
separate labeled B adaptation dataset in the current collection. Existing B
calibration or evaluation captures must not be repurposed as adaptation data.

## Fixed protocol

Start from an original pair of A-trained baseline/enhanced models. For each
fraction (0%, 1%, 5%, 10%, 25%), clone each original A model independently. Never
continue the next fraction from a previously adapted model. Both variants use
identical selected adaptation rows and all shared hyperparameters.

Use one seeded, label-independent permutation of the full B adaptation pool;
select nested prefixes of `floor(fraction * pool_size)` rows. This policy is
fixed before evaluation and does not rebalance classes. The full adaptation and
evaluation pools must contain both classes, but a small selected subset may
contain one class. Report class counts and exact row indices for every fraction.
A nonzero fraction rounding down to zero is skipped with an explicit reason.
The 0% condition performs no updates and provides the original model predictions.

For each nonzero subset, train for exactly **five epochs** at **0.1 times the
original A learning rate** (currently 0.001). Keep the feature scaler fixed to
A training statistics. Thresholds, hidden layers and regularization are retained.
The implementation supports the project's constant-rate SGD without momentum;
it updates both the estimator's configured rate and its cached SGD optimizer
rate. This sklearn optimizer compatibility point is covered by regression tests.
The fitted source model and saved artifacts are never modified.

Markov scores must be generated before row subsampling from a single fixed,
separate benign-only B calibration model. This preserves previous-window context
rather than treating randomly selected adaptation windows as a new sequence.
Baseline ignores the fifth column. Never update the Markov model from mixed
adaptation or evaluation traffic, and never refit either scaler on B.

Settings and adaptation fractions are read from `classifier` in `config.yaml`.
The runner rejects changes to the required fraction list, epoch count or LR
multiplier. Source model metadata supplies the original architecture and learning
rate; no settings are selected by evaluation performance.

## Inputs and split checks

Provide an augmented B `adaptation` manifest and a separate augmented B
`evaluation` manifest generated with `markov.score`. Both use the existing
manifest contract, including run IDs, source CSV hashes, source rows, model hashes,
labels and augmentation provenance. Score recomputation verifies both manifests.
The same B calibration artifact must supply both sets' scores.

The runner rejects wrong roles/networks, overlapping run IDs, identical CSV
hashes, and matching declared PCAP/source-window hashes between adaptation,
evaluation and B calibration. A source training provenance must also be separate.
Source models must be original A-trained models with the same settings and
training-manifest hash, and matching shared-feature scaling. Previously fine-tuned
models are rejected as starting points.

These checks validate available provenance; they cannot detect deliberately
renamed captures with omitted identity fields. Capture IDs must represent whole
runs consistently. Keep calibration, training, adaptation and evaluation captures
separate from acquisition onward. Exploratory B captures already inspected are
not fresh confirmatory holdouts.

## Run after new B datasets are available

From `markov-nids`, with the project dependencies installed:

```sh
python -m experiments.run_fewshot \
  --baseline models/artifacts/a-lowintensity-training-001-baseline.joblib \
  --enhanced models/artifacts/a-lowintensity-training-001-enhanced.joblib \
  --adaptation data/processed/b-adaptation-001-enhanced.json \
  --evaluation data/processed/b-evaluation-fresh-001-enhanced.json \
  --output experiments/results/fewshot-lowintensity-001
```

The two B manifest paths above are examples for datasets still to be collected,
not existing files. Use matched low-intensity scan behavior and the same scaled
B benign profile in both sets. Collect multiple independent scans, not just three
positive windows. A pool of 1,000 windows yields subset sizes 0, 10, 50, 100 and
250; their positive counts still depend on the collected mix and seeded draw.
No particular pool size guarantees adequate learning or evaluation precision.

The runner reports F1, precision, recall and confusion counts on the unchanged
B holdout for every predefined fraction. Do not choose thresholds, architecture,
fraction-specific settings or a preferred outcome using this holdout. Repeated
seeds/replications should be specified before examining new outcomes.

## Outputs

A fresh output directory contains:

- `summary.json`: configuration, source hashes, dataset/calibration metadata,
  software versions, sampling policy, selected indices, class counts and all
  fraction results, including skipped conditions.
- `<fraction>pct-<variant>.joblib`: independent adapted model with fixed A scaler.
- Matching JSON metadata: original training provenance, effective adaptation
  rate, epoch losses, selected rows, split metadata and evaluation metrics.
- Matching prediction CSV: true label, scan probability and prediction, in
  evaluation manifest row order. Use the source manifest to recover timestamps.

Existing output directories are rejected; artifacts are not overwritten.
Input model/manifest hashes are checked unchanged at completion. Load only
trusted joblib files. Old broad-scan and exploratory models/results are retained.

## Validation and current status

Synthetic tests verify nested deterministic selection, single-class updates,
exact five-epoch sample counts, reduced active optimizer rate, fixed scaler
statistics, unchanged original weights, unchanged 0% predictions, independent
initialization of each fraction, all ten model/fraction outputs, and partition
rejections. No network traffic or real B adaptation was used for these tests.

```sh
python -m pytest tests/test_finetune.py tests/test_mlp.py tests/test_markov_pipeline.py -q
```

Next collect a dedicated B adaptation pool and a fresh evaluation set with
stable capture-side timing. Keep A's saved models and B's benign Markov model
fixed. Fine-tuning results may improve, remain unchanged, or degrade; report all
predefined conditions.

Implementation validation completed with **33 passing tests** across
`test_finetune.py`, `test_mlp.py`, `test_markov_pipeline.py`, and `test_markov.py`.
This includes synthetic full-sized and tiny adaptation pools, ten model/fraction
outputs when applicable, explicit skipped fractions, and exact weight comparisons
to independent fresh-source adaptation for every evaluated fraction. The CLI
help command and `git diff --check` also passed. These checks produce no real
B adaptation or evaluation result.

## First real-data exploratory sweep completed

The available provisional B adaptation pool was subsequently used, with explicit
user authorization, against the separate reused B low-intensity evaluation
capture. All predefined fractions were reported. Baseline F1 remained 0.0 and
enhanced F1 remained 0.5 at every fraction; weights updated but no decisions
changed. See [FEWSHOT_EXPLORATORY_001.md](FEWSHOT_EXPLORATORY_001.md) for full
results, source selection, verification and substantial timing/sample limitations.
Earlier statements that no real fine-tuning had run describe implementation-time
status; this exploratory run does not provide a confirmatory holdout result.
