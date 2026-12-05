# Markov calibration and feature augmentation

The reference PCAPs parameterize traffic generation. The commands below require
separate labeled **lab** window datasets; they do not train on reference profiles.
Run from `markov-nids` using the Python environment with requirements installed.

## Dataset contract

Each JSON manifest uses the existing classifier dataset contract:

```json
{
  "network": "network_a",
  "role": "calibration",
  "csv": "a-calibration.csv",
  "sha256": "REPLACE_WITH_CSV_SHA256",
  "run_ids": ["a-benign-calibration-001"]
}
```

Paths are relative to the manifest. CSV columns must include `window_start`,
`window_end`, the four aggregate counts in AGENTS.md order, `IS_SCAN`, and
`run_id`. Extra columns are preserved. Each capture must have its own stable
run ID, with one contiguous block of epoch-aligned 10-second windows. Missing,
overlapping, or out-of-order intervals are errors; retain genuinely empty
windows rather than dropping them. A separate capture may restart its timeline.
Raw extractor outputs do not yet provide labels/run IDs: add these through the
labeling stage using known capture provenance, not inferred feature thresholds.

Calibration manifests must have role `calibration` and only `IS_SCAN=0` rows.
Do not label an unknown capture benign merely to satisfy the loader. A calibration
requires at least one transition within a capture. `training` is supported for A;
`adaptation` and `evaluation` are supported for B, matching the experiment.
Hashes and run membership are checked. Calibration and target run IDs must be
disjoint, with different source files/hashes. Use consistent IDs across all
partitions: metadata cannot detect a capture copied under an invented identity.
The caller must also keep adaptation/evaluation/training runs mutually separate;
the scorer compares its supplied target to calibration, not to every other run
in the repository.

## Commands

These paths are examples for future lab datasets, not files generated from the
reference captures automatically:

```sh
python -m markov.train --manifest data/processed/a-calibration.json --output models/artifacts/a-markov.json
python -m markov.train --manifest data/processed/b-calibration.json --output models/artifacts/b-markov.json

python -m markov.score --manifest data/processed/a-training.json --model models/artifacts/a-markov.json --output data/processed/a-training-enhanced.json
python -m markov.score --manifest data/processed/b-evaluation.json --model models/artifacts/b-markov.json --output data/processed/b-evaluation-enhanced.json
python -m markov.score --manifest data/processed/b-adaptation.json --model models/artifacts/b-markov.json --output data/processed/b-adaptation-enhanced.json

python -m models.train --manifest data/processed/a-training-enhanced.json --variant baseline --output models/artifacts/baseline.joblib
python -m models.train --manifest data/processed/a-training-enhanced.json --variant enhanced --output models/artifacts/enhanced.joblib
```

Baseline ignores the extra column, so both classifiers receive exactly the same
training rows. Score B with its own benign-calibrated Markov model and retain
the MLP scaler learned from A. Evaluation and fine-tuning orchestration are still
pending; augmentation never fits the scaler or classifier.

## Scoring and provenance

`markov.alpha` and `markov.first_window_policy` are in `config.yaml`. Raw counts
map to digits zero/one/multiple and the deterministic 81-state encoder. Count
transitions separately within each capture, with additive smoothing over all
81 possible next states. Append `-log P(current | previous)` to each subsequent
window. The first window of **each** capture gets `log(81)`, the uniform-prior
score, without creating a fabricated transition. Preserve its label and row.
Do not interpret this initialization value as an observed transition probability.

The model JSON contains counts, smoothing policy, calibration metadata and
source/config hashes. Loading reconstructs the model from the original benign
calibration and checks the recorded counts. Augmentation writes a new CSV and
JSON manifest recording source and model hashes. Existing outputs are rejected.
Keep source manifests, CSVs and calibration artifacts available: verification
uses their recorded paths. Moving the whole dataset tree requires updating
absolute provenance paths and regenerating artifacts, not silently changing
hashed manifests.

Enhanced MLP training requires these augmentation fields and verifies original
rows, labels, calibration identity, and recomputed scores. Older manually supplied
score CSVs with only a calibration declaration are no longer sufficient. These
checks validate declared provenance and computations, not ground-truth labels.

Tests use synthetic runs to verify exact smoothed scores, boundary resets,
network/role isolation, window validation, artifact integrity and classifier
integration. No real calibration or detection-performance result has been
produced by this implementation.

## Implementation record — 2026-10-20

The CSV-to-Markov stage is implemented and connected to enhanced MLP training.

| File | Change |
|---|---|
| `markov/pipeline.py` | Validate window manifests, calibrate per capture, save/load JSON models, augment CSVs, and verify score provenance. |
| `markov/train.py` | Add the manifest-based benign calibration CLI while retaining existing sequence-training helpers. |
| `markov/score.py` | Add the CSV augmentation CLI while retaining existing scoring helpers. |
| `models/data.py` | Require enhanced datasets to preserve source rows and match scores recomputed from the recorded calibration model. |
| `config.yaml` | Add `markov.alpha: 1.0` and `markov.first_window_policy: uniform`. |
| `tests/test_markov_pipeline.py` | Add integration and rejection tests, including augmented-data-to-MLP training. |
| `tests/test_mlp.py` | Update the enhanced-data contract to reject manually declared scores without augmentation provenance. |

Calibration estimates
`P(current | previous) = (transition_count + alpha) / (previous_count + 81 * alpha)`.
Only within-capture pairs contribute counts. Scoring preserves every input row
and label, adds `markov_abnormality`, and resets at each run boundary. Existing
output artifacts are never intentionally overwritten.

### Validation

The following command passed **41 tests** after implementation:

```sh
python -m pytest tests/test_markov_pipeline.py tests/test_markov.py tests/test_mlp.py tests/test_states.py tests/test_features.py -q
```

Coverage includes exact smoothed probabilities, first-window initialization,
absence of cross-capture transitions, benign-only calibration, network/role
mismatches, overlapping calibration/target runs, invalid timestamps and window
sequences, changed model counts, altered augmented labels/scores, and successful
training of an enhanced MLP from a generated augmented manifest. Existing state,
feature extraction and MLP checks also passed. These were synthetic checks, not
real-network performance measurements.

### Remaining work

Collect separate lab calibration, training, adaptation and evaluation captures;
implement scan metadata and window labeling; then run calibration and augmentation
on those datasets. Fine-tuning and held-out evaluation orchestration remain
pending. Cross-partition capture identity is still a declared provenance contract,
not a repository-wide registry of every capture. This implementation did not
produce real calibration models, augmented experimental datasets, or detection
performance results.
