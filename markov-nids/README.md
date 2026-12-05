# Markov NIDS

A controlled testbed for comparing an MLP with and without a network-specific
Markov abnormality feature.

## Latest VM pilot results

**Fresh B replication (27 October 2026):** the fixed repaired A models were tested
on three new B evaluation captures. Baseline/enhanced F1 was **0.522/0.786**,
**0.800/0.867**, and **0.690/0.848**. All five balanced adaptation fractions were
evaluated using a separate 246-window pool; fine-tuning changed no predicted
labels. See [the fresh replication report](docs/FRESH_B_REPLICATION_001.md) for
precision, recall, provenance, and the additional false positives in capture 002.

The new [balanced adaptation protocol](docs/BALANCED_ADAPTATION.md) adds more
frequent adaptation scans and class-balanced fine-tuning subsets. It is opt-in
via `configs/balanced-finetuning.yaml`; prior results remain separate.

Read the [revised pilot report](docs/REVISED_PILOT_REPORT.md) for the current method,
corrected-label results, fine-tuning findings and limitations.

**Updated reanalysis:** repaired models on the existing B capture achieve F1
**0.800 baseline / 0.929 enhanced**, with packet-based labels and no fine-tuning
gain. See [VM_REANALYSIS_001.md](docs/VM_REANALYSIS_001.md). The original scores
below describe the earlier process-overlap target. Slides remain unchanged.

A subsequent [A-only training audit and repair](docs/A_TRAINING_REPAIR_001.md)
found five startup-only positive labels and undertraining. Revised A models are
saved separately; the B results below describe the original models only.

The first complete VM-only experiment has verified, separate A calibration/training
and B calibration/adaptation/evaluation captures. On 92 fresh B evaluation windows
(20 scan-positive), unadapted baseline F1 is **0.400** and enhanced F1 is **0.667**.
Both have precision 1.0; recall is 0.25 versus 0.50. Fine-tuning adds no improvement.
The 1% condition is skipped because it selects zero rows. This is one laboratory
pilot with five scan episodes, not an independently replicated generalization claim.

Read the [pilot report](docs/PILOT_REPORT.md) for the full method, results and conclusions.

See [VM_EVALUATION_001.md](docs/VM_EVALUATION_001.md) for all conditions, provenance,
limitations and reproducible evaluation commands. The
[F1 figure](evaluation/figures/vm-evaluation-001/f1-by-adaptation.pdf) and
[updated PowerPoint](presentation/output/markov-nids-vm-results-001.pptx) summarize it.
The current protocol runs both profiles inside Ubuntu and captures on gateway
`client0`. The Mac/uplink0 instructions below describe earlier pilot workflows.

See [docs/TECHNICAL_OVERVIEW.md](docs/TECHNICAL_OVERVIEW.md) for the module map,
current packet-to-feature flow, TCP tracking semantics, and remaining work.

## Virtual testbed

Run inside a Linux machine or VM with root access, `iproute2`, `iptables`,
Python 3, and `sysctl` (procps). macOS cannot run Linux network namespaces directly.
Install the system tools, then Python dependencies in the Python environment used by sudo:

```sh
sudo apt install -y iproute2 iptables procps tcpdump python3-yaml python3-scapy
python3 -m pip install -r requirements.txt
# Remove the earlier all-in-VM Network A testbed if it is still present.
sudo bash network/teardown.sh network_a
# Start the Network B servers that the Mac client will scan.
sudo bash network/setup.sh network_b
sudo bash network/verify.sh network_b
```

Network A's real client is the Mac on UTM Shared Network. Network B's gateway
and three target servers run in the Ubuntu VM. The VM also has a namespace client
for local smoke tests; it is not the Mac client. The VM's five namespaces use
the `mnids-b-` prefix: `client`, `gateway`, `server1`, `server2`, and `server3`.
Ubuntu's root namespace connects to Network B's gateway using a dedicated veth.
Only one profile can be Mac-routed at a time because both profiles use the same
protected subnet.

```text
client (10.63.0.2/24)
  eth0 --- veth --- client0 (10.63.0.1/24)
                    gateway (IPv4 forwarding enabled)
                    protected0 bridge (10.64.0.1/24)
                      | server1 --- veth --- server1 eth0 (10.64.0.11/24)
                      | server2 --- veth --- server2 eth0 (10.64.0.12/24)
                      | server3 --- veth --- server3 eth0 (10.64.0.13/24)
Ubuntu VM root namespace --- veth --- gateway uplink0
```

Clients and servers route through the gateway. Each server runs a persistent
raw TCP echo listener on every port listed under `network.server_ports` in
`config.yaml` (21, 22, 80, 443, and 8080 by default). These listeners accept TCP
connections but do not implement FTP, SSH, HTTP, or HTTPS application protocols.
Addresses, ports, and probe timeout are defined in `config.yaml`. The VM forwards traffic only from the configured Mac/UTM Shared
subnet (`network.mac_client_subnet`) to the protected subnet, with established
return traffic allowed. Setup detects the VM interface on that subnet. NAT is
not used, preserving the Mac source address in gateway packet captures.

Setup rebuilds the selected testbed, stopping its existing services and connections.
Repeated setup and teardown are supported. A failed setup removes its partial testbed.
Names beginning `mnids-a-` and `mnids-b-` above are reserved for these scripts;
teardown terminates all processes inside the selected testbed namespaces.
The scripts default to `network_b`, matching this Mac-to-VM setup. Pass
`network_a` explicitly only when you intentionally want the other simulated lab.

Verification checks namespace existence, interface addresses and administrative
state, routes, bridge membership, root/gateway forwarding, scoped firewall rules,
and TCP echo round trips from the client to each server. Verification produces
small TCP probes; it is not an experiment traffic generator.

### Network A Mac client reaching Network B servers

Run `setup.sh network_b` in Ubuntu. It prints a route command using the VM's
detected Shared Network address. Run it in a Mac terminal (the example assumes
the VM address is `192.168.64.5`):

```sh
sudo route -n add -net 10.64.0.0/24 192.168.64.5
```

Install Nmap on the Mac if needed, then scan only the lab servers. For example,
check the TCP echo service on each server:

```sh
brew install nmap
nmap -sT -Pn -p 21,22,80,443,8080 10.64.0.11-13
```

To generate actual TCP sessions from the Mac according to Network A's benign
event profile, run the following from the project directory on the Mac while
the Ubuntu Network B testbed is up and the Mac route is installed:

```sh
python3 -m traffic.run_clients --network network_a --duration-seconds 60
```

The driver chooses a configured server for each event, connects to the event's
destination port, and keeps the session open for its sampled duration. Logical
clients share the Mac's real source IP. Protocol names in events are descriptive;
the current server is a raw TCP echo service, not an HTTP/HTTPS/SSH/FTP server.
The traffic state (quiet, normal, or busy) is shared across clients and selected
reproducibly from the seed once per capture-aligned window. Per-profile rate
multipliers and active open-port pools in `config.yaml` are derived from both
reference captures. See [the mapping decisions](docs/REFERENCE_PARAMETERIZATION.md)
for scaling, port coverage, zero-rate quiet windows, and temporal limitations.
Network B now uses an explicitly documented scaled schedule (1 attempt/second
on average); original sparse B pilot captures remain separate from experiments.
`rejection_probability` is a seeded per-attempt probability: selected events
connect to `network.closed_server_ports`, which have no listener, producing
real refused TCP connections. The list is small and fixed; the runner does not
sweep ports. The final summary reports actual outcomes, seed, selected states,
and `IS_SCAN=0` because this runner generates benign traffic only. Capture on
the gateway's `uplink0` while the command runs to inspect the Mac-originated
packets; capture CSV feature counts remain packet-derived.
The CLI writes a JSON run-metadata sidecar under `traffic.metadata_directory`
(default `data/processed`), with `IS_SCAN`, the seed, window states, run interval,
profile controls, and connection outcomes. Each default sidecar gets a unique
filename; `--metadata-output` can specify another path.

Remove the temporary Mac route when done:

```sh
sudo route -n delete -net 10.64.0.0/24 192.168.64.5
```

To stop, remove the Mac route, then run `sudo bash network/teardown.sh network_b`
in Ubuntu. UTM Shared Network may not pass routed packets
through the guest; if the Mac scan fails despite successful internal verification,
try UTM Bridged mode and use the VM's bridged IP as the Mac route next hop. Do
not scan systems outside this isolated lab.

Capture internal-client traffic on `client0`. For Mac-routed scans, capture on
the gateway's `uplink0` interface instead (install `tcpdump` first):

```sh
sudo ip netns exec mnids-b-gateway tcpdump -i client0 -nn -s 0 -w data/captures/network_b/internal-client.pcap
sudo ip netns exec mnids-b-gateway tcpdump -i uplink0 -nn -s 0 -w data/captures/network_b/mac-client.pcap
```

Stop capture before teardown. Use `client0` for tests originating in the client
namespace and `uplink0` for scans originating on the Mac.

```sh
sudo bash network/teardown.sh network_b
```

### Packet capture and 10-second features

The capture interface and window duration are configured under `capture` in
`config.yaml` (default interface `uplink0`, window duration 10 seconds). The
live command must run inside the gateway namespace because that is where
`uplink0` exists. It prints CSV rows as windows complete and can optionally
write a raw PCAP at the same time:

```sh
cd ~/markov-nids
sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live --write-pcap data/captures/network_b/live.pcap
```

Stop it with Ctrl+C. To extract the same features later from a saved capture:

```sh
python3 -m traffic.extract_pcap data/captures/network_b/mac-scan.pcap -o data/processed/mac-scan-windows.csv
```

Both modes use the same TCP flow tracker. The CSV contains exactly one row per
observed or elapsed window, with `window_start`, `window_end`,
`connection_attempt_count`, `distinct_destination_port_count`,
`completed_handshake_count`, and `rejected_attempt_count`. Timestamps are Unix
seconds; windows are epoch-aligned half-open intervals `[start, end)`. Attempts
are counted at initial SYN, completed handshakes at the initiator's final ACK,
and rejections at a target-originated RST before establishment. Only initial
SYNs destined for the configured protected subnet are counted. Repeated initial
SYNs for a still-pending 5-tuple are treated as retransmissions. This stage only
extracts features; it does not score with Markov or run a classifier.

Install Scapy in the Python environment used for both commands (on Ubuntu, the
system package `python3-scapy` is also suitable for the sudo live command).

On Linux, validate lifecycle by running Network B setup twice, verification,
then Network B teardown twice. Runtime validation requires namespace privileges
(`CAP_SYS_ADMIN` and `CAP_NET_ADMIN`); ordinary containers may lack them.

## Neural-network training

`models.mlp.WindowMLP` provides baseline (four aggregate counts) and enhanced
(the same counts plus `markov_abnormality`) binary classifiers. Both use the
same hidden layers, constant-rate SGD, seed, batch size, regularization, epochs,
and decision threshold from `classifier` in `config.yaml`. Only input width
differs. These initial hyperparameters are provisional, not tuned results.
Scaling is fitted on Network A training rows only and saved with each model;
prediction never refits it. Training uses fixed epochs with no implicit data
split or early stopping.

Install the updated requirements in your Python environment. From `markov-nids`:

```sh
python3 -m pip install -r requirements.txt
python3 -m models.train --manifest data/processed/a-training.json --variant baseline --output models/artifacts/baseline.joblib
python3 -m models.train --manifest data/processed/a-training.json --variant enhanced --output models/artifacts/enhanced.joblib
```

These commands require labeled lab data; the reference `profile.windows.csv`
is not a labeled training dataset. The manifest below is an example contract,
not an existing experiment file. Paths are relative to the manifest:

```json
{
  "network": "network_a",
  "role": "training",
  "csv": "a-training.csv",
  "sha256": "REPLACE_WITH_CSV_SHA256",
  "run_ids": ["a-mixed-training-001"],
  "markov_calibration_manifest": "a-calibration.json"
}
```

CSV columns must include the four aggregate feature names from `AGENTS.md`,
`IS_SCAN` (0 or 1), and `run_id`. Enhanced training also requires a finite,
nonnegative `markov_abnormality` column computed with the Network A benign
calibration model. A single enhanced CSV can train both variants; baseline
ignores the extra feature. Count columns must contain nonnegative integers.
Training requires both classes. Window timestamps may remain as extra columns.

Enhanced training requires a separate calibration manifest with the same
contract, `network: network_a`, `role: calibration`, and a CSV with benign-only
labels. Hashes and run membership are verified; calibration and training must
have disjoint run IDs and different files. Run IDs must identify whole capture
runs consistently, not be renamed to bypass isolation. Enhanced manifests must now be generated by `python -m markov.score`: the
loader verifies source rows and recomputes scores from the recorded benign
calibration model. Capture-to-split integration remains pending. Do not use evaluation data to
choose these settings or compute calibration scores.

Each output contains the trained model, fixed scaler, and metadata. A readable
`.joblib.json` sidecar records settings, feature order, dataset/config hashes,
versions, class counts, epoch losses, and **training-only** diagnostic metrics.
Existing artifacts are not overwritten. Training diagnostics are not held-out
performance results. To predict in Python:

```python
import joblib
bundle = joblib.load("models/artifacts/baseline.joblib")
labels = bundle["model"].predict(window_feature_matrix)
probabilities = bundle["model"].predict_proba(window_feature_matrix)
```

Columns must follow `bundle["model"].features`. Load only trusted joblib files,
since deserialization can execute code. Exact numerical reproducibility is
expected within the same dependency/platform environment; versions are recorded.
Fine-tuning, held-out evaluation orchestration, and adaptation split management
remain pending. Their required settings are recorded in `classifier`.

Run synthetic mechanics checks (not research experiments):

```sh
python3 -m pytest tests/test_mlp.py
```

Reference-derived generator settings and reproducible provenance are documented
in [REFERENCE_PARAMETERIZATION.md](docs/REFERENCE_PARAMETERIZATION.md).

## Markov feature augmentation

CSV calibration and augmentation are implemented. See
[MARKOV_AUGMENTATION.md](docs/MARKOV_AUGMENTATION.md) for the manifest contract,
Network A/B commands, first-window policy, isolation checks, and the remaining
labeling/capture prerequisites. The first window of each capture uses `log(81)`;
no transitions cross capture boundaries. Real benign lab calibration data is
still required before these commands can produce experimental datasets.

## Scan metadata and labeling

The lab-only scan runner and half-open interval labeler are implemented. See
[SCAN_LABELING.md](docs/SCAN_LABELING.md) for fixed A/B scan settings, capture
session descriptors, commands, dataset provenance, and remaining collection
requirements. Calibration must use separate known-benign captures. No real
scans were executed during implementation.

The benign-client CLI prints flushed startup/alignment, generation and draining
messages to stderr, followed by progress every `traffic.status_interval_seconds`
(default 10). `finished_ok` counts completed successful sessions, not currently
open connections. Generation lasts `--duration-seconds`; final metadata and
summary appear after remaining sessions finish. Sampled durations can make
draining longer than the generation period.

## Current Network B collection settings

B uses one logical client at 1 attempt/second on average, with quiet/normal/busy
probabilities 25%/50%/25% and rate multipliers 0.2/1.0/1.8. CTU-derived ports,
duration mean and rejection rate are retained. These activity/rate choices are
explicit design overrides, not measured reference values. See
[REFERENCE_PARAMETERIZATION.md](docs/REFERENCE_PARAMETERIZATION.md).
The parameterizer preserves the override, and future runner metadata records
the effective profile and config hash. Existing A models remain fixed.

Stop the old sparse B pilot before starting a new capture. From Ubuntu's project
folder, capture to a fresh path:

```sh
sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live --write-pcap data/captures/network_b/b-calibration-002.pcap
```

Then run on the Mac with the updated config:

```sh
python -u -m traffic.run_clients --network network_b --duration-seconds 600 --seed 2102
```

Run no scans. Keep capture running until the final Mac summary, then Ctrl+C in
Ubuntu. Collecting 600 expected attempts is a starting point for coverage checks,
not a guarantee of sufficient calibration. Retain previous captures as pilots;
do not mix them with the scaled B datasets. Use the scaled profile consistently
for separate future B calibration, adaptation and evaluation captures.

Optional lower-intensity scan follow-up: `traffic.run_experiment` now accepts
`--scan-profile low_intensity` (8 ports/target, 3-second spacing). The default
broad scan is unchanged. See [LOW_INTENSITY_FOLLOWUP.md](docs/LOW_INTENSITY_FOLLOWUP.md)
for fresh capture commands and the distinction between a joint-shift diagnostic
and a matched A/B experiment. Earlier exploratory follow-up results are separate from the VM-only results linked above.

## Few-shot adaptation

Fine-tuning and the paired fraction runner are implemented. See
[FEWSHOT_FINETUNING.md](docs/FEWSHOT_FINETUNING.md) for split requirements,
0/1/5/10/25% sampling, fixed A scaling, five-epoch reduced-rate updates,
commands and outputs. The first VM-only adaptation and fresh evaluation are complete; see
[VM_EVALUATION_001.md](docs/VM_EVALUATION_001.md) for measured results.

## Automated collection inside Ubuntu

`traffic.collect_session` coordinates both benign/scanning traffic in the VM
client namespace and capture on gateway `client0`. It records session metadata,
checks clock drift, and creates PCAP-backed labeled datasets. See
[VM_COLLECTION.md](docs/VM_COLLECTION.md) for transfer, setup, dry-run and Linux
smoke-test commands. Use the same path for A/B; retain old Mac/uplink0 collections
as separate pilots. The first Linux collection cycle is complete and verified; see the VM pilot results above.
