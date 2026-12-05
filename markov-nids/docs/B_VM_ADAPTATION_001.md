# VM-only B adaptation verification and fine-tuning

Imported `data/b-vm-adaptation-001` passes source hash, clock, scan metadata and
independent offline replay checks. Sorting, extracted windows and labeled CSV
reproduce byte-for-byte. Original Ubuntu paths were preserved and mapped explicitly
to local files. Five successful scan metadata records agree with port-24 SYN packet
anchors from client10.63.0.2. Maximum clock error is 0.000877 seconds over1,832 samples.
The frozen config matches B calibration. There are90 full windows:70 benign and20
positive across five scan episodes. Evidence:
`data/processed/b-vm-adaptation-001-verification.json`.

Augmentation uses only the fixed benign B model `models/artifacts/b-vm-markov-001.json`.
Output: `data/processed/b-vm-adaptation-001-augmented.json`.
No calibration or A training run overlaps this adaptation partition.

Prepared paired adaptation artifacts in `experiments/results/vm-finetune-001/`.
Each condition starts from its original A model, with the same label-independent
nested permutation (seed631) for both variants, floor(fraction*N) sampling,
five epochs and learning rate0.001. A scalers remain unchanged. 0% is an unchanged
copy. Full source/config hashes, indices, losses and versions are in the sidecars
and summary. Saved models reload with identical predictions.

| Fraction | Rows | Benign | Scan | Status |
|---|---:|---:|---:|---|
| 0% | 0 | 0 | 0 | Original-model copies |
| 1% | 0 | 0 | 0 | Skipped: rounds to zero |
| 5% | 4 | 4 | 0 | Fine-tuned |
| 10% | 9 | 8 | 1 | Fine-tuned |
| 25% | 22 | 19 | 3 | Fine-tuned |

The pool is too small for a nonempty1% subset under the current floor policy.
No rounding or label balancing was changed after inspecting the subset.
The5% subset has no scan positives. More independent adaptation data would be
needed to address coverage; do not change the seed to obtain favorable labels.

No evaluation data or performance metrics were used in this step. Next collect
fresh, separate VM-only B evaluation under the same frozen config, capture path
and full-window policy. Report all predefined conditions without selecting models
against evaluation. Keep old Mac/uplink0 pilots separate. A-only validation remains
necessary before any future hyperparameter selection.
