# Lower-intensity lab scan: exploratory follow-up

Added an optional `low_intensity` profile after the broad-scan baseline and
Markov-enhanced MLP both achieved F1=1 on `b-evaluation-001`. This is an
exploratory attack-intensity diagnostic motivated by that observed result, not
a preregistered result for the original benign-distribution-shift experiment.
Original captures, model artifacts and results remain unchanged.

| Setting | Broad baseline (default) | Low intensity (optional) |
|---|---|---|
| TCP ports per target | 1–1024 plus 8080 (1,025 ports) | 21–25, 80, 443, 8080 (8 ports) |
| Configured inter-probe delay | 100 ms | 3,000 ms |
| Targets | Three configured lab servers | Same three servers |
| Intended port attempts | 3,075 | 24 |
| Scan type | TCP connect | TCP connect |
| Retries | 0 | 0 |
| Subprocess timeout | 900 s | 300 s |

The smaller port set and longer per-target spacing reduce the obvious count
spikes without modifying packet identities or concealing scanner provenance.
Nmap controls actual scheduling: per-target delay is not a global aggregate rate,
and the existing parallelism option may be ignored with scan-delay. Process
metadata and capture measurements establish actual duration and window overlap.
The runner still accepts only configured private protected-subnet server targets.
No packets were sent during implementation; tests mock Nmap.

Settings are in `scan_profiles.low_intensity` in `config.yaml`. Use
`--scan-profile low_intensity`; omitting it preserves the broad scan command.
Metadata now identifies the selected profile and effective settings. Scanning
prints a flushed startup message. All acquisition processes should use the same
updated config snapshot, even though benign traffic settings did not change.

## First diagnostic collection

Use a new B evaluation run; keep benign profile, models, scalers and thresholds
fixed. In Ubuntu, from `~/markov-nids`:

```sh
sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live --write-pcap data/captures/network_b/b-lowintensity-evaluation-001.pcap
```

On the Mac, from `markov-nids` with the virtual environment active:

```sh
python -u -m traffic.run_clients --network network_b --duration-seconds 600 --seed 2202
```

After 30 seconds, in another Mac terminal:

```sh
python -m traffic.run_experiment --network network_b --run-id b-lowintensity-evaluation-001 --scan-profile low_intensity --output data/processed/b-lowintensity-evaluation-001-scan1.json
```

Keep capture running until both commands finish, then Ctrl+C in Ubuntu. Extract:

```sh
python3 -m traffic.extract_pcap data/captures/network_b/b-lowintensity-evaluation-001.pcap -o data/processed/b-lowintensity-evaluation-001-windows.csv
```

Transfer the CSV to the Mac's `markov-nids/data/` directory. Check timing,
complete capture padding and config/profile metadata before labeling. Score with
the unchanged `b-markov-calibration-002.json`, then evaluate both existing A MLPs
with their saved A scalers and thresholds. No retraining or outcome is claimed
until this new capture is available. Keep it reserved for evaluation.

## Interpretation and scope

The original A models were trained with broad scans. Evaluating those models on
lower-intensity B scans changes attack behavior as well as benign distribution.
Report this separately as a joint-shift diagnostic; it cannot isolate the
original research question, which requires identical attack behavior across A/B.
For a matched lower-intensity study, acquire separate A training and B evaluation
runs using this same profile, and retrain a new pair of A MLPs without overwriting
the broad-scan models. Use the same scan selection rules in both networks.

Only a few windows may overlap one small scan. Do not interpret one run as a
robust comparison or adjust ports/delays after each result until Markov wins.
Retain and report every predefined condition's outcome, including equal or worse
Markov performance. A higher Markov score is not guaranteed: coarse ternary states
and smoothing can limit its usefulness on sparse scans.

Validation: 16 labeling/runner tests passed, including unchanged broad defaults,
matching lower-intensity commands for A/B, timeout selection, profile metadata,
existing target restrictions and label/provenance checks. Live capture validation
and results remain pending.

## First imported capture: timing unresolved

`data/b-lowintensity-evaluation-001-windows.csv` contains 105 continuous windows.
Totals are 589 attempts, 574 handshakes and 15 rejections. Subtracting the benign
runner's 565 attempts, 559 successful sessions and six failures leaves exactly
24 attempts, 15 handshakes and nine rejections, consistent with the smaller scan.
This is aggregate consistency, not conclusive attribution of individual packets.

The scan record interval is `[1792557472.676167, 1792557496.737812)`, overlapping
three windows with no rejections and at most two distinct destination ports.
The nine-rejection/five-port window instead occurs at
`[1792557430, 1792557440)`, before that interval. Timing/record association is
unresolved; no detection F1, precision or recall was computed. Models, config,
source timestamps and labels were not changed in response to this capture.

Audit details and source hashes are in
`data/processed/b-lowintensity-evaluation-001-timing-audit.json`.
Obtain the original PCAP and acquisition clock evidence to investigate. Do not
infer a timestamp correction from the feature spike or optimize an offset against
model predictions. If independent evidence cannot resolve timing/association,
retain this capture as a diagnostic and recollect with verified clock alignment
or capture-side scan timing. Aggregate counts alone cannot validate time labels.

### Original PCAP inspected

The supplied `data/b-lowintensity-evaluation-001.pcap` contains 28,742 packets
with nondecreasing timestamps. Offline extraction reproduces all 105 imported
CSV rows exactly. PCAP SHA-256 is
`1e48d6fd8180e3b00794f0f4fe163298eb9d2f3728e89e4d15f946ef6724e7fd`.

SYNs to ports 21, 22, 24 and 8080 (unused by the benign B profile and its closed
port pool) identify three-target scan activity independently of feature spikes
or model predictions. First port-21 SYN is at `1792557425.968113`; final port-8080
SYN is at `1792557447.001436`. The three-target groups follow the configured
approximately three-second per-target spacing. This confirms scan-like activity
before the Mac metadata interval rather than a CSV extraction error.

See `data/processed/b-lowintensity-evaluation-001-pcap-audit.json` for packet
anchors and the source hash. No timestamps were shifted. A single clock offset
was not established and the benign generator's interval alignment remains
unverified. A future packet-grounded evaluation can use independently attributed
scan activity, but must declare its different ground-truth policy and acquisition
interval rather than silently reusing the process-time labels. Concurrent benign
80/443 connections cannot all be attributed to scanning just because they occur
between the anchors. No detection metrics were computed in this inspection.

## Exploratory inference on the imported capture

At the user's request, ran both fixed A-trained MLPs on 103 interior capture
windows (excluding the two potentially partial edge windows). Retained trailing
idle/drain windows because the generator-to-capture time offset is unresolved;
this selection differs from the previous generation-only evaluation.

Used packet-grounded scan anchors `[1792557425.968113, 1792557447.001437)`;
the last timestamp includes a one-microsecond extension to include the final SYN.
These anchors were determined from scan-exclusive ports before model inference,
not adjusted to improve scores. Three windows overlap this interval and 100 do
not. Packet-interval labels are exploratory and differ from process-time labels.

| Fixed A model | F1 | Precision | Recall | TP | FP | TN | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0 | 0 | 0 | 0 | 0 | 100 | 3 |
| Enhanced with B Markov scores | 0 | 0 | 0 | 0 | 0 | 100 | 3 |

Both predicted every window benign. Precision is reported as zero by the metric
function's zero-division convention because neither model predicted a positive.
Scores used the unchanged B calibration model, first-window `log(81)` policy,
unchanged A feature scalers and the saved threshold 0.5. No fitting or tuning was
performed; scaler arrays, classifier weights and saved artifact hashes were
checked unchanged.

Saved metrics/provenance in
`evaluation/results/b-lowintensity-evaluation-001-exploratory.json` and per-window
features, labels, probabilities and predictions in its corresponding
`-exploratory-predictions.csv`. This is one scan with three correlated positive
windows, an attack shift from broad-scan training, and unresolved process-clock
alignment. It shows both fixed models missing this packet-anchored event; it does
not establish general low-intensity performance or a Markov improvement.

## New A low-intensity model pair on the same B diagnostic

The separately trained A low-intensity baseline detects 0/3 scan windows in B;
the enhanced model detects 1/3 with no false positives (F1 0.0 versus 0.5).
Both models and A scalers were fixed. This reused-capture exploratory comparison
is documented in [MATCHED_LOWINTENSITY_EXPLORATORY.md](MATCHED_LOWINTENSITY_EXPLORATORY.md),
with per-window predictions and the limits of a one-scan result. It is not a
fresh holdout demonstration of a general Markov advantage.
