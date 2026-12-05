# Matched low-intensity A-to-B exploratory comparison

Ran the newly saved A low-intensity model pair on the existing B low-intensity
capture, using exactly the same 103 windows, packet-anchor labels and B Markov
scores as the previous broad-trained-model diagnostic. Three windows are labeled
scan and 100 benign. Both networks' runs use the same eight-port, three-second
spacing scan profile. The attack profile now matches across A training and B
inference, unlike the prior broad-trained/slow-tested comparison.

## Results

| Model trained on A low-intensity traffic | F1 | Precision | Recall | TP | FP | TN | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline (four counts) | 0.000 | 0.000 | 0.000 | 0 | 0 | 100 | 3 |
| Enhanced (four counts plus Markov) | 0.500 | 1.000 | 0.333 | 1 | 0 | 100 | 2 |

Enhanced-minus-baseline F1 is 0.5 for this particular exploratory capture.
Baseline precision is reported as zero by the metric's zero-division convention
because it predicts no positives. Both retain threshold 0.5.

| Packet-labeled scan window start | Baseline scan probability | Enhanced scan probability |
|---|---:|---:|
| 1792557420 | 0.457771 | 0.368776 |
| 1792557430 | 0.427483 | 0.569539 |
| 1792557440 | 0.457408 | 0.377326 |

Enhanced detects only the middle window containing nine rejections and five
distinct ports. These are classifier outputs, not evidence that every scan flow
in that window was individually detected. The complete scan remains only partly
detected under window-level metrics.

## Fixed models and integrity checks

Loaded the saved `a-lowintensity-training-001-baseline.joblib` and
`a-lowintensity-training-001-enhanced.joblib`; neither was retrained or tuned.
Both retain the same settings and source training-manifest hash. Scaling uses
the saved A low-intensity training statistics, never B evaluation statistics.
Verified shared-feature means/scales match between variants, and scaler arrays
and classifier weights remain unchanged through prediction. All saved model
artifact hashes are unchanged.

Verified the source CSV, PCAP, packet audit and prior prediction-file hashes.
Reconstructed the unchanged `b-markov-calibration-002.json` model from benign B
calibration and recomputed all Markov scores. They match the prior diagnostic's
scores. Window identities and ground-truth labels also match exactly. No
threshold or hyperparameter was selected using these predictions.

## Artifacts

- `evaluation/results/b-lowintensity-evaluation-001-matched-A-exploratory.json`:
  metrics, confusion counts, settings, source/model hashes and limitations.
- `evaluation/results/b-lowintensity-evaluation-001-matched-A-exploratory-predictions.csv`:
  per-window labels, counts, Markov scores, probabilities and predictions.

The earlier broad-trained-model result and all input captures are preserved.

## Interpretation and limitations

This is a positive difference for one window, not a demonstrated general Markov
advantage. There is one A training scan and one B scan, each represented by three
correlated positive windows. Both low-intensity training diagnostics already
showed weak fit (baseline detects zero training positives; enhanced one). Small
sample variation, model initialization and class imbalance may matter.

The B capture was inspected before the A follow-up was designed. Its reuse is
exploratory and must not be presented as a fresh confirmatory holdout. Process
clock alignment remains unresolved; both runs use independently packet-anchored
labels. B inference includes trailing idle/drain windows, while A training uses
full generation windows. This selection difference is recorded rather than
silently normalized away. The original broad-scan experiment is a separate result.

Next define an independent replication protocol with adequate A training data
and fresh matched B evaluation captures, fixed settings and a consistent window
selection policy. Do not tune against this reused B capture or pool it with
future confirmatory results without disclosing the exploratory role. Keep
few-shot adaptation captures separate from evaluation.
