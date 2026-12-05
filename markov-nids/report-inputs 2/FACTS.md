# Report inputs: facts and sources

Gathered 2026-12-01 from the `markov-nids` repository (read-only). Each fact cites
its source path, with line numbers where useful. UNKNOWN means nothing in the repo
records it.

- No file under `experiments/results/`, `models/artifacts/` or any other frozen
  artifact was modified. All 637 `fixed_artifact_sha256` entries across
  `experiments/plans/*/plan.json` were re-verified after the work and match.
- Section D ablations are exploratory. Their outputs are only in
  `report-inputs/ablations/`.

## Contents

| Section | Where |
|---|---|
| A. Confirm or correct | below, "Section A" |
| B. CSV exports | `direct_metrics.csv`, `afixed_metrics.csv`, `history_sweep.csv`, `partitions.csv`, `profiles.csv`, `scaling_stats.csv`, `markov_examples.csv`, `example_windows.csv`; notes below, "Section B" |
| C. Analyses on saved predictions | `c1_episodes.csv`, `c2_enhanced_only_position.csv`, `c3_disagreements.csv`, `c4_feature_identity.csv`; notes below, "Sections C and D" |
| D. Exploratory ablations | `d_ablations.csv`, `d_markov_score_summary.csv`, `ablations/`; notes below |
| E. Other items for the report | below, "Section E" |

## Points the write-up should not miss

1. **The scan is a TCP connect scan (`nmap -sT`), not a SYN scan.**
   `docs/FINAL_REPORT.md` calls it a "SYN scan" at lines 35 and 208. See A1.
2. **A-fixed scaling is the primary result** (`fresh-b-replication-001`). The
   direct per-network calibration appears only in `docs/calibrated_stats.md`,
   as exploratory. See A3.
3. **D1 (exploratory):** a baseline given the previous window's 4 counts scored
   mean F1 0.847 with 0 false positives. That is as high as the Markov-enhanced
   model (0.826). Much of the Markov gain may therefore come from temporal
   context. This is one seed, and should be reported as a caveat.
4. **D2 (exploratory):** scoring B with A's Markov model gave mean F1 0.623.
   Network-specific calibration matters.
5. **C1:** every model detects all 15 of 15 episodes. The Markov gain is more
   windows flagged within each episode, mostly the last window of an episode
   (C2). It is not more episodes found.
6. **C3:** the pooled exact McNemar p-value is 0.0129 for A-fixed and 0.210 for
   direct. Windows are correlated, so treat these as descriptive.

---

## A. Confirm or correct

Paths are relative to `markov-nids/` unless they start with `~/` or `../`. "Proposal PDF" means
`~/Downloads/Markov Feature Augmentation for Cross-Network Evasive Port Scan Detection (3).pdf`, the latest
of the four written proposal PDFs in `~/Downloads` (file date 24 Nov). "Proposal deck" means
`~/Downloads/Markov_Port_Scan_Proposal.pptx` (23 Sep). Neither file is in the repository.

### A1. Nmap command

**It is a TCP connect scan (`-sT`), not a SYN scan (`-sS`).**

The command recorded verbatim in every scan metadata file of every mixed VM capture is:

```
nmap -sT -Pn -n -r --max-parallelism 1 --max-retries 0 --scan-delay 3000ms -p 21-25,80,443,8080 10.64.0.11 10.64.0.12 10.64.0.13
```

This command is identical in `data/{a-vm-training-001, b-vm-adaptation-001, b-vm-evaluation-001, b-balanced-adaptation-002, b-fresh-evaluation-001..003}/scan-*.json`. For example, see `data/b-fresh-evaluation-001/scan-1.json` line 10, key `"command"`.

Breakdown of the flags:

| Flag | Meaning |
|---|---|
| `-sT` | TCP connect scan |
| `-Pn` | No host discovery |
| `-n` | No DNS resolution |
| `-r` | Ports in sequential order |
| `--max-parallelism 1` | One probe at a time |
| `--max-retries 0` | No retries |
| `--scan-delay 3000ms` | 3 s between probes |
| `-p 21-25,80,443,8080` | 8 ports |

The targets are the 3 servers, so there are 24 probes per episode.

- **Where the command is built:** `traffic/run_experiment.py` lines 24–43 (`scan_command`). The flag list is at lines 41–43.
- **Where the settings come from:** the `scan_profiles.low_intensity` block in each frozen session config, e.g. `data/b-fresh-evaluation-001/config.yaml` lines 151–155: `ports: 21-25,80,443,8080`, `delay_milliseconds: 3000`, `max_retries: 0`, `timeout_seconds: 300`.
- **Nmap version:** 7.98. Each scan took about 24.0 s ("scanned in 24.04 seconds"), per the `stdout` recorded in `data/b-fresh-evaluation-00*/scan-*.json`.
- **Other docs agree it is a connect scan:** `docs/SCAN_LABELING.md` line 20 ("TCP connect scanning (`-sT`)"), `docs/PILOT_REPORT.md` line 77, `docs/REVISED_PILOT_REPORT.md` line 74. The proposal PDF (p. 4, §3.1.1.2) and the proposal deck (slides 1 and 10) also say "TCP connect scans".

**Wording discrepancy to fix:** `docs/FINAL_REPORT.md` calls it a "SYN scan" in two places.
- Line 35: "a low-intensity Nmap SYN scan of ports 21–25, 80, 443 and 8080".
- Line 208: "slow SYN scan of 8 ports".

The labels are based on the client's SYN packets. That is presumably where the wording came from, but the scan type is `-sT` (connect).

### A2. Recorded reasons for changes from the proposal

What the proposal said, with sources:

| Change | What the proposal said | Source |
|---|---|---|
| a. Window length | "non-overlapping segments of 5 second windows" | Proposal PDF p. 5, §3.2 |
| b. Score length | Mean of −log P over the last L transitions; "for simplicity, the project will use 12 transitions in this score" | Proposal PDF p. 6, §3.4, formula m_t = −(1/L) Σ_{u=t−L+1}^{t} log P_N(S_u \| S_{u−1}) |
| c. Calibration amount | "A separate Markov model will be trained using an hour of benign traffic from each network." | Proposal PDF p. 5, §3.3 |

The earlier proposal deck differs from the PDF:
- Slide 6 already uses "10 seconds per non-overlapping traffic window".
- Slide 8 uses a log-likelihood ratio between two Markov models (benign and scan), summed over "the current 15-minute history".

What the project records instead:

- **a. 10 s windows.**
  - `../AGENTS.md` line 24 fixes "non-overlapping 10-second windows". It was added in commit `6b4eb42` ("Implement feature collection", 2026-10-02), the first commit touching AGENTS.md (`git log -- AGENTS.md`).
  - `config.yaml` sets `capture.window_seconds: 10`.
  - **Reason for 10 s instead of 5 s: UNKNOWN.** No doc, note or commit message states one. The 7 commit messages are short implementation labels; see `git log --all`.
- **b. One-transition score.**
  - `../AGENTS.md` lines 53–57 specify "Estimate: P(S_t | S_{t-1})" with additive smoothing, and say the model "produces an abnormality feature".
  - The implemented score is m_t = −ln P(s_t | s_{t−1}), with ln 81 for the first window. See `docs/FINAL_REPORT.md` lines 48–64 and `markov/pipeline.py` `scores_for`.
  - **Reason for dropping the 12-transition mean: UNKNOWN.** Nothing is recorded.
  - Related evidence collected afterwards (exploratory): longer sums performed worse. See `docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md` and `docs/MARKOV_ROLLING_SUM_10MIN_EXPLORATORY_001.md`. `docs/FINAL_REPORT.md` line 225 lists "Try higher-order or longer-window Markov scores" as future work.
- **c. Calibration of 78 / 102 windows instead of one hour.**
  - Calibration captures use the standard 600 s generation period: `data/a-vm-calibration-001/config.yaml` line 168 and `data/b-vm-calibration-001/config.yaml` line 168 (`duration_seconds: 600`).
  - `docs/VM_COLLECTION.md` line 13: "`collection` in config.yaml fixes a 600-second generation period".
  - Full windows from the drain period are kept, which gives 78 and 102 windows. See `docs/B_VM_CALIBRATION_001.md` lines 11–15 ("102 full benign windows", "Counts include the capture drain period").
  - **Reason for 10 minutes instead of one hour: UNKNOWN.**

The proposal PDF has two further deviations, also with no recorded reason:
- **Class weights.** p. 8 §3.5.2 says "Class weights will be recomputed from the selected adaptation sample". The implementation uses no class weights (see A5).
- **Labels.** p. 5 says windows "overlapping a scan episode, from its first to its final probe". The final protocol instead requires a packet-attributed scan SYN in the window (see E).

### A3. Which scaling the final docs treat as primary

**A-fixed is primary.** That is the StandardScaler fitted on Network A training rows, from `fresh-b-replication-001`. `docs/FINAL_REPORT.md` never mentions direct per-network calibration scaling: a grep for "direct", "calibrated_stats", "shared calibration" and "z =" finds nothing relevant.

Quotes from `docs/FINAL_REPORT.md`:
- Line 77 (classifier table): "| Scaling | Standard scaling fitted on Network A training rows only |"
- Line 84: "4. Score each B evaluation capture with B's Markov model, apply the frozen A scaler, and evaluate both MLPs."
- Line 90: "The A feature scaler stays fixed."
- Line 110: "The two Network A models, the B Markov model, the A scaler, the 0.5 threshold and all fine-tuning settings were recorded with hashes before the three B evaluation captures were analyzed."
- Line 236 (reproducibility table): main results come from `experiments/results/fresh-b-replication-001/`.

The project rules also require it: `../AGENTS.md` line 99, "Feature scaling remains fixed from Network A training."

The direct run (`shared-calibration-direct-exploratory-001`, and the `-h{1..10}` and contiguous variants) appears only in `docs/calibrated_stats.md`, labeled exploratory:
- Lines 3–8: correction note.
- Line 355: "## What was wrong and what changed".
- Lines 677 and 765: contiguous-sampling sections.

The earlier two-stage version is in `docs/SHARED_CALIBRATION_EXPLORATORY_001.md`. Lines 3–8 mark it as superseded ("should not be cited").

### A4. Citations

**CTU-IDSEVAL-6: authors, year, URL and DOI are UNKNOWN.** No citation is recorded anywhere in the repo, its parent directory or the proposal PDF reference list. What is recorded:
- **Dataset name:** "CTU-IDSEVAL-6 benign user traffic". Sources: `config.yaml` line 6, `data/reference/network_b/profile.json` line 7, `../AGENTS.md` line 18.
- **Source file:** `/Users/thomaschoo/Downloads/COMP-631/pcap/ctu-idseval-6-benign-user-traffic-1.pcap`, SHA-256 `e09df1ac62d9753ed2360373915427432292192dc06e20572e45716a2932c8ce`. Source: `data/reference/network_b/profile.json` lines 39–40. That `pcap/` directory is empty now.
- The proposal PDF (p. 4) describes CTU-IDSEVAL-6 in words but gives no reference entry for it.

For comparison, CICIDS2017 Monday was downloaded from the Hugging Face dataset `bencorn/CICIDS2017`, file `pcaps/Monday-WorkingHours.pcap` (`data/hugging_face.py` lines 3–8). Its formal citation is also UNKNOWN.

**arXiv:2607.00553:** the only record is the proposal PDF, p. 9, reference [3]:

> M. A. Hakim, M. S. Uddin, and T. I. Anich, "Cross-Domain Generalization Failure in Lightweight Intrusion Detection Models for IIoT Networks," arXiv preprint arXiv:2607.00553, 2026. https://arxiv.org/abs/2607.00553

- The proposal spells the third author **"Anich"**, with the initials T. I.
- "Anis" appears nowhere in the repo or proposal.
- I did not check the arXiv page itself, so whether "Anich" is the correct spelling is UNKNOWN.

The other references in the proposal PDF, p. 9:
- [4] ProtoMark, Xu et al., Applied Soft Computing 192, 114806, 2026, doi 10.1016/j.asoc.2026.114806
- [5] Qu & Lu, JIT 15(5), 2014, doi 10.6138/JIT.2014.15.5.14
- [6] DI-NIDS, Layeghy et al., KBS 273, 110626, 2023, arXiv 2210.08252
- [7] AlignAD-VAE, Saka et al., TrustCom 2025

The proposal deck, slide 13, also cites Ring, Landes & Hotho (2018, PLOS ONE 13(9) e0204507) and Gates (2009, NDSS).

### A5. Classifier implementation

`models/mlp.py`, class `WindowMLP`:

- **Library and class:** scikit-learn `MLPClassifier` (line 5; constructed at lines 33–41). The primary runs used sklearn 1.9.1 (recorded in `experiments/results/fresh-b-replication-001/evaluation-001/00pct-baseline.json` lines 318–321).
- **Architecture and hyperparameters:**
  - `hidden_layer_sizes=(32, 16)`, `activation='relu'`
  - `solver='sgd'`, `learning_rate='constant'`, `learning_rate_init=0.01`
  - `momentum=0.0`, `nesterovs_momentum=False`, `alpha=0.0001` (L2)
  - `batch_size=32`, capped to the number of rows (line 68)
  - `random_state=631`, `shuffle=True`, `early_stopping=False`
  - Values are in `experiments/plans/fresh-b-replication-001/config.yaml` lines 124–141 and the frozen model metadata `experiments/results/a-training-repair-001/a-repaired-baseline.joblib.json` line 17 (`"epochs": 2000`).
- **Loss:** not set explicitly. `MLPClassifier` minimizes cross-entropy (log-loss) with a logistic output for binary targets; this is sklearn behaviour, not repo code. The per-epoch `classifier.loss_` is recorded (line 71).
- **Training loop:** `fit` (lines 59–73) fits the `StandardScaler` on the training rows (line 66). It then calls `classifier.partial_fit(scaled, y, classes=[0, 1])` once per epoch for `epochs` iterations (lines 69–71). The docstring (lines 23–25) says: "partial_fit performs exactly one epoch, avoiding early stopping or implicit validation splits."
- **Prediction threshold:** `predict` returns `predict_proba >= threshold`, with threshold 0.5 (lines 75–81).
- **Class weighting:** none. `MLPClassifier` has no `class_weight` parameter, and a grep for `class_weight|sample_weight|compute_class_weight` in `models/ experiments/ evaluation/` finds nothing.
- **Early stopping:** disabled (`early_stopping=False`, line 40). The number of epochs (2000) was chosen on five blocked Network A validation folds (`docs/A_TRAINING_REPAIR_001.md` lines 47–64; `docs/FINAL_REPORT.md` line 188).

**Fine-tuning** (`models/finetune.py`, function `finetune`, lines 72–112):
- **Copy:** each run starts from a `copy.deepcopy` of the A-trained model (line 84), so every fraction starts independently from the original.
- **Optimizer state is reused, not reset.** The deep copy keeps the fitted weights and sklearn's `_optimizer` object. The learning rate is overwritten in both places, `set_params(learning_rate_init=rate, ...)` (line 99) and `_optimizer.learning_rate` / `.learning_rate_init` (lines 103–104). The docstring (lines 75–76) explains why: "The SGD optimizer caches its active rate separately from sklearn's estimator parameter. Set both to avoid silently continuing at the original rate."
- **Rate and epochs:** rate = 0.01 × 0.1 = 0.001 (line 98). Exactly 5 epochs, enforced at lines 79–81 unless `exploratory=True`.
- **Batch size and seed:** `batch_size = min(32, n_rows)`; `random_state` is reset to the seed (line 99–100).
- **Updates:** 5 calls to `classifier.partial_fit(scaled, labels[indices])` (lines 107–109).
- **Constraints:** only no-momentum constant-rate SGD is accepted (lines 96–97).
- **Scaler frozen:** the A-fitted scaler is only used to `transform`, never refit (line 105).
- **Class weights are not recomputed.** There are none at all, which differs from proposal PDF p. 8.
- **Row selection:** `select_rows` (lines 8–38, plus `contiguous_blocks` at lines 41–69) supports `random`, `balanced` (seeded, nested, alternating classes) and `contiguous_balanced` (added 2026-12-01, exploratory runs only). The primary run used `balanced` (`experiments/plans/fresh-b-replication-001/config.yaml` line 182, `sampling: balanced`).

### A6. Feature extraction

- **Tools:**
  - **Capture:** tcpdump, run as `ip netns exec mnids-b-gateway tcpdump -i client0 -nn -s 0 -U -w capture.pcap` (`traffic/collect_session.py` line 68).
  - **Sorting:** a stable sort of PCAP records in pure Python (`traffic/order_pcap.py`).
  - **Parsing:** Scapy `PcapReader` (`traffic/extract_pcap.py` lines 8 and 25; `traffic/finalize_session.py` lines 6 and 52).
  - **Window logic:** `features/tcp_window_extractor.py`, class `TCPWindowFeatureExtractor`.
  - dpkt and tshark are not used. Scapy 2.8.0 is installed (`pip list`).
- **Scope:** only TCP packets over IPv4 or IPv6 are processed (lines 135–147). A new attempt is counted only if the destination is in the protected subnet 10.64.0.0/24 (lines 157–163; subnet passed in at `traffic/extract_pcap.py` line 23).
- **Attempt tracking:** each attempt is keyed by the 5-tuple (TCP, source IP, source port, destination IP, destination port). The reverse key matches server replies (lines 151–153).

| Feature or event | How it is counted |
|---|---|
| Attempt | A SYN without ACK creates an attempt and increments `connection_attempt_count` (lines 155–178). |
| Distinct ports | The destination port is added to a per-window set, so the count is the number of distinct ports (lines 177–178 and 220–229). |
| Handshake | The server's SYN-ACK sets `saw_syn_ack` (lines 197–200). A later ACK from the initiator, without SYN, marks the attempt established and increments `completed_handshake_count` (lines 202–211). |
| Rejection | A RST from the target before establishment increments `rejected_attempt_count` once (lines 190–195). |

- **Retransmitted SYNs:** a SYN whose 5-tuple matches a still-pending attempt (not established and not rejected) is treated as a retry. It only updates `last_seen` and is not counted (lines 164–168).
- **Stale attempts:** pending attempts not seen for 120 s are dropped at window rollover (`flow_timeout_seconds`, lines 213–218; `config.yaml` `capture.flow_timeout_seconds: 120`).
- **Handshakes spanning two windows:** each event is counted in the window where its own packet arrives. The attempt is counted in the SYN's window, and the completion or rejection in the window of the completing ACK or RST. Attempt state persists across windows. See `docs/TECHNICAL_OVERVIEW.md` lines 154–158 and the per-packet counters at lines 177, 194 and 211.
- **Window alignment and empty windows:**
  - Windows are aligned to Unix-epoch multiples of 10 s and are half-open `[start, end)` (lines 58 and 97).
  - Every elapsed window is emitted, including all-zero windows with no packets (lines 101–108).
  - Packets must arrive in nondecreasing timestamp order (lines 93–94). That is why PCAPs are sorted first.
- **Partial edge windows:** the extractor emits the final partial window (lines 114–124). Labeling then drops any window that is not fully inside the observed capture interval (`features/labels.py` lines 85–87, counted as `partial_edge_windows_dropped`). It also rejects a capture whose scan overlaps a dropped edge window (lines 93–95). Example: B calibration had "Two partial edge windows ... excluded" (`docs/B_VM_CALIBRATION_001.md` lines 10–11).

### A7. Environment

**Analysis host** (where every result in `experiments/results/` was computed; checked now):
- macOS 26.6.2 (build 25G83), arm64, Apple M5 Max, 18 CPUs, 36 GB RAM (`hw.memsize` 38654705664).
- Python 3.14.7, numpy 2.5.4, scikit-learn 1.9.1, scipy 1.18.1, scapy 2.8.0, PyYAML 6.0.3, joblib 1.6.0, pytest 9.1.1 (`../.venv/bin/python -m pip list`).
- The Python, numpy and sklearn versions match those recorded in the primary results (`experiments/results/fresh-b-replication-001/evaluation-001/00pct-baseline.json` lines 318–321).
- Allowed version ranges: `requirements.txt` (PyYAML ≥6,<7; scapy ≥2.5,<3; numpy ≥1.26,<3; scikit-learn ≥1.5,<2; joblib ≥1.4,<2).

**Capture VM:**
- Ubuntu Linux on the Mac under UTM (README.md lines 66 and 162–164). The topology uses Linux network namespaces (`network/setup.sh`). Captures ran as user `thomas` under `/home/thomas/markov-nids` (paths in `data/b-fresh-evaluation-001/scan-1.log`).
- Tools: Nmap 7.98 (scan stdout in `data/*/scan-*.json`). tcpdump records "link-type EN10MB ... snapshot length 262144", and the capture log shows 0 packets dropped by the kernel (`data/b-fresh-evaluation-001/capture.log` lines 1–4).
- **UNKNOWN:** the Ubuntu version, the VM's CPU and RAM allocation, the tcpdump and libpcap versions, and the VM-side Python version.

**Runtimes:**

| Step | Runtime | Source |
|---|---|---|
| Nmap scan, one episode | about 24 s | `scan-*.json` stdout |
| Capture session, 600-s generation, start to end including drain | b-fresh-evaluation-001: 972 s; a-vm-training-001: 963 s | `session-status.json` `capture_ready_timestamp` / `end_timestamp`; `docs/A_VM_TRAINING_001.md` line 24 ("Across 963.33 seconds") |
| Capture session, adaptation (2,100-s generation) | b-balanced-adaptation-002: 2,476 s | `session-status.json` timestamps |
| Feature extraction | UNKNOWN (not recorded) | — |
| Training | UNKNOWN (not recorded) | — |
| Evaluation | UNKNOWN (not recorded) | — |

**Tests:** run now with `PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -m pytest -q`: **120 passed, 0 failed, in 12.8 s** (wall time 13.0 s).

### A8. Live or real-time detection

**There is no live detection mode.** No code path scores the Markov feature or runs the MLP on live traffic.

- **Live feature streaming exists:**
  - `traffic/capture_live.py` (entry point, `main` at line 13) uses Scapy `sniff`, with optional `PcapWriter` output (`traffic/packet_capture.py` lines 8–9 and 29–48).
  - It feeds packets to the same `TCPWindowFeatureExtractor` and prints each window's 4 counts as it completes.
  - Description: `docs/TECHNICAL_OVERVIEW.md` lines 51–55.
- **How to run it,** from `docs/TECHNICAL_OVERVIEW.md` lines 169–170 and README.md line 192:

  ```
  sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live
  sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live --write-pcap data/captures/network_b/live.pcap
  ```

- **It produces counts only:** `docs/TECHNICAL_OVERVIEW.md` lines 174–176 says "Neither command performs Markov scoring or ML prediction."
- **Caveats:**
  - Nothing in `experiments/`, `models/` or `markov/` imports `capture_live` or `packet_capture`.
  - It reads `capture.interface` from `config.yaml` (line 49, `uplink0`, the older Mac-uplink path). The VM datasets were captured by tcpdump on `client0` instead.

---

## Section B: CSV exports

All CSVs are in `report-inputs/`. Paths are relative to `markov-nids/`. Every row has a `source` column.

How these were made:
- One read-only script produced them (kept outside the repo, in the session scratchpad). It wrote nothing anywhere else.
- No model was retrained. B8 loads the saved direct H = 1 models only to call `predict_proba`.

Conventions used in every metrics CSV (B1–B3):
- **Recomputed and checked.** Precision, recall and F1 were recomputed from TP/FP/TN/FN. Every per-capture row was checked against the recorded value, to within 1e-9 for B1 and B3, and against the summaries for B2.
- **0/0 is set to 0.** This affects the collapsed exploratory runs, where precision is 0 when a model predicts no scans.
- **`capture` column.** Values 1, 2 and 3 are `b-fresh-evaluation-001`, `-002` and `-003`.
- **Pooled rows.** These sum TP/FP/TN/FN over the 3 captures (275 windows, 49 positive) and recompute the metrics.
- **`learning_rate_multiplier`** is relative to the original learning rate of 0.01. The protocol value is 0.1, which gives a learning rate of 0.001.

### B1 `direct_metrics.csv` (120 data rows)

- **Source:** `experiments/results/shared-calibration-direct-h1-exploratory-001/metrics.csv`. This is the direct per-network calibration run with H = 1.
- **Sampling:** balanced, non-contiguous.
- **Grid:** multipliers 0.1, 1.0 and 10.0 × fractions 0/1/5/10/25% × 2 variants × (3 captures + pooled).
- **Status:** exploratory.
- **Check:** `experiments/results/shared-calibration-direct-exploratory-001/metrics.csv` (0.1× only) is identical to the 0.1× rows here. All 30 per-capture rows match on TP/FP/TN/FN.
- **Not included:** the contiguous-sampling variant (`shared-calibration-direct-contiguous-exploratory-001`) is not in this file.

### B2 `afixed_metrics.csv` (120 data rows)

| `status` | Run | Multiplier (learning rate) | Source |
|---|---|---|---|
| primary | Primary run | 0.1 (0.001) | `experiments/results/fresh-b-replication-001/metrics.csv` |
| exploratory | Higher-rate 001 | 1.0 (0.01) | `experiments/results/higher-rate-exploratory-001/evaluation-00{1,2,3}/summary.json` (`results[].models[].confusion`) |
| exploratory | Higher-rate 002 | 10.0 (0.1) | `experiments/results/higher-rate-exploratory-002/evaluation-00{1,2,3}/summary.json` |

- Higher-rate 001 has no top-level `metrics.csv`, which is why its rows come from the summaries.
- The multipliers were read from `fine_tuning_learning_rate_multiplier` in each summary.
- The higher-rate 002 summary values were cross-checked against `experiments/results/higher-rate-exploratory-002/metrics.csv`. All match.
- **Sampling:** balanced, non-contiguous, in all three runs.
- **Check:** the primary pooled rows at 0% reproduce `docs/FINAL_REPORT.md` §4: baseline 26/2/224/23 (F1 0.675) and enhanced 38/4/222/11 (F1 0.835).

### B3 `history_sweep.csv` (168 data rows)

**Setup:** 0% adaptation only, both variants, 3 captures + pooled.

**A-fixed scaling** (`scaling=A_fixed_standard_scaler`):

| H | Source |
|---|---|
| 1 | `experiments/results/fresh-b-replication-001/metrics.csv` (primary) |
| 2–10 | `experiments/results/markov-rolling-sum-{H}w-exploratory-001/metrics.csv` |
| 60 | `experiments/results/markov-rolling-sum-10min-exploratory-001/metrics.csv` |

The paths are listed in `docs/MARKOV_HISTORY_SWEEP_EXPLORATORY_001.md` lines 159–164.

**Direct scaling** (`scaling=direct_calibration`):
- H = 1–10, from `experiments/results/shared-calibration-direct-h{H}-exploratory-001/metrics.csv` (multiplier 0.1, fraction 0).
- H = 60 was not run under direct scaling. Those rows are absent, not UNKNOWN.

**`raw_score_roc_auc`** is the ROC AUC of the raw `markov_abnormality` column against `IS_SCAN`, computed per capture with sklearn's `roc_auc_score`.
- **Data:** the augmented evaluation CSVs.
  - H = 1: `experiments/results/fresh-b-replication-001/b-fresh-evaluation-00N-augmented.csv`.
  - H > 1: `experiments/results/markov-rolling-sum-{H}w-exploratory-001/b-fresh-evaluation-00N-augmented.csv`, and `-10min-` for H = 60.
- The direct-scaling plans read the same augmented files (`b_augmented_dir` in `experiments/plans/shared-calibration-direct-h{H}-001/plan.json`).
- **The AUC is identical for both scaling schemes.** It depends only on the raw score and labels, and direct scaling passes the Markov column through unscaled. The A-fixed scaler is a monotone affine map, which doesn't change AUC either.
- **Cross-check:** every one of the 33 values (11 H × 3 captures) equals the `auc` recorded in the run's `dilution.csv`, to within 1e-9.
  - H > 1 is checked against `feature=rolling_sum` in that run's file.
  - H = 1 is checked against `feature=latest_transition` in `experiments/results/markov-rolling-sum-2w-exploratory-001/dilution.csv`.
- Pooled rows say `n/a (per capture only)`.

### B4 `partitions.csv` (18 data rows)

Each row gives windows, scan windows, scan episodes and seed for one capture, and labels it current or superseded.

**Fields for the current VM captures:**
- **Counts** come from the label manifest actually used:
  - `data/<run>/finalized/dataset.json` for the calibration captures.
  - `data/<run>/finalized/packet-dataset.json` for the B adaptation and evaluation captures.
  - `experiments/results/a-training-repair-001/a-training-packet-labels.json` for A training.
- **Seed and `generation_duration_seconds`** come from `data/<run>/session-status.json`.
- **`capture_span_seconds`** is `capture_end − capture_start` in `data/<run>/finalized/capture-session.json`.
- **Episodes** is the length of `scan_metadata`.

**Current captures:**

| Run | Seed | Windows | Scan windows | Episodes |
|---|---:|---:|---:|---:|
| a-vm-calibration-001 | 3001 | 78 | 0 | 0 |
| a-vm-training-001 | 3101 | 94 | 15 | 5 |
| b-vm-calibration-001 | 4001 | 102 | 0 | 0 |
| b-balanced-adaptation-002 | 7101 | 246 | 105 | 35 |
| b-fresh-evaluation-001 | 7201 | 95 | 15 | 5 |
| b-fresh-evaluation-002 | 7202 | 86 | 15 | 5 |
| b-fresh-evaluation-003 | 7203 | 94 | 19 | 5 |

**Superseded rows:**
- **Midterm VM pilot:**
  - `b-vm-adaptation-001` (seed 4101) and `b-vm-evaluation-001` (seed 4201).
  - With the original process-overlap labels they have 20 scan windows each.
  - The packet-SYN relabels in `data/processed/*-packet-labels.json` have 15 each, matching the midterm slide.
- **Pre-VM pilots:** these come from `data/processed/*.json` manifests. Derived files (`-enhanced`, `-augmented`, summaries and audits) were excluded.

**UNKNOWN values:**
- The pre-VM pilots have no `session-status.json`, so their seed, generation duration and capture span are UNKNOWN. Some episode counts are also UNKNOWN where `scan_metadata` isn't a list.
- **Calibration label policy:** the calibration captures' `label_policy` text is copied verbatim from their manifest ("half-open scan interval overlap"). It doesn't matter, because they contain no scans.

### B5 `profiles.csv` (49 data rows)

**Sources:**
- **Reference values:** `data/reference/parameterization.json`, `networks.<net>.reference_controls`. Raw dataset rates are from `data/reference/<net>/profile.json` (`aggregate_connection_rate_per_second`).
- **Effective values:** the frozen collection config `experiments/plans/fresh-b-replication-001/config.yaml` (`traffic.profiles.<net>` and `network.*_ports`).
- **Recorded effective rate:** `effective_expected_attempts_per_second` comes from `data/reference/parameterization.json`.

**Overrides:**
- Network B's overrides (rate 1.0/s, state probabilities 0.25/0.5/0.25, multipliers 0.2/1.0/1.8) are visible as reference ≠ effective. They're declared in `config.yaml` under `reference.generator_overrides`.
- Network A has no overrides.

### B6 `scaling_stats.csv` (19 data rows)

**Direct calibration:**
- **Values:** mean, raw SD and used SD (floor 1.0) for each count and each network, from `experiments/results/shared-calibration-direct-exploratory-001/summary.json` (`count_scaling`).
- **Calibration captures:** `a-vm-calibration-001` and `b-vm-calibration-001`.
- **Markov column:** recorded as "not scaled (enters raw)". The internal scaler is an `IdentityScaler` (`models/calibration_scaling.py`).

**A-fixed:**
- **Values:** `StandardScaler.mean_` and `scale_` from `experiments/results/a-training-repair-001/a-repaired-{baseline,enhanced}.joblib`. The enhanced row includes the Markov column.
- **SD definition:** population SD (ddof = 0).
- **Fit data:** `n_samples_seen_` = 94 for both models, the 94 A training windows.

### B7 `markov_examples.csv` (5 data rows)

**Data:**
- **Transitions:** five consecutive real transitions from `b-fresh-evaluation-001`, rows 11–15 of `experiments/results/fresh-b-replication-001/b-fresh-evaluation-001-augmented.csv`. They cover two ordinary benign steps, the scan start (row 13), and two scan-continuation steps.
- **Transition counts:** `transition_counts` in `models/artifacts/b-vm-markov-001.json` (alpha = 1).
- **State encoding:** `features.state_encoder.discretize_value` and `encode_state`.

**Formula:** P = (n + α) / (row total + 81α), and score = −ln P. All five scores match the recorded `markov_abnormality` to within 1e-9.

**Row 15:** the previous state (2,2,2,2), code 80, never occurred in B calibration (row total 0). Its P is therefore 1/81, giving a score of ln 81 ≈ 4.394.

### B8 `example_windows.csv` (2 data rows)

**Windows chosen** (both from `b-fresh-evaluation-001`):
- **Benign:** row 55, chosen because both models are correct there.
- **Scan:** row 3. It is the first of the scan windows caught by the enhanced model but missed by the baseline (rows 3, 27, 37, 39, 49), under direct scaling with H = 1 at 0%.

**Columns:**
- **Inputs:** raw counts, the raw Markov score, and the direct z-scores for the four counts. The z-scores use B's calibration mean and used SD from B6.
- **Direct-scaling outputs:** the H = 1 models' probability and prediction.
  - **Models:** `experiments/results/shared-calibration-direct-h1-exploratory-001/a-calibration-scaled-{baseline,enhanced}.joblib`.
  - **Check:** recomputed for all 95 windows and matched exactly against the saved `evaluation-001-{baseline,enhanced}-predictions.csv`.
- **A-fixed outputs:** probability and prediction from `experiments/results/fresh-b-replication-001/evaluation-001/00pct-{baseline,enhanced}-predictions.csv`. The label column was checked against the data.

**Results on the scan window (row 3):**

| Scaling | Baseline probability | Enhanced probability |
|---|---:|---:|
| Direct | 0.189 | 0.940 |
| A-fixed | 0.257 | 0.603 |

### Discrepancies

None found. Every recomputed value matched its recorded counterpart.

---

## Sections C and D: analyses and ablations

All of C uses saved predictions only. D is **exploratory**: it was run after the B evaluation captures had already been inspected, it is one seed, and it must not be used to select settings. No file under `experiments/results/`, `models/artifacts/`, `data/` or `docs/` was modified. The D script checked the hashes of the frozen inputs it read, before and after the run (`report-inputs/ablations/d_run_summary.json`, `frozen_hashes_unchanged: true`).

Scripts (not part of the repo) are in `/private/tmp/claude-501/-Users-thomaschoo-Downloads-COMP-631/e029646f-31ed-490a-b816-e658f15f03bf/scratchpad/c_analyses.py` and `d_ablations.py`.

### Sources and checks

- **Direct run at 0%:** `experiments/results/shared-calibration-direct-h1-exploratory-001/evaluation-00{1,2,3}-{baseline,enhanced}-predictions.csv`. These are the protocol 0.1× rows; 0% is identical for every multiplier.
- **A-fixed run at 0%:** `experiments/results/fresh-b-replication-001/evaluation-00{1,2,3}/00pct-{baseline,enhanced}-predictions.csv`. The per-window predictions were saved, so no model had to be reloaded for C.
- **Row order:** each predictions file has the same number of rows as `experiments/results/fresh-b-replication-001/b-fresh-evaluation-00N-augmented.csv` (95/86/94), and its `IS_SCAN` column matches row for row.
- **Confusion counts:** recomputing TP/FP/TN/FN from the per-window predictions reproduces `metrics.csv` at fraction 0 for all 12 run × capture × variant cells.
- **Episodes:** episode *e* of capture *N* is the set of windows that contain at least one packet-attributed scan SYN of scan *e*. The SYN timestamps come from `data/b-fresh-evaluation-00N/finalized/packet-dataset-packet-audit.json` (`scans[e].flows[].timestamp`, 24 SYNs per scan). The scan process start comes from `data/b-fresh-evaluation-00N/scan-*.json` (`start_timestamp`), matched by `scan_id`. The union of episode windows equals exactly the set of `IS_SCAN = 1` windows in every capture (asserted). Each episode spans 3 or 4 windows.
- **Delay definition:** delay = `window_end` of the first flagged window in the episode − the timestamp of the episode's first scan SYN. This is the earliest time a window-level detector could raise an alarm. It is about 10 s when the first window is flagged and the scan started near that window's start; values under 10 s mean the scan started partway through the window. Both scan process start and first SYN are in `c1_episodes.csv`.

### C1. Episode-level detection (`c1_episodes.csv`)

| Run | Model | Episodes detected (≥1 window flagged) | Per capture | First flag on window 1 / 2 | Delay, mean (median, min–max) |
|---|---|---|---|---|---|
| Direct | Baseline | 15 / 15 | 5 / 5 / 5 | 6 / 9 | 10.68 s (10.08, 9.71–12.33) |
| Direct | Enhanced | 15 / 15 | 5 / 5 / 5 | 8 / 7 | 9.35 s (9.99, 2.01–12.33) |
| A-fixed | Baseline | 15 / 15 | 5 / 5 / 5 | 6 / 9 | 10.68 s (10.08, 9.71–12.33) |
| A-fixed | Enhanced | 15 / 15 | 5 / 5 / 5 | 7 / 8 | 10.02 s (10.01, 2.10–12.33) |

- **Every episode is detected by every model.** The Markov feature's gain is entirely within-episode coverage (more windows of each episode flagged), not more episodes found.
- No model ever first flagged an episode later than its second window.
- The direct and A-fixed baselines have identical episode flags.
- The per-window flag strings for each episode (for example `0111`) are in the `baseline_flags` and `enhanced_flags` columns.

### C2. Position of enhanced-only detections (`c2_enhanced_only_position.csv`)

| Run | Enhanced-only scan windows | First | Middle | Last | Only (1-window episode) |
|---|---|---|---|---|---|
| Direct | 15 | 2 | 0 | 13 | 0 |
| A-fixed | 12 | 1 | 0 | 11 | 0 |

Most extra catches are the **last** window of an episode, the tail where the scan's last few probes fall into a mostly benign window. Each row lists the window's counts and Markov score.

### C3. Paired disagreements and McNemar (`c3_disagreements.csv`)

Disagreements are counted over all windows. b = enhanced correct and baseline wrong; c = baseline correct and enhanced wrong.

| Run | Capture 1 (b / c) | Capture 2 | Capture 3 | Pooled b / c | Exact McNemar p (two-sided, pooled) |
|---|---|---|---|---|---|
| Direct | 5 / 5 | 5 / 0 | 5 / 3 | 15 / 8 | **0.210** |
| A-fixed | 5 / 0 | 3 / 2 | 4 / 0 | 12 / 2 | **0.0129** |

- Every b is a scan window the enhanced model caught. Every c is a benign window where the enhanced model raised a false alarm.
- The p-value is the exact binomial test on b vs c. `math.comb` and `scipy.stats.binomtest` agree.
- **Caveat:** windows within an episode, and adjacent windows generally, are correlated, so McNemar's independence assumption does not hold. Treat these p-values as descriptive.

### C4. Feature identity of baseline misses (`c4_feature_identity.csv`)

For each scan window the baseline missed, its 4-count vector (attempts, ports, handshakes, rejects) was compared with the benign windows in the same capture and with all 102 windows of `data/b-vm-calibration-001/finalized/` (the CSV named in `dataset.json`).

| Run | Baseline-missed scan windows | Identical to a benign window, same capture | Identical to a B calibration window | Either | Also missed by enhanced |
|---|---|---|---|---|---|
| Direct | 24 | 4 | 5 | 6 | 9 |
| A-fixed | 23 | 4 | 5 | 6 | 11 |

So 6 of the baseline's misses are literally indistinguishable from real benign windows on the four counts alone. No 4-count model can separate them; only context, such as the Markov transition, can. The remaining misses (18 and 17) have count vectors not seen in benign traffic, but the baseline still scored them below 0.5. The missed vectors are listed per capture.

### C5. Within-network reference (A validation folds)

- **A-fixed scaling: exists.** `experiments/results/a-training-repair-001/summary.json` → `epoch_validation`, documented in `docs/A_TRAINING_REPAIR_001.md` lines 44–66. It uses five blocked A folds, each with 12 consecutive windows containing one scan episode, a one-window margin, and a StandardScaler fit per fold. At the selected 2000 epochs, mean blocked validation F1 is **0.773 for the baseline and 0.760 for the enhanced model**. At 50 epochs it was 0.420 and 0.740. These folds are internal blocks of one previously used A training capture, not an independent test.
- **Direct (calibration) scaling: UNKNOWN.** No A validation-fold results under direct scaling are recorded in `experiments/results/` or `docs/`.

### D. Exploratory ablations (`d_ablations.csv`, `d_markov_score_summary.csv`, `report-inputs/ablations/`)

#### Common settings

- Direct calibration scaling: z = (x − benign calibration mean) / max(sd, 1), with A statistics for A rows and B statistics for B rows. There is no internal StandardScaler.
- Classifier settings from `experiments/plans/shared-calibration-direct-001/config.yaml`: 32/16 ReLU, SGD with constant learning rate 0.01, batch 32, α = 0.0001, 2000 epochs, seed 631, threshold 0.5.
- The reference rows (`reference_direct_h1`) come from `experiments/results/shared-calibration-direct-h1-exploratory-001/metrics.csv` at multiplier 0.1.
- `mean` rows give the mean of the per-capture precision, recall and F1, and the pooled TP/FP/TN/FN.
- Runtimes: D1 1.2 s, D2 under 0.1 s, D3 14 s.

#### D1. Baseline plus the previous window's 4 counts (8 inputs)

- Inputs are the current and previous window counts, both z-scored with the network's calibration statistics.
- For the first window of each capture, the "previous" counts are its own counts. No transitions cross captures.
- A training rows were checked to be a single run in consecutive 10-s order.
- The model is saved in `ablations/d1-previous-window-baseline-exploratory/model.joblib`.

| Model | Capture 1 | Capture 2 | Capture 3 | Mean F1 | Pooled TP / FP |
|---|---|---|---|---|---|
| Baseline (4 counts), reference | 0.500 | 0.800 | 0.690 | 0.663 | 25 / 0 |
| Enhanced (4 counts + Markov), reference | 0.667 | 1.000 | 0.811 | 0.826 | 40 / 8 |
| **D1: 4 counts + previous 4 counts** | **0.800** | **0.929** | **0.813** | **0.847** | **36 / 0** |

Giving the baseline the raw previous-window counts recovered all of the Markov gain in this run (0.847 vs 0.826), with zero false positives. This suggests much of the Markov feature's benefit comes from temporal context, the previous window, rather than from benign-calibrated probabilities as such. It is one seed and exploratory, and it should be reported as such.

#### D2. Enhanced model with B scored by A's Markov model

- This reuses the saved direct enhanced model (`a-calibration-scaled-enhanced.joblib`) with prediction only, no retraining.
- B evaluation windows were rescored with `models/artifacts/a-vm-markov-001.json` instead of B's model.
- Rescoring with B's model reproduced the saved Markov column, and the saved model reproduced the saved predictions (both checked).

| Markov model used for B | Capture 1 | Capture 2 | Capture 3 | Mean F1 | Pooled TP / FP |
|---|---|---|---|---|---|
| B's own (reference) | 0.667 | 1.000 | 0.811 | 0.826 | 40 / 8 |
| **A's (mismatched)** | **0.417** | **0.786** | **0.667** | **0.623** | **26 / 7** |

With the wrong network's Markov model, the enhanced model falls below even the 4-count baseline (0.663). Network-specific calibration matters. Mean scores of scan / benign windows were 3.27–3.77 / 2.16–2.23 under A's model, against 3.94–4.50 / 1.85–2.00 under B's, so A's model separates the two less.

#### D3. Target-only control

- Fresh models were trained from scratch only on the B adaptation subsets, scaled with B calibration statistics, with all settings as above.
- The subsets are the same nested subsets the fine-tuning experiments used, under both samplings: `balanced` (scattered, seed 631) and `contiguous_balanced`. Sizes: 2 / 12 / 24 / 61 rows, with 1 / 6 / 12 / 30 scan windows.
- Models are saved in `ablations/d3-target-only-exploratory/`.

Mean F1 over the three captures:

| Fraction (rows) | Baseline, scattered | Enhanced, scattered | Baseline, contiguous | Enhanced, contiguous | Reference: A-trained enhanced, fine-tuned 0.1× |
|---|---|---|---|---|---|
| 1% (2) | 0.476 | 0.440 | 0.530 | 0.554 | 0.822 |
| 5% (12) | 0.324 | 0.253 | 0.671 | 0.765 | 0.833 |
| 10% (24) | 0.805 | 0.662 | 0.820 | 0.633 | 0.826 |
| 25% (61) | 0.822 | 0.591 | 0.828 | 0.490 | 0.840 |

- With 1–5% target data, models trained only on B are poor; they flag most windows (pooled FP 20–171).
- With 24–61 labeled B windows, a target-only **baseline** reaches 0.805–0.828. That is close to the A-trained enhanced model (0.826–0.840), which uses no labeled B data.
- Target-only **enhanced** models are worse than target-only baselines at 10–25%, and unstable. The raw Markov score is not standardized, and with few rows this likely hurts SGD, but that was not tested.
- These are single-seed results on small subsets.

### UNKNOWN

- **C5:** within-network A validation under direct scaling was never run or recorded.

---

## E. Other items a final report should mention

Paths are relative to `markov-nids/`. Dates come from a document's own text where it has one; otherwise
from its file modification time, marked "(mtime)". Commit history only covers 2026-10-02 to 2026-10-13
(7 commits, `git log --all`). Everything later is uncommitted working-tree changes, so git does not date it.

### 1. Timeline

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

### 2. Bugs and problems found and fixed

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

### 3. Superseded pilots and earlier results (do not cite as primary)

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

### 4. Exploratory analyses after the primary result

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

### 5. Deviations from the proposal worth stating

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

### 6. Limitations and future work already stated

- **Limitations:** `docs/FINAL_REPORT.md` lines 204–211. These cover one topology and scan profile, one training run and seed, three evaluation captures, and fine-tuning tested only narrowly.
- **Future work:** `docs/FINAL_REPORT.md` lines 219–226 (six items). Items 1–4 are not done. Item 5 (longer-window Markov scores) was partially explored afterwards; see section 4 above.
- **Not covered in FINAL_REPORT:** the direct calibration-scaling robustness check, the history sweeps and contiguous sampling. They exist only in the 1 December exploratory docs.

---

