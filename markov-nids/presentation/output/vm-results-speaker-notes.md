# Markov NIDS VM pilot

## 1. Markov features for cross-network scan detection

Research question from AGENTS.md: Does a network-specific Markov abnormality feature improve an MLP trained on another network? These slides report the first complete single-VM pilot. Earlier Mac/uplink0 exploratory results remain separate.

## 2. Research question and comparison

Sources: AGENTS.md; models/mlp.py; models/artifacts/a-vm-baseline-001.joblib.json; models/artifacts/a-vm-enhanced-001.joblib.json. Each variant fits scaling only on A training. No evaluation-driven threshold or parameter changes.

## 3. The Markov abnormality feature

Sources: AGENTS.md; markov/pipeline.py; markov/model.py; features/state_encoder.py. Alpha1 smoothing uses 81 destinations. First window per run uses ln(81). No transitions across capture runs. Markov is a feature generator, not the final classifier.

## 4. Controlled laboratory traffic

Sources: frozen data/b-vm-evaluation-001/config.yaml; data/reference/network_a/profile.json; data/reference/network_b/profile.json; session-status.json files. Original B rate about0.00937/s, A about4.54/s. Scaled B retains port mix, duration and rejection probability. Synthetic reference-informed traffic is not a literal dataset replay. Five low-intensity scan episodes use the same configured attack profile.

## 5. Separate data partitions

Sources: finalized/dataset.json and data/processed/*-verification.json for a-vm-calibration-001, a-vm-training-001, b-vm-calibration-001, b-vm-adaptation-001, b-vm-evaluation-001. Each partition is a distinct capture. Each mixed capture has five scan episodes. Edge windows excluded consistently; complete draining windows retained. A calibration77 transitions, B calibration101 transitions.

## 6. Capture and label verification

Source: data/processed/b-vm-evaluation-001-verification.json. 29,728 packets,1,880 clock samples,max error0.000936167seconds. Label1 means any overlap of a full window with a successful same-clock scan interval. Packet anchors are TCP SYNs to port24 from10.63.0.2. Process-overlap ground truth includes mixed benign/scan windows and should not be interpreted as packet-level attribution.

## 7. Markov augmentation improved pilot F1

Source: experiments/results/vm-evaluation-001/summary.json, fraction0. Difference0.6666667-0.4=0.2666667 absolute F1. Reported precision is empirical on this single capture; zero false positives does not establish zero population false-positive risk. No uncertainty claim or statistical significance test.

## 8. The gain came from higher recall

Source: experiments/results/vm-evaluation-001/summary.json, fraction0. Counts concern windows, not independently sampled scan episodes. Do not infer that five or ten separate attacks were detected. Both runs contain five scan episodes.

## 9. Fine-tuning added no improvement

Source: experiments/results/vm-evaluation-001/summary.json. Baseline F1:0%=0.4,5%=1/3,10%=0.4,25%=0.4. Enhanced F1=2/3 throughout. Both precision1.0 at every evaluated fraction. Baseline recall0.25,0.20,0.25,0.25; enhanced recall0.5 throughout. 1% skipped because floor(0.01*90)=0. The native chart has an editable embedded data workbook. Lines connect tested conditions and do not assert interpolated performance.

## 10. Adaptation coverage was limited

Sources: experiments/results/vm-finetune-001/summary.json; models/finetune.py. Each nonzero condition starts from the original A model and receives five epochs at learning rate0.001. A scaling and benign B Markov model remain fixed. The same rows serve both variants. A1% condition needs at least100 adaptation rows under floor sampling. No seed or sampling-rule change was made to obtain more positive examples.

## 11. Limits of the pilot

Sources: docs/A_VM_MODELS_001.md; docs/B_VM_ADAPTATION_001.md; experiments/results/vm-evaluation-001/summary.json. A training F1 baseline0.3846/enhanced0.6667, recalls0.25/0.5. Evaluation settings were frozen; no changes follow these scores. A-only validation is still needed for any future model selection. Fresh independent captures, not random window resplits of this capture, are needed for replication.

## 12. Current conclusion

Sources: experiments/results/vm-evaluation-001/summary.json; docs/VM_EVALUATION_001.md. This completes the first end-to-end VM pilot with separate calibration, training, adaptation and evaluation. No more captures are required to finish this pilot. Further data collection would strengthen scientific claims.