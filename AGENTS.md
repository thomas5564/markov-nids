# COMP 631 Markov NIDS Project

Read this file before modifying the repository.

## Research question

Does adding a network-specific Markov abnormality feature improve
an MLP's cross-network port-scan detection performance?

## Experiment

Two networks exist: Network A and Network B.

They have the same topology and attack behavior but different benign
traffic distributions.

Network A benign traffic is parameterized using CICIDS2017 Monday.
Network B benign traffic is parameterized using CTU-IDSEVAL-6.

Models are trained on Network A and evaluated on Network B.

## Window representation

Traffic is divided into non-overlapping 10-second windows.

Each window contains:

1. connection_attempt_count
2. distinct_destination_port_count
3. completed_handshake_count
4. rejected_attempt_count

## Markov state

Each feature is discretized into:

0 = zero
1 = one
2 = multiple

Therefore:

state = (attempts, ports, handshakes, rejects)

There are at most 3^4 = 81 states.

State encoding must be deterministic and reversible.

## Markov model

Train ONLY on benign traffic belonging to the network being modeled.

Estimate:

P(S_t | S_{t-1})

Use additive smoothing.

The Markov model is NOT the classifier.

It produces an abnormality feature describing how unusual recent
traffic is relative to benign behavior in the current network.

## Classifiers

Baseline MLP:
    4 aggregate features

Enhanced MLP:
    same 4 features
    + Markov abnormality feature

Both classifiers must otherwise use identical architecture and
training settings.

## Cross-network evaluation

Train classifiers using Network A mixed traffic.

Evaluate using held-out Network B mixed traffic.

For Network B, compute Markov scores using a Markov model calibrated
only using separate assumed-benign Network B calibration traffic.

## Fine tuning

Adaptation fractions:

0%
1%
5%
10%
25%

Fine-tuning:
    5 epochs
    learning rate = 0.1 * original learning rate

Feature scaling remains fixed from Network A training.

Evaluation data must never be used for:
- training
- calibration
- parameter selection

## Metrics

Report:
- F1
- precision
- recall

F1 is the primary metric.

## Engineering requirements

- Use deterministic random seeds.
- Configuration values belong in config.yaml.
- Never silently mix calibration, adaptation and evaluation data.
- Save experiment metadata with every result.
- Add tests for feature extraction, state encoding and Markov scoring.
- Prefer small modular components over large scripts.