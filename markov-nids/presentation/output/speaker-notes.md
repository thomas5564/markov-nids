# Markov NIDS preliminary results

## 1. Markov features for cross-network scan detection

Research specification: AGENTS.md. These slides distinguish earlier Mac-to-VM pilots from the new single-VM collection phase.

## 2. One research question, two classifiers

Source: AGENTS.md. Network B Markov calibration uses separate assumed-benign B traffic. Evaluation must not guide parameter selection.

## 3. How the Markov feature works

Sources: AGENTS.md; markov/model.py; features/state_encoder.py. Additive smoothing alpha=1. Reset transitions at run boundaries; first-window score ln(81).

## 4. Different benign traffic distributions

Sources: data/reference/network_a/profile.json; data/reference/network_b/profile.json; config.yaml; project experiment documentation. Scaling B is an experimental design change and limits ecological validity.

## 5. Broad scans were easy for both models

Source: evaluation/results/b-evaluation-001.json; docs/B_EVALUATION_001.md. Each model TP=11, FP=0, TN=49, FN=0. Broad scan: 1–1024 plus 8080 on three laboratory servers. One scan episode.

## 6. Lower-intensity scans changed the task

Source: evaluation/results/b-lowintensity-evaluation-001-exploratory.json. Both TP=0, FP=0, TN=100, FN=3. Packet-grounded labels were necessary because process and capture clocks disagreed.

## 7. Matched training gave a small Markov signal

Source: evaluation/results/b-lowintensity-evaluation-001-matched-A-exploratory.json; docs/MATCHED_LOWINTENSITY_EXPLORATORY.md. Baseline TP0 FP0 TN100 FN3; enhanced TP1 FP0 TN100 FN2. A training had 59 selected windows, only 3 positive. Training F1 baseline0, enhanced0.5. B capture had already been inspected and reused; this is not a fresh confirmatory test. Precision is reported as zero when there are no positive predictions.

## 8. Fine-tuning did not change predictions

Sources: experiments/results/fewshot-lowintensity-exploratory-001/summary.json; exploratory-context.json; update-verification.json; docs/FEWSHOT_EXPLORATORY_001.md. Same nested subsets for both models, each fraction starts from the original A model, A scaling and B Markov model fixed. Adaptation labels remain provisional due to clock issues. Enhanced precision1 recall1/3 for all fractions; baseline precision/recall0.

## 9. What limits these findings

Sources: docs/MATCHED_LOWINTENSITY_EXPLORATORY.md; docs/FEWSHOT_EXPLORATORY_001.md. Do not tune to improve these evaluation scores. Independent captures and a frozen protocol are needed for confirmatory claims.

## 10. The new collection phase improves reliability

Sources: data/processed/a-vm-training-001-verification.json; docs/A_VM_TRAINING_001.md. 79,406 packets; 74 negative windows and20 positive. The new training capture has not yet produced new model results. Calibration completion is based on user terminal output, not local verification. Both sources use mnids-b-client and gateway client0, distinct from earlier Mac/uplink0 pilots.

## 11. What we can say today

All performance statements refer to earlier exploratory captures. Sources: the three evaluation JSON reports and few-shot summary cited on preceding slides. Avoid presenting pilot F1 as a reliable estimate of cross-network performance.

## 12. Next: a frozen, repeatable experiment

Follow AGENTS.md: no evaluation data for training, calibration or parameter selection. Fine-tuning fractions0/1/5/10/25%, five epochs, learning rate0.1× original, fixed A scaling. Repeated independent captures are needed to assess variability. The completed calibration must be independently checked before model fitting.