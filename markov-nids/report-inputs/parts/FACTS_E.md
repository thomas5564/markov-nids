# E. Other items a final report should mention

Paths are relative to `markov-nids/`. Dates come from a document's own text where it has one; otherwise
from its file modification time, marked "(mtime)". Commit history only covers 2026-10-02 to 2026-10-13
(7 commits, `git log --all`). Everything later is uncommitted working-tree changes, so git does not date it.

## 1. Timeline

| Date (2026) | Event | Source |
|---|---|---|
| 16–24 Sep | Proposal drafts: `Markov_Port_Scan_Proposal.docx` (16 Sep), `.pptx` (23 Sep), `Revised_Markov_Proposal.pdf` (24 Sep), `Markov Feature Augmentation … .pdf` (24 Sep and 13 Oct versions) | `~/Downloads` file dates |
| 2 Oct | First commits: schema, feature collection, `AGENTS.md` fixing 10 s windows | `git log`; `6b4eb42` |
| 6 Oct | Feature extraction, clients and servers, varied traffic generation | commits `526227d`, `d77aed2`, `18e7064` |
| 13 Oct | Markov scoring | commit `c368954` |
| 20 Oct | Markov augmentation pipeline; reference parameterization; first A calibration and training captures | `docs/MARKOV_AUGMENTATION.md` (dated 2026-10-20), `docs/REFERENCE_PARAMETERIZATION.md`, `docs/A_CALIBRATION_001.md`, `docs/A_TRAINING_002.md` (mtime) |
| 21 Oct | VM-only collection (single Ubuntu VM); first B evaluations; label fix; epoch repair (50 → 2000); pilot reports; midterm presentation | `docs/VM_COLLECTION.md`, `docs/VM_EVALUATION_001.md`, `docs/A_TRAINING_REPAIR_001.md`, `docs/PILOT_REPORT.md` and `docs/REVISED_PILOT_REPORT.md` (both dated 21 October 2026), `~/Downloads/COMP 631 · midterm review.pdf` |
| 21–22 Oct | Balanced adaptation design; slow-scan preparation | `docs/BALANCED_ADAPTATION.md`, `docs/SLOW_SCAN_PREPARATION.md` (mtime) |
| 26 Oct | B fresh evaluation captures (Nmap start times 2026-10-26 21:33–21:41 −0400) | `data/b-fresh-evaluation-00*/scan-*.json` stdout |
| 27 Oct | Fresh B replication (primary result); higher-rate exploratory 001/002; Markov-vs-fine-tuning report | `docs/FRESH_B_REPLICATION_001.md`, `docs/HIGHER_RATE_EXPLORATORY_00{1,2}.md`, `docs/MARKOV_FINETUNING_REPORT.md` (all dated 27 October 2026) |
| 18 Nov | Final report written (file mtime 23 Nov) | `docs/FINAL_REPORT.md` line 3 |
| 1 Dec | Exploratory follow-ups: 10-min calibration context, rolling-sum and history sweeps, calibration scaling, shared and direct calibration, contiguous sampling | `docs/MARKOV_CONTEXT_10MIN_EXPLORATORY_001.md`, `docs/MARKOV_ROLLING_SUM_10MIN_EXPLORATORY_001.md`, `docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md`, `docs/CALIBRATION_SCALING_EXPLORATORY_001.md`, `docs/SHARED_CALIBRATION_EXPLORATORY_001.md`, `docs/calibrated_stats.md`, `docs/MLP_FEATURE_INPUTS.md` (mtime 2026-12-01) |

**How the headline F1 changed:** `docs/FINAL_REPORT.md` lines 175–190 (section 7) tabulates it.

| Stage | Baseline F1 | Enhanced F1 |
|---|---|---|
| Original pilot | 0.400 | 0.667 |
| Label fix | 0.500 | 0.800 |
| Repaired models, pilot capture | 0.800 | 0.929 |
| Fresh replication, mean of 3 captures (27 Oct) | 0.670 | 0.834 |

## 2. Bugs and problems found and fixed

1. **Labels (process overlap → packet-attributed scan SYN).** `docs/FINAL_REPORT.md` line 186: the original labeler marked every window overlapping the Nmap process. Nmap waits about 3 s before its first probe, "so five windows per capture held no scan traffic at all."
   - New policy: `label_policy: scan_syn` (`experiments/plans/fresh-b-replication-001/config.yaml` line 175). Implementation: `features/scan_packets.py`. The port-24 anchor and 0.1 s matching tolerance are at line 184 of the same file (`packet_labeling`).
   - Missing or ambiguous matches fail instead of guessing (`features/scan_packets.py` lines 1–4, 46 and 53).
2. **Under-training (50 → 2000 epochs).** `docs/FINAL_REPORT.md` line 188 and `docs/A_TRAINING_REPAIR_001.md` lines 47–64.
   - The budget was chosen on five blocked Network A folds, using no B data. The fold F1 table is at lines 55–61.
   - Note: the working `config.yaml` still says `epochs: 50` (line 138). The primary run uses the frozen plan config with 2000 (`experiments/plans/fresh-b-replication-001/config.yaml` line 128).
3. **Out-of-order PCAP records.** The first A VM capture failed extraction because tcpdump wrote backward timestamps (`docs/VM_COLLECTION.md` lines 115–131).
   - Fix: `traffic/order_pcap.py` stable external merge sort, plus `traffic/finalize_session.py` recovery.
   - `a-vm-training-001` keeps acquisition status `failed` and was recovered offline (`docs/A_VM_TRAINING_001.md` lines 1–6). B calibration needed 81 adjacent reversals repaired (`docs/B_VM_CALIBRATION_001.md` lines 9–10).
4. **Fine-tuning learning rate silently not applied.** sklearn's SGD optimizer caches its rate. Fine-tuning now overwrites both the estimator parameter and `_optimizer.learning_rate`, so the update really runs at 0.001 (`models/finetune.py` lines 75–76 and 99–104).
5. **Network B too sparse.** The raw CTU reference rate is 0.009370 attempts/s, against 4.539558 for A (`docs/REFERENCE_PARAMETERIZATION.md` line 19).
   - B was scaled to 1.0 attempt/s with quiet/normal/busy states at 0.25/0.50/0.25 and multipliers 0.2/1.0/1.8, keeping CTU's port mix, durations and rejections (`docs/REFERENCE_PARAMETERIZATION.md` lines 24–48; `docs/FINAL_REPORT.md` lines 30–33; `config.yaml` `reference.generator_overrides.network_b`).
6. **Early fine-tuning subsets had almost no scans.** At the midterm the subsets held 0–1 positives.
   - Fixed by a dedicated 35-minute adaptation capture (2,100 s, a scan every 60 s; 246 windows, 105 positive) and balanced subset sampling.
   - Sources: `docs/BALANCED_ADAPTATION.md` lines 11 and 29; `docs/FINAL_REPORT.md` lines 92–103 (partition table).
7. **Exploratory scaling run that scaled the counts twice.** The first shared-calibration runs passed calibration z-scores through the MLP's own A-fitted StandardScaler. They were corrected to direct scaling with that scaler removed.
   - The superseded runs are kept but must not be cited: `docs/calibrated_stats.md` lines 3–8 and 355–370; `docs/SHARED_CALIBRATION_EXPLORATORY_001.md` lines 3–8.
8. **Plain calibration scaling gave false alarms.** With an sd of 0.19, a single benign reject scaled to about 5, giving baseline FP = 12 (`docs/CALIBRATION_SCALING_EXPLORATORY_001.md` line 60).
   - Fixed by a pre-declared sd floor of 1 in the follow-up (`docs/SHARED_CALIBRATION_EXPLORATORY_001.md` lines 31–33).
9. **A misread request produced an extra run.** The "10-minute context" was first implemented as fitting the Markov model on only the last 10 minutes of calibration (`docs/MARKOV_CONTEXT_10MIN_EXPLORATORY_001.md` lines 1–7). The intended rolling 10-minute *sum* of window scores is `docs/MARKOV_ROLLING_SUM_10MIN_EXPLORATORY_001.md`. The first doc does not record that it came from a misunderstanding.
10. **Wording error in FINAL_REPORT:** it says "SYN scan" (lines 35 and 208), but the recorded command is a `-sT` connect scan. See FACTS_A A1.

## 3. Superseded pilots and earlier results (do not cite as primary)

| Doc | What it was | Why superseded |
|---|---|---|
| `docs/B_EVALUATION_001.md` | First zero-shot B evaluation, `b-evaluation-001`: both models F1 1.000 (11 TP, 0 FP, 49 TN), "no measured Markov benefit" (lines 39–40) | Older Mac/uplink0 path, broad scan, 60 windows; replaced by the VM-only protocol (`docs/VM_COLLECTION.md` lines 1–8) |
| `docs/VM_EVALUATION_001.md` | First complete VM-only B pilot (92 windows); enhanced F1 0.267 higher (line 45) | Old process-overlap labels and 50 epochs |
| `docs/PILOT_REPORT.md`, `docs/REVISED_PILOT_REPORT.md` (21 Oct) | Pilot write-ups: 0.400 / 0.667 original (line 25); 0.800 / 0.929 after repair (lines 8–9) | Single, already-inspected capture |
| `docs/VM_REANALYSIS_001.md` | Pilot capture rescored with repaired models | Reanalysis, not held out (`docs/FINAL_REPORT.md` line 190) |
| `docs/FEWSHOT_EXPLORATORY_001.md`, `docs/B_VM_ADAPTATION_001.md` | First fine-tuning sweeps on the 90-window adaptation capture | Subsets with 0–1 positives |
| `docs/LOW_INTENSITY_FOLLOWUP.md`, `docs/MATCHED_LOWINTENSITY_EXPLORATORY.md`, `docs/A_LOWINTENSITY_TRAINING_001.md`, `docs/SLOW_SCAN_PREPARATION.md` | Lower-intensity and slow-scan exploration on the older path | Exploratory |
| `docs/A_CALIBRATION_001.md`, `docs/A_TRAINING_002.md`, `docs/B_CALIBRATION_002.md`, `docs/B_ADAPTATION_001.md` | Mac/uplink0-era captures | Replaced by `a-vm-*` and `b-vm-*` / `b-fresh-*` captures |
| `docs/TECHNICAL_OVERVIEW.md` | Describes the `uplink0` / Mac capture path | Outdated: current data comes from `client0` inside the VM |

## 4. Exploratory analyses after the primary result

All were run after the evaluation captures had been inspected, so they are labeled exploratory.

| Doc | Headline |
|---|---|
| `docs/HIGHER_RATE_EXPLORATORY_001.md`, `-002.md` | Fine-tuning at 10× and 100× the protocol rate gives no reliable gain (FINAL_REPORT section 6, lines 153–173) |
| `docs/MARKOV_CONTEXT_10MIN_EXPLORATORY_001.md` | Markov model fit on the last 60 calibration windows only: mean F1 gain +0.141 against +0.164 (line 54) |
| `docs/MARKOV_ROLLING_SUM_10MIN_EXPLORATORY_001.md` | 60-window rolling sum: much worse, ROC AUC 0.27–0.33 |
| `docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md` | H = 1–10 and 60 under A-fixed scaling: H = 1 best |
| `docs/CALIBRATION_SCALING_EXPLORATORY_001.md` | Per-network z-scaling without an sd floor |
| `docs/SHARED_CALIBRATION_EXPLORATORY_001.md` | Two-stage scaling (superseded) |
| `docs/calibrated_stats.md` | Direct calibration scaling: gain +0.163 against +0.164 for A-fixed; H sweeps; contiguous balanced sampling |
| `docs/MLP_FEATURE_INPUTS.md` | Description of model inputs and scaling |

## 5. Deviations from the proposal worth stating

Sources: proposal PDF and deck, see FACTS_A. No reasons are recorded for any of these.

- 10 s windows instead of 5 s (proposal PDF p. 5).
- A one-transition score instead of a 12-transition mean (p. 6).
- About 10-minute calibration captures (78 and 102 windows) instead of one hour (p. 5).
- No class weights in fine-tuning; the proposal said they would be recomputed (p. 8).
- Labels from packet-attributed scan SYNs instead of first-to-last-probe overlap (p. 5).
- Within-network results:
  - The PDF timeline wanted "initial within-network and cross-network results" (p. 8).
  - The only Network A within-network numbers are the blocked validation folds used for epoch selection (`docs/A_TRAINING_REPAIR_001.md` lines 55–64). That doc says at lines 63–64 that these are "internal validation blocks … not independent A test runs".
- A reverse B → A evaluation (p. 9, "if time permits") was not run. No doc reports one (grep "reverse" in `docs/FINAL_REPORT.md` finds only line 173, which is unrelated).
- The earlier proposal deck planned a Markov detector compared against a Random Forest (slides 7–9). The final design uses an MLP, with the Markov score as a feature.

## 6. Limitations and future work already stated

- **Limitations:** `docs/FINAL_REPORT.md` lines 204–211. These cover one topology and scan profile, one training run and seed, three evaluation captures, and fine-tuning tested only narrowly.
- **Future work:** `docs/FINAL_REPORT.md` lines 219–226 (six items). Items 1–4 are not done. Item 5 (longer-window Markov scores) was partially explored afterwards; see section 4 above.
- **Not covered in FINAL_REPORT:** the direct calibration-scaling robustness check, the history sweeps and contiguous sampling. They exist only in the 1 December exploratory docs.
