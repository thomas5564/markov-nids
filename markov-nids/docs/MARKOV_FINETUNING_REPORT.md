# Markov Feature Augmentation as an Alternative to Fine-Tuning for Cross-Network Port-Scan Detection

COMP 631 — Experimental report, 27 October 2026

## Abstract

This project investigates whether network-specific Markov feature augmentation serves as a viable alternative to labeled fine-tuning when an MLP transfers to a network with a different benign traffic distribution. The primary comparison is an A-trained enhanced MLP using benign-only B Markov calibration without classifier updates versus an A-trained baseline MLP fine-tuned on labeled B windows. On three fresh B evaluation captures, unadapted enhanced F1 was 0.786, 0.867 and 0.848, exceeding baseline F1 under every prescribed fine-tuning fraction. Fine-tuning for five epochs at learning rate 0.001 changed no classification metrics. Exploratory higher-rate experiments showed that baseline fine-tuning can outperform unadapted augmentation in some conditions, but not consistently across captures. The results support Markov augmentation as a promising alternative under the tested protocol, while leaving its general superiority and comparative operational cost unresolved.

## Research question and method

The central research question is: **Can a network-specific Markov abnormality feature provide effective cross-network detection as an alternative to fine-tuning the classifier on labeled target-network traffic?**

The two deployment strategies are:

1. **Markov augmentation without target classifier updates:** train the enhanced MLP on A, calibrate a B Markov model using separate assumed-benign B traffic, and leave the MLP weights fixed.
2. **Labeled target fine-tuning:** train the baseline MLP on A and update its weights using a fraction of the separate labeled B adaptation pool, retaining A feature scaling.

The baseline without fine-tuning measures the transfer gap. Fine-tuning the enhanced model tests whether combining the strategies adds value; it is a secondary comparison. Augmentation still requires target-network calibration and an enhanced classifier trained on A. It avoids labeled mixed B examples for classifier updates, but is not adaptation-free or a feature that can simply be appended to an already-trained four-input classifier.

Network A and Network B use the same laboratory topology and low-intensity scan behavior, with different benign traffic profiles informed by CICIDS2017 Monday and CTU-IDSEVAL-6 respectively. Traffic is synthetic and reference-informed, rather than a replay of those datasets. Network B includes a declared traffic-rate scaling override.

Traffic is represented by non-overlapping 10-second windows containing connection attempts, distinct destination ports, completed handshakes and rejected attempts. The baseline MLP receives these four counts. The enhanced MLP receives the same counts plus a Markov abnormality feature. Both classifiers otherwise use the same architecture and original training settings.

Each count is discretized as zero, one or multiple, producing 81 possible states. Separate benign-only calibration captures supply smoothed first-order state-transition probabilities for each network. Abnormality is the negative logarithm of the transition probability; the first window of each capture receives ln(81). The Markov model supplies a feature, while the MLP performs classification.

The repaired A models were fixed before the three fresh B evaluation captures. A feature scaling, decision threshold 0.5 and B benign calibration remained fixed. Calibration, adaptation and evaluation use separate captures. Packet-attributed scan SYNs determine positive windows; partial edge windows are excluded and complete draining windows are retained.

## Data and validation

| Partition | Windows | Positive windows | Scan episodes |
|---|---:|---:|---:|
| B adaptation | 246 | 105 | 35 |
| B evaluation 001 | 95 | 15 | 5 |
| B evaluation 002 | 86 | 15 | 5 |
| B evaluation 003 | 94 | 19 | 5 |

All completed captures passed recorded config, seed, schedule and source-hash checks. Packet audits contain 24 attributed SYN flows per episode. Maximum recorded clock drift was below 2.5 ms in every included capture, within the 100 ms limit. Failed acquisition attempts were excluded. The same A model hashes and fixed B calibration artifact were preserved.

## Fresh evaluation without fine-tuning

| Capture | Baseline F1 | Precision | Recall | Enhanced F1 | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 0.522 | 0.750 | 0.400 | 0.786 | 0.846 | 0.733 |
| 2 | 0.800 | 1.000 | 0.667 | 0.867 | 0.867 | 0.867 |
| 3 | 0.690 | 1.000 | 0.526 | 0.848 | 1.000 | 0.737 |

Enhanced-minus-baseline F1 differences were +0.264, +0.067 and +0.159. Mean capture F1 was 0.670 for baseline and 0.834 for enhanced. As a secondary pooled summary across 275 windows, baseline F1/precision/recall were 0.675/0.929/0.531; enhanced values were 0.835/0.905/0.776. Enhanced detected 38 of 49 positive windows compared with 26 for baseline, while producing four false positives compared with two. Thus, the gain primarily reflects increased recall, with a precision tradeoff in the pooled results. Pooled windows are correlated and should not be treated as independent replications.

## Direct comparison of the alternatives

| Capture | Markov augmentation, no fine-tuning | Baseline with prescribed fine-tuning, every fraction | F1 difference |
|---|---:|---:|---:|
| 001 | 0.786 | 0.522 | +0.264 |
| 002 | 0.867 | 0.800 | +0.067 |
| 003 | 0.848 | 0.690 | +0.159 |

Under the prescribed procedure, Markov augmentation delivers higher F1 without labeled B classifier updates. Its data requirement is a separate assumed-benign B calibration capture; baseline fine-tuning uses labeled mixed B adaptation examples. These inputs impose different collection and trust requirements. Runtime, annotation effort, calibration contamination and deployment cost were not measured, so the experiment does not establish that augmentation is universally cheaper or easier.

The exploratory rate 0.1 qualifies the comparison. At 1% adaptation, baseline F1 is 0.800, 0.788 and 0.895, compared with unadapted enhanced F1 of 0.786, 0.867 and 0.848. Fine-tuning therefore exceeds unadapted augmentation in captures 001 and 003, while augmentation remains better in 002. This is evidence against an unconditional superiority claim for either strategy. Because the rates were explored after evaluation inspection, this comparison is diagnostic rather than a validated choice of fine-tuning settings.

## Fine-tuning design

Adaptation fractions were 0%, 1%, 5%, 10% and 25%, selecting 0, 2, 12, 24 and 61 windows from the separate B adaptation pool. Seeded balanced nested subsets were shared across model variants and learning-rate conditions. The 1% subset contained one benign and one scan-positive window; the 25% subset contained 31 benign and 30 positive windows. These percentages describe updates using an already-labeled pool, rather than the annotation cost of finding those examples.

Each condition started independently from the original A model and ran five epochs. The original training rate was 0.01. Fine-tuning rates were 0.001 under the required protocol, followed by user-requested exploratory rates of 0.01 and 0.1. The higher rates were tried after evaluation results had been inspected and therefore constitute sensitivity analysis on reused evaluation data.

## Learning-rate results

At 0.001, predicted labels and classification metrics were unchanged for every fraction and capture. Probabilities changed by at most approximately 0.01452 without crossing the decision threshold. At 0.01, baseline F1 remained unchanged; enhanced F1 fell from 0.867 to 0.828 on evaluation 002 at 5% and 25%, with other F1 values unchanged.

At 0.1, results were more sensitive to the adaptation subset:

| Capture | Model | 0% F1 | 1% F1 | 5% F1 | 10% F1 | 25% F1 |
|---|---|---:|---:|---:|---:|---:|
| 1 | baseline | 0.522 | 0.800 | 0.522 | 0.522 | 0.522 |
| 1 | enhanced | 0.786 | 0.741 | 0.786 | 0.786 | 0.640 |
| 2 | baseline | 0.800 | 0.788 | 0.800 | 0.800 | 0.800 |
| 2 | enhanced | 0.867 | 0.828 | 0.828 | 0.867 | 0.828 |
| 3 | baseline | 0.690 | 0.895 | 0.690 | 0.690 | 0.690 |
| 3 | enhanced | 0.848 | 0.848 | 0.848 | 0.848 | 0.774 |

The baseline’s largest changes occurred at 1% adaptation. On capture 001, recall rose from 0.400 to 0.800 while false positives increased from two to three. On capture 003, recall rose from 0.526 to 0.895 while false positives increased from zero to two. On capture 002, recall rose from 0.667 to 0.867, but five false positives reduced precision from 1.000 to 0.722 and slightly reduced F1. The stronger update therefore increased sensitivity but did not consistently improve the precision–recall balance.

The high-rate 1% baseline exceeded the high-rate 1% enhanced model on captures 001 and 003. This does not negate the original unadapted comparison: it shows that the effect of augmentation interacts with the adaptation setting. Enhanced F1 did not improve over its own unadapted value in any tested condition.

## Interpretation of the two-window effect

The 1% subset used the same zero-based adaptation-row indices, 77 and 164, in all runs. Larger subsets included those windows plus additional examples. Under the configured batch size of 32, the 2-, 12- and 24-window subsets fit within one batch per epoch, while the 61-window subset uses multiple batches. Consequently, increasing the subset changes the examples contributing to each update and, at 25%, the number of updates; it does not simply repeat the two-example update more often.

A plausible explanation is that the two-window subset produced a strong directional update at learning rate 0.1, while gradients from additional examples counteracted that movement. This explanation has not been established by gradient analysis, loss comparisons or repeated subset seeds. The result could also depend strongly on the selected examples and their proximity to the learned decision boundary. It should not be interpreted as evidence that less adaptation data is generally better.

## Limitations and next analysis

Only three B evaluation captures, one A training capture, one B calibration capture and one adaptation pool were used. The laboratory has one topology and one attack profile; scan windows within an episode are correlated. The high-rate analysis reused already inspected evaluation captures. Neither the learning rate nor the 1% fraction should be selected as a validated deployment setting from these scores.

A useful next diagnostic is to inspect the two selected windows and changed predictions, compare adaptation loss before and after updates, and repeat predefined adaptation seeds while reporting every outcome. Selecting a final rate requires separate adaptation/validation data and subsequent testing on a new holdout. Any such experiments should retain the required-protocol result as a separate primary comparison.

## Conclusion

Network-specific Markov augmentation is a viable candidate alternative to labeled fine-tuning in this controlled setting: without updating the classifier on B, it outperformed baseline fine-tuning at all fractions under the prescribed five-epoch, 0.001-rate protocol. This supports using benign target-network calibration to obtain useful network context when labeled adaptation examples are limited.

The evidence does not establish that augmentation is better than well-selected fine-tuning in general. Higher-rate exploratory fine-tuning surpassed unadapted augmentation on two captures for one two-example subset, while remaining worse on the third. The supported conclusion is that augmentation offers a consistent benefit across these three captures under the fixed protocol, whereas the observed fine-tuning benefit is sensitive to the chosen rate and examples. A stronger alternative-to-fine-tuning claim requires rates selected on separate validation data, repeated adaptation subsets and new held-out evaluations, alongside measurement of calibration and labeling costs.

## Reproducible artifacts

- [Fresh replication report](FRESH_B_REPLICATION_001.md).
- [Learning rate 0.01 diagnostic](HIGHER_RATE_EXPLORATORY_001.md).
- [Learning rate 0.1 diagnostic](HIGHER_RATE_EXPLORATORY_002.md).
- Full settings, source hashes, subset indices, model artifacts, losses and predictions are in `experiments/results/fresh-b-replication-001/`, `experiments/results/higher-rate-exploratory-001/` and `experiments/results/higher-rate-exploratory-002/`.
- Configurations are stored in the corresponding experiment plan and `configs/higher-rate-exploratory*/config.yaml`.
