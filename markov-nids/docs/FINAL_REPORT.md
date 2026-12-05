# Markov Abnormality Features for Cross-Network Port-Scan Detection

COMP 631 Final Report · 18 November 2026

## Abstract

Adding a network-specific Markov abnormality feature improved cross-network port-scan detection in every test: mean F1 rose from 0.670 to 0.834 across three fresh Network B evaluation captures. Both MLPs were trained only on Network A. The enhanced model received one extra input, the negative log-probability of the current traffic-state transition under a Markov model calibrated on benign-only Network B traffic. Its F1 gain was +0.264, +0.067 and +0.159 on the three captures, driven mainly by recall (pooled 0.776 versus 0.531) at a small precision cost (0.905 versus 0.929).

Fine-tuning on 1–25% of a separate labeled Network B adaptation pool, under the prescribed 5 epochs at 0.1× the original learning rate, changed no predictions for either model. The results come from one controlled laboratory topology, one scan profile and one Network A training run, so they show a consistent effect under this protocol rather than a statistically established or general one.

## 1. Introduction and research question

**Research question:** Does adding a network-specific Markov abnormality feature improve an MLP's cross-network port-scan detection performance?

A classifier trained on one network often degrades on another because normal traffic looks different there. The same scan can look unusual on a quiet network and ordinary on a busy one. The usual fix is to fine-tune on labeled target traffic, but labeled attack data is costly to collect.

This project tests a lighter alternative. A small Markov model learns how benign traffic states change from window to window on the network where the detector is deployed. It needs only benign traffic. Its output, an abnormality score, is given to the classifier as one extra feature. The Markov model never classifies traffic itself.

The secondary question is whether fine-tuning on small fractions of labeled target traffic (1–25%) adds to, or substitutes for, that feature.

## 2. Method

### 2.1 Networks and traffic

Networks A and B share one laboratory topology and one attack, and differ only in benign traffic. Each runs inside Ubuntu VMs: one client (10.63.0.2) reaches three servers (10.64.0.11–13) through a gateway, where traffic is captured. Servers listen on ports 21, 22, 80, 443 and 8080; ports 23 and 25 are closed.

|  | Network A | Network B |
| --- | --- | --- |
| Benign reference | CICIDS2017 Monday | CTU-IDSEVAL-6 benign user traffic |
| Mean connection rate | 4.54 attempts/s | 1.0 attempts/s (scaled up from about 0.009/s) |
| Activity states | quiet / normal / busy, fitted from reference | quiet / normal / busy at 25 / 50 / 25%, rate ×0.2 / ×1.0 / ×1.8 |

Benign traffic is synthetic and parameterized from each reference dataset, not a replay of it. Network B's original rate was so low that most windows would be empty, so its rate was scaled while keeping its port mix, durations and rejection probability.

The attack is a low-intensity Nmap SYN scan of ports 21–25, 80, 443 and 8080 across the three servers, with a 3-second probe delay and no retries. That is 24 scan SYNs per episode. Each 600-second mixed capture contains five episodes, starting at 30, 150, 270, 390 and 510 s.

### 2.2 Window features

Traffic is split into non-overlapping 10-second windows. Each window yields four counts:

1. connection attempts
2. distinct destination ports
3. completed TCP handshakes
4. rejected attempts

A window is labeled scan-positive if it contains at least one packet-attributed scan SYN (section 3).

### 2.3 Markov state and abnormality score

Each count is discretized to 0 (zero), 1 (one) or 2 (multiple). The state is the tuple (attempts, ports, handshakes, rejects), encoded deterministically and reversibly as one of 3⁴ = 81 integers.

For each network, a first-order transition matrix is estimated from benign-only calibration traffic with add-one (Laplace) smoothing:

$$
P(s_t = j \mid s_{t-1} = i) = \frac{N_{ij} + \alpha}{\sum_k N_{ik} + 81\,\alpha}, \qquad \alpha = 1
$$

The abnormality feature for window t is the negative log transition probability:

$$
m_t = -\ln P(s_t \mid s_{t-1}), \qquad m_1 = \ln 81
$$

The first window of each capture has no predecessor and gets the uniform value ln 81. Transitions never cross capture boundaries. A high score means the observed change in traffic state is rare under that network's benign behavior.

### 2.4 Classifiers

Both classifiers are identical MLPs except for input width.

| Setting | Value |
| --- | --- |
| Inputs | Baseline: 4 counts. Enhanced: 4 counts + mₜ |
| Hidden layers | 32, 16 (ReLU) |
| Optimizer settings | learning rate 0.01, batch 32, L2 α = 0.0001 |
| Epochs | 2000 (selected on blocked Network A validation only) |
| Seed / threshold | 631 / 0.5 |
| Scaling | Standard scaling fitted on Network A training rows only |

### 2.5 Cross-network protocol

1. Fit Network A's Markov model on benign-only A calibration traffic.
2. Train both MLPs on Network A mixed traffic. For the enhanced model, mₜ comes from A's Markov model.
3. Fit Network B's Markov model on a separate benign-only B calibration capture.
4. Score each B evaluation capture with B's Markov model, apply the frozen A scaler, and evaluate both MLPs.

The enhanced model therefore sees abnormality relative to whichever network it is deployed on, while its weights stay fixed.

### 2.6 Fine-tuning protocol

Each adaptation condition starts from the original A model. It runs 5 epochs at learning rate 0.001 (0.1× the original) on 0%, 1%, 5%, 10% or 25% of a separate labeled B adaptation pool. The A feature scaler stays fixed. Subsets are seeded, nested and balanced between benign and scan windows, and both models see identical rows.

## 3. Data, labels and validation

Every role uses its own capture, so calibration, training, adaptation and evaluation never share windows.

| Partition | Role | Full windows | Scan-positive | Scan episodes |
| --- | --- | --: | --: | --: |
| A calibration | Fit A Markov model (benign only) | 78 (77 transitions) | 0 | 0 |
| A training | Train both MLPs | 94 | 15 | 5 |
| B calibration | Fit B Markov model (benign only) | 102 (101 transitions) | 0 | 0 |
| B adaptation | Fine-tuning pool | 246 | 105 | 35 |
| B evaluation 001 | Reporting only | 95 | 15 | 5 |
| B evaluation 002 | Reporting only | 86 | 15 | 5 |
| B evaluation 003 | Reporting only | 94 | 19 | 5 |

**Labels.** A window is positive if it contains at least one scan SYN attributed at packet level. Attribution uses an exclusive port-24 anchor, the recorded ordered target/port sequence, the 3-second cadence and the absence of application payload. Matching must be unique; a missing or ambiguous match fails the run rather than guessing. Every evaluation and adaptation capture had all 24 SYNs per episode attributed.

**Acquisition checks.** Partial windows at capture edges are excluded; complete windows while traffic drains are kept. All captures passed config, seed, schedule and source-hash checks. Maximum clock drift was under 2.5 ms in every included capture, well inside the 100 ms limit. Failed acquisition attempts were discarded.

**Freezing.** The two Network A models, the B Markov model, the A scaler, the 0.5 threshold and all fine-tuning settings were recorded with hashes before the three B evaluation captures were analyzed. No evaluation result was used to change any setting in the primary results.

## 4. Results: cross-network detection

The enhanced MLP beat the baseline on every fresh Network B capture, by +0.067 to +0.264 F1.

![F1 by capture](../evaluation/figures/final-report/f1-by-capture.svg)

*Source: `experiments/results/fresh-b-replication-001/metrics.csv`, 3 B evaluation captures, 0% adaptation.*

The gain comes from recall. Precision is similar, and drops in capture 002 because the enhanced model raises two false alarms there.

| Capture | Baseline precision | Baseline recall | Enhanced precision | Enhanced recall |
| --- | --: | --: | --: | --: |
| 001 | 0.750 | 0.400 | 0.846 | 0.733 |
| 002 | 1.000 | 0.667 | 0.867 | 0.867 |
| 003 | 1.000 | 0.526 | 1.000 | 0.737 |

Pooled over all 275 evaluation windows (49 positive, 15 scan episodes):

| Model | TP | FP | TN | FN | Precision | Recall | F1 |
| --- | --: | --: | --: | --: | --: | --: | --: |
| Baseline | 26 | 2 | 224 | 23 | 0.929 | 0.531 | 0.675 |
| Enhanced | 38 | 4 | 222 | 11 | 0.905 | 0.776 | 0.835 |

The enhanced model finds 12 more scan windows at the cost of 2 more false alarms. Windows within a scan episode are correlated, so the pooled table is descriptive. The per-capture results are the primary evidence.

## 5. Results: fine-tuning

Under the prescribed protocol, fine-tuning changed no predictions for either model, at any fraction, on any capture. Every F1, precision and recall in section 4 therefore holds at 0%, 1%, 5%, 10% and 25%.

| Fraction | Adaptation rows | Benign | Scan-positive | Change in predicted labels |
| --- | --: | --: | --: | --- |
| 0% | 0 | 0 | 0 | (original A models) |
| 1% | 2 | 1 | 1 | none |
| 5% | 12 | 6 | 6 | none |
| 10% | 24 | 12 | 12 | none |
| 25% | 61 | 31 | 30 | none |

The weights did move: output probabilities shifted by up to about 0.0145. No window crossed the 0.5 threshold. Five epochs at learning rate 0.001 on at most 61 rows is a very small update for a network trained 2000 epochs at 0.01.

One consequence matters for the research question. Under this protocol, the enhanced model without any labeled B data beats the baseline fine-tuned on up to 61 labeled B windows on all three captures.

## 6. Exploratory: higher fine-tuning learning rates

*These runs fall outside the prescribed protocol and were run after the evaluation results had been seen. They reuse the same evaluation captures, so they are a sensitivity check, not a held-out result, and must not be used to choose a learning rate.*

Raising the fine-tuning rate did not reliably help, and it never improved the enhanced model. Everything else (5 epochs, the same nested subsets, frozen scaler and B Markov model) stayed fixed.

- **Rate 0.01 (10× prescribed):** baseline F1 unchanged everywhere. Enhanced F1 fell from 0.867 to 0.828 on capture 002 at 5% and 25%; all else unchanged.
- **Rate 0.1 (100× prescribed):** results below.

| Capture | Model | 0% | 1% | 5% | 10% | 25% |
| --- | --- | --: | --: | --: | --: | --: |
| 001 | Baseline | 0.522 | **0.800** | 0.522 | 0.522 | 0.522 |
| 001 | Enhanced | 0.786 | 0.741 | 0.786 | 0.786 | 0.640 |
| 002 | Baseline | 0.800 | 0.788 | 0.800 | 0.800 | 0.800 |
| 002 | Enhanced | 0.867 | 0.828 | 0.828 | 0.867 | 0.828 |
| 003 | Baseline | 0.690 | **0.895** | 0.690 | 0.690 | 0.690 |
| 003 | Enhanced | 0.848 | 0.848 | 0.848 | 0.848 | 0.774 |

At rate 0.1 with the 1% subset, the fine-tuned baseline beat the unadapted enhanced model on captures 001 and 003, but not on 002. That 1% subset holds just two windows (one benign, one scan). Larger subsets did not reproduce the gain, so it most likely reflects those two specific examples, not a dependable adaptation effect. On capture 002 the same update raised recall to 0.867 but added five false positives.

The takeaway is narrow: a much more aggressive update can sometimes close the gap, but unpredictably. It does not show that the Markov feature is better than well-tuned fine-tuning in general, nor the reverse.

## 7. How the results evolved

The numbers in sections 4–6 replace an earlier single-capture pilot. Two problems found in that pilot were fixed using Network A data only, before the fresh B captures were analyzed.

| Date (2026) | Stage | Baseline F1 | Enhanced F1 | What changed |
| --- | --- | --: | --: | --- |
| 27 Oct | Fresh B replication (3 captures, mean) | 0.670 | 0.834 | New held-out captures; frozen repaired models |
| 21 Oct | Pilot B capture, repaired models | 0.800 | 0.929 | Reanalysis of an already-inspected capture |
| 21 Oct | Pilot B capture, original models, corrected labels | 0.500 | 0.800 | Label fix only |
| 21 Oct | Original pilot | 0.400 | 0.667 | 50 epochs, process-overlap labels |

**Label fix.** The original labeler marked every window that overlapped the Nmap process as positive. Nmap waits about 3 s before its first probe, so five windows per capture held no scan traffic at all. Labels were changed to require at least one packet-attributed scan SYN.

**Training fix.** Training loss was still falling at 50 epochs. Epoch budgets of 50 to 2000 were compared on five blocked Network A validation folds (one scan episode per fold), and 2000 was selected. No B data was used.

The Markov advantage persisted through every stage, though its size varied. The pilot reanalysis reused a capture that had already been inspected, so only the fresh replication counts as held-out evidence.

## 8. Discussion and limitations

### Why the feature helps

Raw counts carry no notion of what is normal on a given network. On Network A, a window with several attempts and a rejection is ordinary; on the quieter Network B it may be rare. The Markov score expresses each window relative to the deployed network's own benign behavior, so the classifier can apply what it learned on A to B without changing weights. The gain shows up mainly as recall: scan windows whose raw counts look benign become separable once their transition is scored as unusual.

The aggregate counts have a hard limit. On Network A training data, some scan windows (the tail of a scan with three successful probes to port 8080) have exactly the same four counts as benign windows. No classifier using only those counts can separate them. The Markov score breaks some of these ties, which is consistent with where the recall gain comes from.

### Costs of the approach

The enhanced model is not adaptation-free. Each new network needs a benign-only calibration capture, and the classifier must be trained with the extra input from the start. Labeled B scan data is not needed. Calibration cost, labeling cost and runtime were not measured, so the report makes no claim that the approach is cheaper overall.

### Limitations

- **Small sample.** Three evaluation captures with 5 scan episodes each, and 49 positive windows in total. No significance test was run, and windows within an episode are correlated.
- **One training run.** One Network A training capture and one seed (631). Variance across seeds and A captures is unknown.
- **One setting.** One topology, one scan profile (slow SYN scan of 8 ports), synthetic benign traffic. Network B's rate was scaled up from its reference.
- **Shared inputs.** All three evaluations share one B calibration capture and one adaptation pool.
- **Clean calibration assumed.** The B Markov model assumes its calibration traffic is truly benign. Contaminated calibration was not tested.
- **Fine-tuning tested narrowly.** Only 5 epochs at fixed rates. Higher rates were explored only after evaluation, on reused data.

## 9. Conclusion

**Yes, under this protocol.** Adding a Markov abnormality feature, calibrated on benign-only target traffic, improved cross-network port-scan detection on all three held-out Network B captures. Mean F1 rose from 0.670 to 0.834, mainly through higher recall, with a small precision cost. Prescribed fine-tuning gave no measurable gain to either model, so the unadapted enhanced model also beat the fine-tuned baseline at every adaptation fraction.

The effect is consistent but not yet general. It comes from one lab topology, one scan profile and one training run, and has not been tested for statistical significance.

### Future work

1. Retrain both models with several seeds and report the spread of the F1 gain on the existing captures.
2. Collect more held-out B captures, and add other scan profiles (faster scans, different port sets).
3. Choose fine-tuning settings on separate B validation data, then retest on a new holdout.
4. Test robustness when the B calibration traffic contains some attack traffic.
5. Try higher-order or longer-window Markov scores.
6. Adapt the Markov model online, re-estimating transitions from a sliding window of recent benign traffic, and test it on traffic whose benign profile drifts over time. Updates would need gating so scan windows are not learned as normal.

## 10. Reproducibility

All paths are relative to the `markov-nids/` repository directory. Each result directory stores full settings, source hashes, subset indices, model files and per-window predictions.

| Artifact | Location |
| --- | --- |
| Frozen evaluation plan | `experiments/plans/fresh-b-replication-001/plan.json` |
| Main results (sections 4–5) | `experiments/results/fresh-b-replication-001/` (`metrics.csv`, `aggregate.json`, `verification.json`) |
| Repaired A models and selected config | `experiments/results/a-training-repair-001/` |
| B Markov model | `models/artifacts/b-vm-markov-001.json` |
| Exploratory rates (section 6) | `experiments/results/higher-rate-exploratory-001/`, `-002/` |
| Pilot reanalysis (section 7) | `experiments/results/vm-reanalysis-001/` |
| Figure (section 4) | `evaluation/figures/final-report/f1-by-capture.svg` |
| Detailed reports | `docs/FRESH_B_REPLICATION_001.md`, `docs/A_TRAINING_REPAIR_001.md`, `docs/HIGHER_RATE_EXPLORATORY_00{1,2}.md` |

To rerun the main analysis (the script refuses to overwrite an existing output directory):

```bash
cd markov-nids
PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m experiments.analyze_fresh_b
```

The test suite covers feature extraction, state encoding, Markov scoring and partition isolation: `pytest` from `markov-nids/`.
