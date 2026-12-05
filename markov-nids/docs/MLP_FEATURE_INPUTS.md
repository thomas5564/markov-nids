# MLP feature inputs

This document describes the inputs to the two classifiers, how each input is
computed and scaled, and how the inputs differ between Network A and Network B.
The numbers come from the primary models in `experiments/results/a-training-repair-001/`
(`a-repaired-baseline.joblib`, `a-repaired-enhanced.joblib`) and the
`fresh-b-replication-001` captures.

## Inputs per model

Each row is one non-overlapping 10-second window.

| # | Feature (CSV column) | Baseline MLP | Enhanced MLP | Raw value |
|---|---|:-:|:-:|---|
| 1 | `connection_attempt_count` | ✓ | ✓ | Integer count of connection attempts in the window |
| 2 | `distinct_destination_port_count` | ✓ | ✓ | Integer count of distinct destination ports |
| 3 | `completed_handshake_count` | ✓ | ✓ | Integer count of completed TCP handshakes |
| 4 | `rejected_attempt_count` | ✓ | ✓ | Integer count of rejected attempts |
| 5 | `markov_abnormality` | | ✓ | Real number: Markov transition surprisal |

Apart from feature 5, the two models are identical: hidden layers 32/16, ReLU,
learning rate 0.01, batch size 32, L2 0.0001, 2000 epochs, seed 631 and decision
threshold 0.5. Defined in `models/mlp.py` (`FEATURES`, `MARKOV_FEATURE`,
`feature_names`).

## Features 1–4: actual counts

The MLP receives the **actual integer counts**, not the zero/one/multiple
categories. `models/data.py` reads them from the window CSV as numbers and checks
that they are whole numbers. The zero/one/multiple discretization exists only
inside the Markov model, where it is used to build states.

Example: a B scan window with 27 attempts, 6 ports, 18 handshakes and 9 rejects
enters the MLP as 27, 6, 18, 9 before scaling.

## Feature 5: Markov abnormality score (enhanced model only)

1. **Discretize** each of the four counts into 0 (zero), 1 (one) or 2 (multiple).
   This gives the state s_t = (attempts, ports, handshakes, rejects), one of
   3⁴ = 81 states. For example, 27, 6, 18, 9 becomes (2, 2, 2, 2).
2. **Look up the transition probability** in the network's fixed Markov model.
   That model is fit once on benign-only calibration traffic for that network,
   with add-one smoothing:

   P(s_t | s_{t−1}) = (count(s_{t−1} → s_t) + 1) / (count(s_{t−1}) + 81)

3. **Score:** m_t = −ln P(s_t | s_{t−1}). Common benign steps score low, and rare
   or unseen steps score high.
4. **First window of a capture:** there is no previous window, so the score is
   set to ln 81 ≈ 4.39. This is an initialization value, not an observed
   transition. Each capture is scored on its own.

Which Markov model is used depends on the network:
- Network A rows (training) are scored with A's benign model,
  `models/artifacts/a-vm-markov-001.json`.
- Network B rows (adaptation and evaluation) are scored with B's benign model,
  `models/artifacts/b-vm-markov-001.json`.

So the score always means "how unusual is this step for *this* network's normal
traffic".

The primary score uses **only the latest transition**. Sums over longer
histories were tested only as exploratory variants; see
`docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md`. Code: `markov/model.py`
(probability and score) and `markov/pipeline.py` (`scores_for`, `augment_csv`).

Worked example from B evaluation capture 1:

| Step (previous → current) | Seen in B calibration | P | Score |
|---|---|---|---|
| (2,1,2,0) → (2,2,2,2), scan begins | 0 of 11 times | 1/92 = 0.011 | 4.52 |
| (2,2,2,2) → (2,2,2,0), scan | state never seen | 1/81 = 0.012 | 4.39 |
| (2,2,2,0) → (2,2,2,0), benign | 23 of 37 times | 24/118 = 0.203 | 1.59 |

## Scaling

Every input is standardized with a `StandardScaler` fit **only on the 94 Network A
training windows**:

  scaled value = (raw value − mean on A) / standard deviation on A

The scaler is fit once and then frozen. A and B windows are scaled with the same
numbers, and fine-tuning does not change them. This follows the project rule
that feature scaling remains fixed from Network A training. Code:
`models/mlp.py` (`fit`, `predict_proba`).

| Feature | Mean on A | Std on A |
|---|---:|---:|
| Connection attempts | 26.99 | 39.87 |
| Distinct ports | 1.96 | 1.90 |
| Completed handshakes | 26.27 | 39.13 |
| Rejected attempts | 0.72 | 1.60 |
| Markov score (enhanced only) | 2.48 | 1.03 |

The four count rows are identical in both models, and `experiments/run_fewshot.py`
asserts this. The Markov row comes from A training windows scored with A's
Markov model.

Worked example: the B scan window above.

| Feature | Raw | Calculation | Scaled |
|---|---:|---|---:|
| Attempts | 27 | (27 − 26.99) / 39.87 | 0.00 |
| Ports | 6 | (6 − 1.96) / 1.90 | 2.13 |
| Handshakes | 18 | (18 − 26.27) / 39.13 | −0.21 |
| Rejects | 9 | (9 − 0.72) / 1.60 | 5.17 |
| Markov | 4.52 | (4.52 − 2.48) / 1.03 | 1.99 |

### Why scale at all

- **The inputs have very different ranges.** Attempts reach the tens, while
  ports, rejects and the Markov score are single digits. Without scaling, the
  largest-valued inputs would dominate training.
- **The training settings assume comparable scales.** The learning rate and the
  L2 penalty apply equally to every input, so they only behave as intended if
  the inputs share a scale.
- **The comparison stays fair.** Both models use the same procedure, so the only
  difference between them is feature 5.

## How the inputs differ between A and B

Mean raw values per window:

| Data | Attempts | Ports | Handshakes | Rejects |
|---|---:|---:|---:|---:|
| A training, benign | 21.4 | 1.5 | 21.2 | 0.2 |
| A training, scan | 56.2 | 4.4 | 52.7 | 3.5 |
| B evaluation, benign (3 captures) | 5.4–6.6 | 0.9–1.2 | 5.3–6.5 | 0.0–0.1 |
| B evaluation, scan (3 captures) | 16.6–18.3 | 3.4–3.9 | 14.1–15.3 | 2.4–3.1 |

Network B is much quieter than Network A. Because scaling is fixed from A:

- **Attempts and handshakes become misleading on B.** A typical B scan window has
  fewer attempts than an average A benign window, so after A scaling these
  features look normal or quiet during B scans.
- **Ports and rejects still carry signal.** They rise clearly during B scans in
  absolute terms, so they remain informative after A scaling. This fits the
  baseline's high precision but low recall on B: pooled precision 0.929, recall
  0.531.
- **The Markov score is network-relative.** It is computed against B's own benign
  model, so "unusual" means the same thing on both networks. Its scaled value
  stays meaningful after the shift, which is the main reason the enhanced model
  recovers recall: pooled recall 0.776, F1 0.835 against 0.675.

## Possible variants (not used in the primary results)

- **Log-transform the counts before scaling**, as log(1 + count). This reduces
  the skew of busy windows and uses only A data, so it is consistent with the
  project rules.
- **Scale B with statistics from B's benign calibration data.** This would likely
  narrow the baseline's network shift. However, it conflicts with the
  fixed-A-scaling rule and would change what the comparison measures, so it
  should only be run as a clearly labeled exploratory experiment.
