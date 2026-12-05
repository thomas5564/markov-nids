# Lab scan metadata and window labels

The scan runner and labeler turn controlled lab captures into dataset manifests
accepted by the Markov pipeline and MLP training. They do not start packet
capture or benign clients automatically. No scan was executed during development;
runner tests mock the Nmap subprocess.

## Scan behavior

Install Nmap on the client and establish the existing route to the lab servers.
Run from `markov-nids` in the Python environment with requirements installed:

```sh
python -m traffic.run_experiment --network network_a --run-id a-training-001 --output data/processed/a-training-001-scan1.json
```

`bash traffic/scan_generator.sh` accepts the same arguments (`PYTHON` can select
the interpreter). Targets come exclusively from `network.server_addresses` and
must be private IPv4 addresses in the configured protected subnet. No arbitrary
target arguments are accepted. The runner uses TCP connect scanning (`-sT`),
no discovery/DNS, sequential port order, and one parallel probe. `scan` in
`config.yaml` specifies the shared port list, delay, retries, and timeout for
both profiles. Current settings scan ports 1–1024 plus 8080 with a 100 ms delay,
zero retries, and a 900-second timeout. These are initial lab experiment choices,
not values inferred from benign references; keep them fixed across A and B.
The network argument identifies the benign profile of the containing capture,
not necessarily the VM namespace prefix hosting the servers.

The metadata file is reserved before probes start. It records capture run ID,
unique scan ID, network, configuration hash, command, targets, process start/end
Unix timestamps, output, return code, and status. Timeout, interruption, missing
Nmap, or nonzero return code leave failure metadata. The labeler rejects failed
or running records; inspect failures rather than treating them as benign. Existing
metadata paths are rejected before launching a subprocess. A zero return code
records process success, not proof that packets reached the lab: check captures.

## Capture procedure

1. Choose a unique stable capture run ID and exactly one network/role. A supports
   `calibration` or `training`; B supports `calibration`, `adaptation`, or
   `evaluation`. Use new captures for each role.
2. Start gateway capture as documented in README. Run benign clients with the
   selected profile. For mixed captures, invoke the scan runner with the same
   run ID. Keep capture running before and after each scan with at least one
   complete 10-second window of padding. Calibration captures must be known
   benign and contain no scans.
3. Stop capture and extract raw window CSVs with `traffic.extract_pcap`. Record
   actual capture bounds, not the benign-generator duration: sessions may drain
   after generation stops. Only declare an interval covered by the extracted
   windows. The labeler will reject missing intervals instead of inventing
   unobserved idle windows. If capture includes long unobserved leading/trailing
   idle periods, use the observed interval or extend the capture extractor first.
4. Create a capture session descriptor, then label the windows. Capture, scan,
   and feature timestamps must share a synchronized Unix clock; when scanning
   on the Mac and capturing in Ubuntu, verify clock synchronization first.

Example `data/processed/a-training-001-session.json` (replace timestamps and hash
with actual capture values, and use real paths):

```json
{
  "network": "network_a",
  "role": "training",
  "run_id": "a-training-001",
  "controlled_lab_capture": true,
  "capture_start": 1800000000.0,
  "capture_end": 1800000500.0,
  "pcap": "../captures/network_a/a-training-001.pcap",
  "pcap_sha256": "REPLACE_WITH_ACTUAL_CAPTURE_SHA256",
  "benign_only": false,
  "scan_metadata": ["a-training-001-scan1.json"]
}
```

All session paths are relative to the session descriptor. For a benign capture,
use `benign_only: true` and `scan_metadata: []`. This is an explicit assertion
about controlled traffic, not a conclusion derived from absence of scan files.
List **every** scan that occurred; the tool cannot discover omitted metadata.
Session scan records must match its run ID, network, and the supplied config hash.
Retain the original config used for acquisition and supply it with `--config`
if the working config has changed. Do not relabel an evaluation capture as
training/calibration or reuse a capture under another ID; there is not yet a
global capture-partition registry enforcing identity across separate commands.

```sh
python -m features.labels --windows data/processed/a-training-001-windows.csv --session data/processed/a-training-001-session.json --output data/processed/a-training-001.json
```

## Label semantics and outputs

Windows and scan intervals are half-open. A window `[w_start, w_end)` is positive
if `w_start < scan_end` and `w_end > scan_start` for any recorded scan. A scan
ending exactly at a window start does not label that window; a scan starting at
its end does not label it either. Labels describe overlap with the scan process
interval, not packet attribution or feature thresholds. Startup overhead can
therefore conservatively label a window with no observed scan SYNs. Late replies
after the interval may appear in subsequent negative windows; inspect this
limitation when defining experiment padding or future labeling policy changes.

Input windows must be continuous, ordered, epoch-aligned 10-second intervals
with finite nonnegative integer counts. Partial edge windows are excluded and
the count is recorded. Scans overlapping excluded edges are rejected, requiring
additional capture padding. Preserve zero-count full windows. Empty datasets,
prelabeled inputs, mismatched capture hashes, duplicate scan IDs, incomplete
scans, or scans outside capture bounds are rejected.

Output is a new labeled CSV plus JSON manifest containing network, role, run ID,
CSV hash, source-window and PCAP hashes, session/scan metadata hashes, label
policy, edge exclusions, and positive-window count. It does not rewrite raw
captures or features. Hashes bind declared sources; they do not prove the CSV
was extracted from that PCAP or validate ground-truth traffic identity.

The resulting calibration manifest can feed `markov.train`; mixed manifests
can feed `markov.score`. MLP training additionally requires both classes. The
labeler does not force an artificial class balance into captures.

## Validation and remaining work

Tests cover half-open boundary labels, classifier/Markov dataset compatibility,
benign-only calibration, partial-edge exclusion, insufficient padding, metadata
mismatches, output preservation, fixed A/B scan commands, timeout metadata, and
external-target rejection. Run these without sending probes:

```sh
python -m pytest tests/test_labels.py tests/test_markov_pipeline.py -q
```

Remaining work includes real Linux lab validation, acquiring disjoint captures,
full experiment scheduling, capture-partition registration, fine-tuning and
held-out evaluation. Scan metadata records observed runtime, so durations may
vary despite fixed scan settings. No real detection result is claimed here.

The combined labeling, Markov, MLP, feature and state suite passed **56 tests**:

```sh
python -m pytest tests/test_labels.py tests/test_markov_pipeline.py tests/test_markov.py tests/test_mlp.py tests/test_features.py tests/test_states.py -q
```

The shell wrapper also passed `bash -n traffic/scan_generator.sh`. Live Nmap
execution and Linux capture validation remain to be performed in the testbed.
