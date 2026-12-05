# Single-VM automated collection

`traffic.collect_session` replaces manual coordination of Mac-generated traffic,
VM capture and scan timing for new collections. Both benign clients and scans
run in Ubuntu's `mnids-b-client`; capture uses the gateway's `client0`. A/B
identity selects the benign profile, not the namespace prefix. Both profiles
use the same topology and traffic path. This differs from older Mac/uplink0
pilot collections: keep results separate and collect new calibration data on
this path before treating new models as a matched study.

## Configuration and outputs

`collection` in config.yaml fixes a 600-second generation period and five scans
scheduled at 30, 150, 270, 390 and 510 seconds after benign-runner launch.
The runner may first wait up to one capture window for alignment. Every mixed
role uses the same low-intensity scan profile and schedule. Calibration sessions
omit all scans. Use independent run IDs and seeds for repeated complete captures;
never split one capture into different roles.

The collector requires root on Linux, iproute2, tcpdump, Nmap, chrony, and Python
requirements in the interpreter used by sudo. It checks chrony synchronization,
starts tcpdump and waits for its listening confirmation, starts benign traffic,
launches scheduled scans, waits for session drain, stops capture, extracts
windows and creates a PCAP-backed labeled dataset manifest. Processes have
separate process groups for cleanup. Errors produce failed session metadata and
logs; no dataset is accepted after a detected collection failure. Existing
output directories are rejected. A scan running into the next scheduled start
is an error rather than silently changing the schedule.

All traffic must stay inside this configured lab. The collector uses the existing
scan target validation and never adds arbitrary external targets.

The session directory contains a frozen config snapshot, PCAP, raw windows,
benign/scan metadata and logs, `capture-session.json`, labeled `dataset.csv` and
`dataset.json`, `clock.jsonl`, and `session-status.json`. Scan and benign process
commands use the snapshot so later working-config edits do not change the run.
The labeler uses the first/last observed packet timestamps as conservative
bounds; incomplete edge windows are excluded and scans require full-window
padding. Process-interval overlap is recorded as the label policy. Inspect packet
sequences to confirm reachability before final acquisition.

## Clock checks

Both capture and scan records now use Ubuntu's clock. That removes the need to
convert Mac timestamps. Absolute synchronization is checked with chrony before
collection, but same-clock timing alone is not enough: a slewing VM clock can
distort nominal 10-second windows. During capture, compare elapsed wall time with
Linux `CLOCK_MONOTONIC_RAW`, independent of normal NTP slewing. The maximum
permitted cumulative difference is 0.1 seconds. Samples are written every 0.5
seconds; a step/drift violation fails the session. Initial synchronization and
this tolerance are configurable in `collection`; don't relax tolerances just to
accept a problematic capture. Do not pause/suspend the VM or Mac during collection.

A passed short clock test is not a guarantee of stability throughout a capture.
The raw clock also depends on virtualization behavior: final verification still
requires Linux testing and checking recorded evidence, not assuming all timing
problems are solved.

## Get updated code onto Ubuntu

From the Mac workspace parent `COMP-631`, copy current code without replacing
large data, virtual environments or previously saved model/results directories:

```sh
rsync -av --exclude '.venv/' --exclude '__pycache__/' --exclude 'data/' --exclude 'models/artifacts/' --exclude 'evaluation/results/' --exclude 'experiments/results/' markov-nids/ thomas@192.168.64.5:~/markov-nids/
```

Use your existing working transfer method if macOS denies access. There is no
`--delete`; existing remote data is retained. In Ubuntu:

```sh
cd ~/markov-nids
sudo apt install iproute2 tcpdump nmap chrony python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sudo bash network/setup.sh network_b
sudo bash network/verify.sh network_b
```

Ensure other captures and traffic are stopped before rebuilding namespaces.
Do not run Mac traffic for these new VM-only sessions.

## Inspect a plan first

The dry run launches no processes, sends no traffic, and writes no session files:

```sh
.venv/bin/python -m traffic.collect_session --network network_a --role training --run-id a-vm-training-001 --seed 3101 --output data/collections/a-vm-training-001 --dry-run
```

After reviewing the plan, a Linux smoke collection uses the same command without
`--dry-run`, prefixed with `sudo`. Keep the first run a pilot until readiness,
cleanup, clock records and PCAP-backed labeling have been checked:

```sh
sudo .venv/bin/python -m traffic.collect_session --network network_a --role training --run-id a-vm-training-001 --seed 3101 --output data/collections/a-vm-training-001
```

For future benign calibration, use role `calibration`, a fresh ID/seed and the
appropriate network profile. For mixed B collections use `adaptation` or
`evaluation`, always with independent captures. The current labeler doesn't yet
support a dedicated A validation role: collection/split support must be extended
before an A-only validation study. This command is acquisition automation, not
a complete preregistered replication and validation schedule.

## Validation status

Nineteen existing label/runner and new collection tests passed locally. They
cover matching A/B paths and schedules, calibration without scans, invalid
roles/run IDs, and raw-clock drift/step rejection. Syntax, CLI plan generation,
and whitespace checks are also checked. The full live collector lifecycle has
not run on Linux in this workspace (the host is macOS); this remains necessary
before final collection. No fresh captures or models were generated here.

## Recovery from out-of-order capture records

A Linux smoke collection completed acquisition but failed strict CSV extraction
because the PCAP contained backward-ordered packet timestamps. Capture-order
inversions can occur without a large wall-clock step, so the drift check alone
does not guarantee PCAP record order. The strict feature extractor remains
unchanged; timestamps are never clamped to force acceptance.

`traffic.order_pcap` now performs a stable external merge sort of classic PCAP
records, preserving the global header, individual record bytes, timestamps and
original precision. Sorting uses bounded chunks and a bounded merge fan-in.
It supports the microsecond/nanosecond and little/big-endian classic PCAP variants
produced by tcpdump; PCAPNG and truncated records are explicitly rejected.
The original `capture.pcap` is retained and hashed. An ordering audit records
packet count, backward adjacent pairs, sorting policy, and both hashes.
`collection.sorting_chunk_packets` and `sorting_merge_fan_in` configure resource
bounds. Old frozen session configs use compatible defaults without being edited.

New collections finalize into `SESSION/finalized/`. The labeled manifest is at
`SESSION/finalized/dataset.json`, rather than the previously documented top-level
location. `session-status.json` records that path on success. Metadata links the
sorted PCAP to the original capture and acquisition clock log.

To recover an already captured session after updating code in Ubuntu:

```sh
cd ~/markov-nids
sudo .venv/bin/python -m traffic.finalize_session --session data/collections/a-vm-training-001
```

The finalizer never launches benign traffic, Nmap or capture. It requires recorded
capture completion and successful clock monitoring, validates the frozen config,
checks scan/benign metadata, sorts the existing PCAP, extracts windows, and labels
from the original same-clock scan metadata. It refuses a session that failed
before acquisition/clock checks finished. Recovery does not rewrite the failed
status record; it writes a separate `finalized/finalization.json` on success.
Existing result directories are not overwritten; if an earlier finalization
failed, inspect its files and use `--output PATH_TO_NEW_DIRECTORY` for a new attempt.
Keep failed files and original capture evidence rather than deleting them.

Twenty-five sorting, finalization, collection-plan and labeling tests passed.
Coverage includes byte-identical record preservation, stable timestamp ties,
nanosecond precision, both byte orders, multi-pass merging, and end-to-end
recovery without acquisition subprocesses. The actual Ubuntu capture still needs
to be finalized there; no claim is made that its recovery has already succeeded.
