# Network-Specific Markov Augmentation for Cross-Network Port-Scan Detection

**COMP 631 — Pilot Experiment Report**  
**Date:** 21 October 2026  
**Scope:** First complete VM-only experiment

> **Latest results:** The repaired models have now been rerun on the existing B
> capture with consistent packet-based labels. Baseline F1 is **0.800** and enhanced
> F1 is **0.929**, with no fine-tuning gain. This is a reanalysis of the existing
> capture, not an independent confirmation. Sections 4.1–4.2 below preserve the
> original process-overlap pilot results. See
> [updated reanalysis](VM_REANALYSIS_001.md) and
> [A training repair](A_TRAINING_REPAIR_001.md).

## Abstract

This project investigates whether a network-specific Markov abnormality feature
improves the cross-network port-scan detection performance of a multilayer
perceptron (MLP). Two laboratory traffic profiles share a topology and scan
configuration but have different benign distributions. A baseline MLP uses four
traffic counts per 10-second window. An enhanced MLP adds a feature computed from
benign state-transition probabilities. Both classifiers train on Network A;
the enhanced model uses a separately calibrated Network B Markov model when
processing B traffic. On a fresh B evaluation capture containing 92 windows,
including 20 scan-positive windows, baseline F1 was 0.400 and enhanced F1 was
0.667. Recall increased from 0.250 to 0.500, with no observed false positives
for either model. Fine-tuning with the tested nonempty adaptation subsets
provided no further improvement. These findings support a preliminary Markov
augmentation advantage on this particular holdout. One synthetic evaluation
capture and limited adaptation coverage prevent a broader generalization claim.

## 1. Research question

The research question is:

> Does adding a network-specific Markov abnormality feature improve an MLP's
> cross-network port-scan detection performance?

The proposed feature expresses how unusual a recent traffic transition is
relative to benign behavior in the network currently being monitored. The
hypothesis is that this context can help an A-trained classifier distinguish
scanning activity when the benign distribution changes in Network B.

A secondary experiment examines whether a small amount of labeled B traffic
improves either classifier through fine-tuning. F1 is the primary metric;
precision and recall describe the associated detection behavior. The experiment
specification is recorded in the repository's [AGENTS.md](../../AGENTS.md).

## 2. Experimental environment and data

### 2.1 Laboratory networks

The Linux testbed uses network namespaces and veth pairs to connect a client,
a forwarding gateway and three protected servers. Simple TCP listeners expose
ports 21, 22, 80, 443 and 8080. These listeners are laboratory services, rather
than complete implementations of the application protocols associated with
those port numbers. The current experiment generates both A and B traffic
inside the Ubuntu VM and captures traffic at gateway interface `client0`.

Network A's benign profile is parameterized using CICIDS2017 Monday, while
Network B's profile is parameterized using CTU-IDSEVAL-6. These are synthetic,
reference-informed traffic distributions. The experiment does not replay the
original datasets or establish that its traffic fully represents production
networks.

The original B profile was too sparse for the initial laboratory workflow.
The scaled B configuration therefore uses a mean rate of approximately one
connection attempt per second, while retaining the reference port distribution,
connection-duration parameter and rejection probability. This design change
preceded the fresh VM evaluation and limits interpretation as a literal
representation of CTU traffic. A's reference-derived mean rate is approximately
4.54 attempts per second. Earlier Mac/uplink0 pilots remain separate from the
VM-only experiment reported here.

### 2.2 Scanning scenario

The mixed captures use the same configured low-intensity TCP-connect scan
profile. Each scan addresses three protected servers and eight ports per server:
21–25, 80, 443 and 8080. Nmap receives a three-second scan-delay setting and
zero retries. Each mixed capture schedules five scan episodes, at offsets of
30, 150, 270, 390 and 510 seconds during a 600-second generation period.
Capturing continues while existing benign sessions drain.

### 2.3 Partition separation

Each partition comes from a distinct capture. Only fully observed 10-second
windows are retained, including complete windows during draining. Partial edge
windows are excluded consistently.

| Partition | Run ID | Windows | Benign | Scan-positive |
|---|---|---:|---:|---:|
| A benign calibration | `a-vm-calibration-001` | 78 | 78 | 0 |
| A mixed training | `a-vm-training-001` | 94 | 74 | 20 |
| B benign calibration | `b-vm-calibration-001` | 102 | 102 | 0 |
| B labeled adaptation | `b-vm-adaptation-001` | 90 | 70 | 20 |
| B held-out evaluation | `b-vm-evaluation-001` | 92 | 72 | 20 |

A calibration supplies the Markov model used to augment classifier training.
B calibration supplies the Markov model used to augment B adaptation and
evaluation. Neither Markov model uses mixed training, adaptation or evaluation
traffic for calibration. B evaluation supplies reporting metrics only.

## 3. Method

### 3.1 Window representation

Traffic is divided into non-overlapping 10-second windows. Each window contains:

1. `connection_attempt_count`
2. `distinct_destination_port_count`
3. `completed_handshake_count`
4. `rejected_attempt_count`

For Markov modeling, each count becomes 0 for zero, 1 for one, or 2 for multiple.
The resulting four-component state has at most 3⁴ = 81 possible values, encoded
deterministically and reversibly.

### 3.2 Markov abnormality

For previous state *i* and current state *j*, the benign transition model uses
additive smoothing:

```text
P(j | i) = (C(i,j) + α) / (sum_k C(i,k) + 81α)
α = 1
abnormality_t = −ln P(S_t | S_(t−1))
```

A and B calibration supply 77 and 101 within-run transitions, respectively.
The first window of each run receives the uniform score ln(81), and transitions
do not cross run boundaries. The Markov model generates a contextual feature;
the MLP performs the final classification.

### 3.3 Classifier training

The baseline MLP takes the four raw aggregate features. The enhanced MLP takes
the same four features plus Markov abnormality. Both use hidden layers of
32 and 16 units with ReLU activation, constant-rate SGD without momentum,
50 training epochs, batch size 32, learning rate 0.01, regularization parameter
0.0001 and random seed 631. The decision threshold is 0.5.

Each variant fits its feature scaler using A training inputs only. A-derived
scaling remains fixed during B adaptation and evaluation. Hidden architecture
and training settings are identical between variants; input dimensionality
differs by the additional feature.

### 3.4 Few-shot fine-tuning

The predefined adaptation fractions are 0%, 1%, 5%, 10% and 25%. One seeded,
label-independent permutation of the 90 adaptation windows supplies nested
subsets of size floor(fraction × 90). Both variants use the same selected rows.
Each nonempty adaptation condition starts from its original A model and uses
five epochs at learning rate 0.001. The A scalers and B Markov model stay fixed.

| Fraction | Selected windows | Benign | Scan-positive | Status |
|---|---:|---:|---:|---|
| 0% | 0 | 0 | 0 | Original A models |
| 1% | 0 | 0 | 0 | Skipped because the subset is empty |
| 5% | 4 | 4 | 0 | Fine-tuned |
| 10% | 9 | 8 | 1 | Fine-tuned |
| 25% | 22 | 19 | 3 | Fine-tuned |

The sampling rule and seed were retained after inspecting these subsets. In
particular, the experiment did not resample to obtain more scan examples.

### 3.5 Ground truth and integrity checks

A window is scan-positive when it overlaps a successful scan's recorded process
interval, using half-open interval boundaries. Scan-specific TCP SYNs to port 24
provide packet anchors for checking all five scan intervals. This labels windows
that may contain both benign and scan traffic, rather than attributing every
packet to an attack.

The evaluation capture contains 29,728 packets. Its 1,880 clock samples show a
maximum measured wall-versus-raw elapsed error of approximately 0.94 milliseconds.
Source hashes match the copied metadata, and independent offline processing
reproduces the sorted capture, features and labels byte-for-byte. Stable sorting
repairs 64 adjacent timestamp reversals while preserving original packet records
and timestamp precision. Original captures remain available for auditing.

## 4. Results

### 4.1 Cross-network performance without fine-tuning

| Model | Precision | Recall | F1 | TP | FP | TN | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline MLP | 1.000 | 0.250 | 0.400 | 5 | 0 | 72 | 15 |
| Enhanced MLP | 1.000 | 0.500 | 0.667 | 10 | 0 | 72 | 10 |

The enhanced model correctly identified five more positive windows and increased
F1 by approximately 0.267 in absolute score. Recall increased by 25 percentage
points. Both models correctly classified all 72 benign windows. The enhanced
model nevertheless missed half of the positive windows.

These are window-level results. Ten correctly classified positive windows do
not mean ten independently detected attacks: the evaluation contains only five
scan episodes.

### 4.2 Performance after fine-tuning

| Adaptation | Baseline precision | Baseline recall | Baseline F1 | Enhanced precision | Enhanced recall | Enhanced F1 |
|---|---:|---:|---:|---:|---:|---:|
| 0% | 1.000 | 0.250 | 0.400 | 1.000 | 0.500 | 0.667 |
| 1% | — | — | Skipped | — | — | Skipped |
| 5% | 1.000 | 0.200 | 0.333 | 1.000 | 0.500 | 0.667 |
| 10% | 1.000 | 0.250 | 0.400 | 1.000 | 0.500 | 0.667 |
| 25% | 1.000 | 0.250 | 0.400 | 1.000 | 0.500 | 0.667 |

Fine-tuning did not improve either model over its 0% condition. At 5%, the baseline
lost one true positive, reducing F1 to 0.333. At 10% and 25%, baseline performance
matched the unadapted result. Enhanced classification decisions remained unchanged
across evaluated conditions. Thus, the enhanced model's advantage already existed
before fine-tuning and cannot be credited to adaptation.

![F1 by adaptation fraction](../evaluation/figures/vm-evaluation-001/f1-by-adaptation.png)

*Figure 1. F1 on the fresh B holdout. Lines connect tested conditions only. The
1% condition has no measurement because its selected subset contains zero rows.*

## 5. Discussion

The primary result is consistent with the hypothesis that network-specific
benign-transition context can help an A-trained classifier on B traffic. In this
pilot, adding that context increased recall without introducing additional false
positives. However, comparing the two complete models does not establish which
transitions caused the improvement. Further analysis and independent repetitions
would be required to identify a reliable mechanism and assess consistency.

The fine-tuning result is inconclusive about adaptation more broadly. The tested
updates provided no benefit under the specified learning rate, epoch count and
small subsets. The 5% subset contained no scan examples, while the 10% and 25%
subsets contained only one and three positive windows. This limited coverage is
one plausible explanation for the weak adaptation response, but the experiment
does not isolate its cause. It does not demonstrate that fine-tuning is generally
ineffective.

Network A training diagnostics also indicate incomplete learning: baseline training F1
was approximately 0.385 and enhanced training F1 was 0.667. Training recall was
0.25 and 0.50, respectively. Since both classifiers miss training positives,
performance limits cannot be attributed solely to transfer from A to B. This
pilot also lacks a separate within-network A holdout, so it cannot quantify the
performance loss specifically caused by crossing networks.

## 6. Limitations

The evaluation uses one capture with five temporally related scan episodes.
Windows from these episodes are correlated and must not be treated as independent
experimental replications. No statistical significance or confidence claim follows
from the observed F1 difference alone.

The testbed uses synthetic benign traffic, simple TCP services and one configured
scan profile. B's rate scaling and the controlled rejection behavior restrict the
scope of conclusions about production networks. The relatively small benign
calibration sequences also provide limited transition coverage across 81 possible
states, although smoothing keeps probabilities defined.

The adaptation pool is too small for a nonempty 1% condition under floor sampling.
Observed zero false positives concern only 72 benign evaluation windows and do not
establish a zero false-positive rate in a larger population. Process-overlap labels
identify scan-containing intervals rather than packet-level attack activity.

Finally, this pilot uses fixed settings without a separate A validation capture.
Any future model selection should use A-only validation and a new B holdout.
Changing settings in response to the present B scores and then reusing this
capture as an untouched test would compromise its holdout role.

## 7. Conclusion and future work

In this controlled pilot, network-specific Markov augmentation improved an
A-trained MLP's detection of scan-positive windows on held-out Network B traffic,
increasing F1 from 0.400 to 0.667 and recall from 0.250 to 0.500 without additional
observed false positives. Few-shot fine-tuning produced no further improvement
under the tested settings.

The findings provide preliminary support for the research hypothesis on this
particular holdout. They do not establish a general cross-network advantage or
show that fine-tuning is ineffective. The pilot is complete. A larger study should
use independent capture-level repetitions, separate A validation, additional scan
conditions and a larger adaptation pool, with the evaluation protocol fixed in
advance.

## 8. Evidence and reproducibility

This report draws on local experiment artifacts rather than a separate literature
review. The dataset names identify the reference profiles used by the project.

- [Evaluation metrics](../experiments/results/vm-evaluation-001/metrics.csv) and
  [full result metadata](../experiments/results/vm-evaluation-001/summary.json).
- [Evaluation verification](../data/processed/b-vm-evaluation-001-verification.json)
  and [reproduction check](../experiments/results/vm-evaluation-001/reproduction-check.json).
- [A model preparation](A_VM_MODELS_001.md),
  [B calibration](B_VM_CALIBRATION_001.md), and
  [B adaptation](B_VM_ADAPTATION_001.md).
- [Evaluation record and reproduction commands](VM_EVALUATION_001.md).
- [F1 figure as PDF](../evaluation/figures/vm-evaluation-001/f1-by-adaptation.pdf).

The saved-model evaluator performs reporting without fitting, threshold adjustment
or model selection. A second reporting pass reproduces all metrics and timestamped
prediction CSVs exactly. All 90 project tests passed, with three socket tests rerun
outside the sandbox because sandbox restrictions prevented local port binding.
