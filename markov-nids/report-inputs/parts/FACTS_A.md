# A. Confirm or correct

Paths are relative to `markov-nids/` unless they start with `~/` or `../`. "Proposal PDF" means
`~/Downloads/Markov Feature Augmentation for Cross-Network Evasive Port Scan Detection (3).pdf`, the latest
of the four written proposal PDFs in `~/Downloads` (file date 24 Nov). "Proposal deck" means
`~/Downloads/Markov_Port_Scan_Proposal.pptx` (23 Sep). Neither file is in the repository.

## A1. Nmap command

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

## A2. Recorded reasons for changes from the proposal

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

## A3. Which scaling the final docs treat as primary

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

## A4. Citations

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

## A5. Classifier implementation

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

## A6. Feature extraction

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

## A7. Environment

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

## A8. Live or real-time detection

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
