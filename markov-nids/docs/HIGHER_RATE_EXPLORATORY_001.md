# Higher-rate fine-tuning diagnostic

User-requested sensitivity run on 27 October 2026. Fine-tuning rate increased
10x from 0.001 to 0.01 (multiplier 1.0 of original A learning rate). All other
settings, fixed A models/scalers, nested balanced subsets, B calibration and
three evaluation captures match fresh-b-replication-001. Each fraction starts
independently from the original A model. Five epochs remain fixed.

This is exploratory reuse of already inspected evaluation data, outside the
required 0.1-multiplier protocol. It is not a new held-out performance test and
must not replace the original required-protocol results.

| Evaluation | Model | 0% F1 | 1% F1 | 5% F1 | 10% F1 | 25% F1 |
|---|---|---:|---:|---:|---:|---:|
| 001 | Baseline | .522 | .522 | .522 | .522 | .522 |
| 001 | Enhanced | .786 | .786 | .786 | .786 | .786 |
| 002 | Baseline | .800 | .800 | .800 | .800 | .800 |
| 002 | Enhanced | .867 | .867 | .828 | .867 | .828 |
| 003 | Baseline | .690 | .690 | .690 | .690 | .690 |
| 003 | Enhanced | .848 | .848 | .848 | .848 | .848 |

Increasing the rate does not improve F1 in any tested condition. Enhanced F1
falls in evaluation 002 at 5% and 25%. This shows that larger updates alone do
not solve the lack of fine-tuning gains here; it does not identify the cause.

Config: `configs/higher-rate-exploratory/config.yaml`.
Full precision, recall, confusion counts, subset indices, rates, source hashes,
models and predictions: `experiments/results/higher-rate-exploratory-001/`, with
one summary.json per evaluation directory. The runner requires explicit
`finetuning.exploratory: true` for a nonstandard multiplier; default protocol
validation remains enforced. A classifier settings comparison permits only the
fine-tuning multiplier to differ in exploratory runs. Original files/results
are retained.
