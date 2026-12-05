# B adaptation collection 001: provisional packet-grounded preparation

Both copied files are present. The PCAP has monotonically ordered packet times,
and offline extraction reproduces all 334 source CSV rows exactly. The source
PCAP and CSV were read only; files copied with sudo remain owned by root.

All four Mac scan metadata records report completed low-intensity scans with
return code zero and the expected run ID/config hash. The capture contains four
separate matching three-target sequences. Ports 21, 22, 24 and 8080 are absent
from the benign B generator and identify each sequence independently of model
scores. Each group has exactly one SYN for every target/anchor-port combination.
Groups are separated by more than 60 packet-time seconds. PCAP totals are
1,276 attempts, 1,228 handshakes and 48 rejections. Subtracting the benign runner
(1,180 attempts, 1,168 successful sessions, 12 failures) leaves 96 attempts,
60 handshakes and 36 rejections, consistent with four scans.

## Clock problem

The first scan process starts at Mac time `1792595895.040470`, while its first
exclusive-port SYN appears at packet time `1792566025.312921`. This difference
is about 8 hours 18 minutes. For subsequent scan groups, process-start-minus-first-
SYN differences are 29,847.679, 29,825.627 and 29,803.578 seconds: the discrepancy
changes by approximately 22 seconds between scans. These differences include
startup/network latency and are not independently measured clock offsets.

This is not evidence for one constant timestamp correction. Actual clock-rate
stability is unresolved, and nominal packet-time 10-second windows may differ
from ten seconds of wall time. Do not present this collection as a confirmatory
20-minute acquisition with verified timing. Check/synchronize clocks and verify
stability over a measured interval before further final-data acquisition.
No timestamp corrections or evaluation-label shifts were applied.

## Provisional dataset

Used packet-grounded first/last exclusive SYN intervals for each scan. Extended
each endpoint by one microsecond to include its last SYN. Excluded the first
packet-partial window and the long trailing drain/idle tail: selected full
windows from `1792565940` through `1792567230`, ending at the window containing
the last observed connection attempt. This packet-defined selection differs
from the earlier generation-time selection and is explicitly provisional.

The selected dataset has **129 windows: 116 benign and 13 scan-overlap**.
Verified the scaled B profile matches calibration except for its independent
seed. Augmented with the unchanged benign-only B Markov calibration model;
source rows and recomputed scores pass the existing augmentation verifier.
Every existing model artifact hash remains unchanged. No fine-tuning was run.

Artifacts:

- `data/processed/b-adaptation-001-pcap-audit.json`: packet anchors, clock evidence,
  PCAP/CSV hashes and grouping policy.
- `data/processed/b-adaptation-001.csv` and `.json`: labeled provisional adaptation.
- `data/processed/b-adaptation-001-enhanced.csv` and `.json`: Markov augmentation.
- `data/processed/b-adaptation-001-summary.json`: checks and predefined subsets.

## Predefined subset sizes

With seed 631 and the existing nested label-independent permutation:

| Adaptation fraction | Rows | Scan-labeled rows |
|---|---:|---:|
| 0% | 0 | 0 |
| 1% | 1 | 0 |
| 5% | 6 | 1 |
| 10% | 12 | 4 |
| 25% | 32 | 5 |

These counts were not changed to obtain desired outcomes. The 1% condition has
no positive example, which must be reported if used. This pool is small and its
13 positive windows represent four correlated scans, not 13 independent attacks.

Keep this run reserved for adaptation. Do not copy it into evaluation, including
its excluded tail. A fresh independent evaluation collection is still required
for the planned comparison. Any use of this timing-affected pool should be
reported as exploratory; the current generic few-shot runner does not automatically
reject the manifest's `provenance_status: provisional_clock_discrepancy` field.
