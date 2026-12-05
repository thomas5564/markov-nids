# Network-Specific Markov Augmentation for Cross-Network Port-Scan Detection

**COMP 631 — Revised Pilot Report**  
**Date:** 21 October 2026  
**Scope:** Repaired training pipeline and reanalysis of existing Network B data

## Abstract

This study examines whether a network-specific Markov abnormality feature
improves the cross-network port-scan detection performance of a multilayer
perceptron (MLP). Two laboratory traffic profiles use the same topology and scan
configuration but different benign distributions. A baseline MLP receives four
traffic counts per 10-second window. An enhanced MLP receives the same counts
plus an abnormality score from a benign state-transition model. Both classifiers
train on Network A, while the enhanced classifier uses a separately calibrated
Network B Markov model for B traffic.

An audit identified scan-process startup windows with positive labels despite
containing no scan probes, as well as inadequate optimization under the original
50-epoch budget. The revised pipeline uses protocol-attributed scan packets for
window labels and selects a shared 2,000-epoch budget through blocked A-only
validation. On the existing B evaluation capture, containing 92 windows and
15 probe-containing positive windows, the repaired baseline achieves F1 of
0.800 and the enhanced model achieves 0.929. Recall is 0.667 and 0.867,
respectively, with zero observed false positives. Fine-tuning produces no further
classification improvement. These results show an observed Markov augmentation
advantage in this controlled reanalysis. They remain exploratory because the
B capture had already been inspected and contains only five scan episodes.

## 1. Introduction and research question

The project investigates the following question:

> Does adding a network-specific Markov abnormality feature improve an MLP's
> cross-network port-scan detection performance?

A classifier trained on one benign traffic distribution may encounter different
patterns when deployed in another network. This project tests whether a contextual
feature describing transitions relative to the current network's benign behavior
can assist detection across that change. The Markov model supplies that feature;
the MLP remains the classifier.

The primary comparison is between an MLP with four aggregate features and an
otherwise equivalent MLP with one additional Markov feature. A secondary experiment
examines whether small labeled subsets from B improve either model through
fine-tuning. F1 is the primary metric, with precision and recall reported alongside
it. The protocol follows the project specification in [AGENTS.md](../../AGENTS.md).

## 2. Experimental environment

### 2.1 Testbed and traffic profiles

Linux network namespaces and veth pairs connect a client, forwarding gateway
and three protected servers. Both traffic profiles run inside the Ubuntu VM,
and capture occurs at gateway interface `client0`. The servers expose simple
TCP echo listeners on ports 21, 22, 80, 443 and 8080. The listeners do not implement
the complete application protocols conventionally associated with those ports.

Network A's benign distribution is parameterized using CICIDS2017 Monday.
Network B's distribution is parameterized using CTU-IDSEVAL-6. The generated
traffic is synthetic and reference-informed, rather than a replay of the original
datasets. Earlier experiments using a Mac client and gateway `uplink0` are excluded
from the results reported here.

The original B profile was very sparse. For the laboratory experiment, its
configured mean connection rate was increased to approximately one attempt per
second, while retaining the reference port distribution, connection-duration
parameter and rejection probability. A's reference-derived mean rate is about
4.54 attempts per second. B's scaling preceded the VM evaluation, but limits how
closely the laboratory distribution represents the original reference dataset.

### 2.2 Scan scenario

The same low-intensity TCP-connect scan configuration applies to A and B. Each
scan addresses three protected servers and eight ports per server: 21–25, 80,
443 and 8080. Nmap uses ordered ports, a three-second scan-delay setting and
zero retries. Each mixed capture schedules five scan episodes at offsets of
30, 150, 270, 390 and 510 seconds during 600 seconds of traffic generation.
Capture continues while existing benign sessions finish.

Each mixed capture contains 120 attributed scan SYNs: 24 probes per episode.
Only one configured scan profile is examined in this revised experiment.

### 2.3 Separate data partitions

Calibration, classifier training, adaptation and evaluation use separate capture
runs. Windows are non-overlapping and last 10 seconds. Complete windows during
session draining are retained; partial capture-edge windows are excluded.

| Partition | Run ID | Windows | Benign | Scan-positive |
|---|---|---:|---:|---:|
| A benign calibration | `a-vm-calibration-001` | 78 | 78 | 0 |
| A mixed training | `a-vm-training-001` | 94 | 79 | 15 |
| B benign calibration | `b-vm-calibration-001` | 102 | 102 | 0 |
| B labeled adaptation | `b-vm-adaptation-001` | 90 | 75 | 15 |
| B evaluation | `b-vm-evaluation-001` | 92 | 77 | 15 |

The positive counts above use the revised packet-based target. There is no random
window split combining A and B. Internal A validation supports epoch selection;
B evaluation remains excluded from fitting, calibration and parameter selection.
However, the B capture was examined in the earlier pilot, so this reporting pass
is a reanalysis rather than an untouched confirmatory test.

## 3. Methodology

### 3.1 Features and Markov states

Each window contains four aggregate counts:

1. Connection attempts.
2. Distinct destination ports.
3. Completed TCP handshakes.
4. Rejected connection attempts.

For the Markov model, each count is discretized as zero, one or multiple, encoded
as 0, 1 or 2. Four such components yield at most 3⁴ = 81 states. State encoding is
deterministic and reversible. The MLP receives the original counts, rather than
only their discretized versions.

### 3.2 Network-specific abnormality

A benign-only Markov model estimates the probability of the current state given
the previous state. Additive smoothing keeps probabilities defined for unobserved
transitions:

```text
P(j | i) = (C(i,j) + α) / (sum_k C(i,k) + 81α)
α = 1
abnormality_t = −ln P(S_t | S_(t−1))
```

The first window of each run receives the uniform score ln(81), and transitions
never cross capture boundaries. A calibration supplies 77 within-run transitions;
B calibration supplies 101. The A model scores A training inputs, while the
separate B model scores B adaptation and evaluation inputs. Neither calibration
model learns from mixed or evaluation traffic.

### 3.3 Ground-truth repair

The original target marked a window positive whenever it overlapped the Nmap
process interval. An A-only packet audit showed that the process could start
before its first probe. In each A scan, the startup-only window contained no
scan SYNs but received a positive process-overlap label.

The revised target marks a window positive when it contains at least one
protocol-attributed scan SYN. Attribution requires an exclusive port-24 anchor,
the recorded target and ordered-port sequence, the configured three-second
cadence, and absence of client application payload on the candidate flow.
The matcher uses a 0.1-second tolerance and requires a unique match for every
expected probe. It rejects incomplete or ambiguous matches. Labels do not depend
on classifier predictions or aggregate-feature thresholds.

The same reconstruction rule, fixed during the A repair, was subsequently applied
to the separate B adaptation and evaluation captures. Five startup-only windows
changed from positive to benign in each mixed partition. Aggregate features,
window membership and ordering stayed unchanged. All original captures, labels
and results remain available as historical artifacts. Weak scan windows containing
only successful probes were retained.

This reconstruction is specific to the recorded controlled scan protocol. It is
not a general-purpose ground-truth method for arbitrary network attacks.

### 3.4 Classifier training and A-only validation

The baseline MLP uses four inputs; the enhanced model uses five. Both have hidden
layers of 32 and 16 units, ReLU activation, constant-rate SGD without momentum,
batch size 32, learning rate 0.01, regularization parameter 0.0001, random seed 631
and decision threshold 0.5. Each variant fits scaling on its A training inputs
only. A-derived scaling remains fixed during adaptation and evaluation.

The original training loss was still falling at epoch 50. The repair compared
shared epoch budgets of 50, 200, 500, 1,000 and 2,000 using five blocked A folds.
Each validation block contains 12 consecutive windows and one scan episode.
Training excludes the validation block and its adjacent one-window margins,
and each fold fits its own training-only scaler. The selection criterion is
mean validation F1 averaged across folds and both variants, with fewer epochs
breaking ties.

| Epochs | Baseline mean validation F1 | Enhanced mean validation F1 | Paired mean |
|---|---:|---:|---:|
| 50 | 0.420 | 0.740 | 0.580 |
| 200 | 0.653 | 0.747 | 0.700 |
| 500 | 0.773 | 0.747 | 0.760 |
| 1,000 | 0.773 | 0.720 | 0.747 |
| 2,000 | 0.773 | 0.760 | 0.767 |

The procedure selects 2,000 epochs for both final models. Final fitting uses all
94 revised A training windows. These validation blocks come from one previously
used capture and do not constitute independent A test runs. The small advantage
over 500 epochs should not be interpreted as a stable optimum. No B scores enter
this selection.

### 3.5 Fine-tuning protocol

Adaptation fractions are 0%, 1%, 5%, 10% and 25% of the separate 90-window B pool.
A seeded, label-independent permutation supplies nested subsets with size
floor(fraction × 90). Both variants receive the same rows. Each nonempty condition
starts independently from its repaired A model and receives five epochs at
learning rate 0.001. A scaling, B Markov calibration and the threshold stay fixed.

| Fraction | Selected windows | Benign | Scan-positive |
|---|---:|---:|---:|
| 0% | 0 | 0 | 0 |
| 1% | 0 | 0 | 0 |
| 5% | 4 | 4 | 0 |
| 10% | 9 | 8 | 1 |
| 25% | 22 | 21 | 1 |

The 1% condition is skipped because it selects zero windows. Sampling was not
changed to obtain more positive examples.

## 4. Results

### 4.1 Fit on A training data

The following comparison evaluates old and repaired models on the same revised
A labels, isolating improvement from the effect of changing the scoring target.

| Model | Version | Precision | Recall | Training F1 |
|---|---|---:|---:|---:|
| Baseline | Original | 0.833 | 0.333 | 0.476 |
| Baseline | Repaired | 1.000 | 0.667 | 0.800 |
| Enhanced | Original | 1.000 | 0.667 | 0.800 |
| Enhanced | Repaired | 0.917 | 0.733 | 0.815 |

Training fit improves, especially for the baseline. Remaining A false negatives
occur in final scan windows containing only three successful connections to open
port 8080. One baseline feature vector, `(25, 3, 25, 0)`, occurs in both benign
and genuinely scan-positive rows. A deterministic classifier using those four
features cannot classify all such rows correctly. This establishes one exact
ambiguity, rather than proving that every remaining miss is unavoidable.

### 4.2 B detection before fine-tuning

| Repaired model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 1.000 | 0.667 | 0.800 | 10 | 0 | 77 | 5 |
| Enhanced | 1.000 | 0.867 | 0.929 | 13 | 0 | 77 | 2 |

The enhanced model detects three more positive windows, increasing recall by
20 percentage points and F1 by approximately 0.129. Both classify all 77 benign
windows correctly. The enhanced model still misses two positive windows.

These are window-level counts. Thirteen correctly classified positive windows
do not represent thirteen independent attacks: only five scan episodes occur
in this capture.

### 4.3 Comparison with the original models

| Model version, scored on corrected B labels | Baseline F1 | Enhanced F1 |
|---|---:|---:|
| Original models | 0.500 | 0.800 |
| Repaired models | 0.800 | 0.929 |

Both versions use the same revised B target in this comparison. Therefore, the
improvement is not solely an artifact of removing startup-only positives from
the evaluation labels. However, the comparison measures the combined A label
and training-budget repair; it does not isolate the contribution of each change.

The older report's B scores of 0.400 and 0.667 used 20 process-overlap positives.
They should not be directly compared with the revised scores as though the
evaluation target were unchanged.

### 4.4 Fine-tuning results

| Adaptation | Baseline precision | Baseline recall | Baseline F1 | Enhanced precision | Enhanced recall | Enhanced F1 |
|---|---:|---:|---:|---:|---:|---:|
| 0% | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |
| 1% | — | — | Skipped | — | — | Skipped |
| 5% | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |
| 10% | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |
| 25% | 1.000 | 0.667 | 0.800 | 1.000 | 0.867 | 0.929 |

Fine-tuning changes probability values but does not change any classification
relative to the corresponding 0% model. The observed Markov advantage exists
before adaptation and cannot be attributed to fine-tuning.

![F1 by adaptation fraction after repair](../evaluation/figures/vm-reanalysis-001/f1-by-adaptation.png)

*Figure 1. Repaired-model F1 on the existing B evaluation capture. Lines connect
tested conditions only. The 1% condition has no measurement.*

## 5. Discussion

The revised results show an observed benefit from Markov augmentation on this
B capture: the enhanced model detects 13 of 15 positive windows versus 10 for the
baseline, without increasing observed false positives. This supports the research
hypothesis within the controlled reanalysis, but does not establish a general or
statistically reliable cross-network advantage.

The repair also changes the interpretation of the original experiment. Poor
baseline training fit was partly an optimization problem, and process-overlap
labels counted windows without probes as positives. Addressing those issues
improves both classifiers and reduces the apparent difference between them.
Reporting the repair and using the same revised labels for before/after comparisons
is therefore essential.

The results do not demonstrate that fine-tuning is generally ineffective. The
largest selected adaptation subset contains only one probe-containing positive
window, and the 5% subset contains none. Limited positive coverage and conservative
updates are plausible explanations for the unchanged decisions, but this experiment
does not isolate their causal effects.

Internal A validation does not favor the enhanced model at the selected budget:
its mean F1 is 0.760 versus 0.773 for baseline. Its higher score on B may reflect
differences in how the two models respond to B traffic, but a single reanalysis
cannot establish that mechanism. Neither training fit nor internal A validation
provides an independent within-network A test score.

## 6. Limitations

The B capture had already been inspected before the repair. Although revised
parameter selection used only A data, the full development sequence includes
feedback from the earlier pilot. This reanalysis must not be presented as an
independent confirmation. The evaluation contains one capture with five related
scan episodes, so correlated windows do not support independent-sample confidence
or significance claims.

Traffic, services and scan behavior are synthetic and restricted to one configured
scan profile. B's rate scaling further limits representativeness. Packet attribution
relies on the controlled scan protocol and exclusive anchor; it may not transfer
to arbitrary attacks. The small calibration sequences also provide limited
transition coverage across 81 possible states.

The 90-window adaptation pool cannot support a nonempty 1% subset under the fixed
floor rule. Positive coverage at larger fractions remains weak. Zero observed
false positives concern only 77 benign evaluation windows and do not establish
a zero false-positive rate in deployment.

Finally, some aggregate feature patterns are ambiguous, and both repaired models
still miss A training positives. Additional optimization or memorization alone
would not establish reliable detection on unseen traffic. Independent capture-level
validation is needed before broader performance claims.

## 7. Conclusion

After repairing startup-only window labels and improving A-only training, the
baseline achieves F1 of 0.800 and the Markov-enhanced MLP achieves 0.929 on the
existing B capture. The enhanced model raises recall from 0.667 to 0.867 without
additional observed false positives. Fine-tuning yields no additional measured
classification benefit under the tested protocol.

The appropriate conclusion is that network-specific Markov augmentation provides
a promising observed advantage in this controlled reanalysis. The results do not
yet establish a general cross-network benefit or the ineffectiveness of fine-tuning.
Future confirmation should use independent captures, a larger adaptation pool and
a protocol fixed before inspecting new evaluation results.

## 8. Evidence and reproducibility

The report is based on local experiment artifacts and does not claim a separate
literature review. Primary evidence includes:

- [Repaired B metrics](../experiments/results/vm-reanalysis-001/metrics.csv) and
  [full result metadata](../experiments/results/vm-reanalysis-001/summary.json).
- [Original models on the same corrected B target](../experiments/results/vm-reanalysis-001-original-models/summary.json).
- [A repair metadata and validation folds](../experiments/results/a-training-repair-001/summary.json).
- [A training diagnosis](A_TRAINING_REPAIR_001.md) and
  [B reanalysis record and reproduction commands](VM_REANALYSIS_001.md).
- [B adaptation packet audit](../data/processed/b-vm-adaptation-001-packet-labels-packet-audit.json)
  and [B evaluation packet audit](../data/processed/b-vm-evaluation-001-packet-labels-packet-audit.json).
- [Preservation checks](../experiments/results/vm-reanalysis-001/preservation-check.json)
  and [F1 figure as PDF](../evaluation/figures/vm-reanalysis-001/f1-by-adaptation.pdf).

Each evaluated condition has saved model artifacts, metadata and timestamped
predictions. All 95 project tests pass, including tests for partition provenance,
packet-match ambiguity, role restrictions and scaler preservation. Raw captures,
original models and historical results are preserved. Presentation files were
not modified as part of the repair, reanalysis or this report.
