# Higher-rate fine-tuning diagnostic 002

User-requested exploratory run, 27 October 2026. Increased fine-tuning rate
from 0.01 to 0.1: 100x the required-protocol rate of 0.001. Five epochs, nested
balanced adaptation subsets, seeds, original A models/scalers, threshold 0.5
and fixed B calibration remain unchanged. Every condition starts independently
from the original A model. Previously inspected B evaluations are reused; this
is a sensitivity diagnostic, not a fresh held-out claim. Original results remain intact.

| Evaluation | Model | 0% F1 | 1% F1 | 5% F1 | 10% F1 | 25% F1 |
|---|---|---:|---:|---:|---:|---:|
| 1 | baseline | 0.522 | 0.800 | 0.522 | 0.522 | 0.522 |
| 1 | enhanced | 0.786 | 0.741 | 0.786 | 0.786 | 0.640 |
| 2 | baseline | 0.800 | 0.788 | 0.800 | 0.800 | 0.800 |
| 2 | enhanced | 0.867 | 0.828 | 0.828 | 0.867 | 0.828 |
| 3 | baseline | 0.690 | 0.895 | 0.690 | 0.690 | 0.690 |
| 3 | enhanced | 0.848 | 0.848 | 0.848 | 0.848 | 0.774 |

Baseline improves at 1% on captures 001 and 003, but slightly worsens on
002. Baseline results at 5%, 10% and 25% are unchanged from 0%. Enhanced
F1 never improves; it is lower in several conditions. The 1% subset contains
only two labeled windows, so its improvement is sensitive to this particular
subset and seed; it does not establish a reliable adaptation benefit.

All 30 conditions are reported. Precision, recall and confusion counts are in
`experiments/results/higher-rate-exploratory-002/metrics.csv`. Each evaluation
directory contains full provenance, models, probabilities and subset indices.
Recorded rates are verified as 0.1 for all nonzero fractions; original A model
and B calibration hashes still match the frozen plan. The paired runner verifies
fixed scalers and data isolation.

Config: `configs/higher-rate-exploratory-002/config.yaml`. Do not choose a final
learning rate from these reused evaluation scores; use separate validation
and a new holdout for a subsequent performance claim.
