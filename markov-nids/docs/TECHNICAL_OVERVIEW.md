# Markov NIDS Technical Overview

## Project purpose

The project evaluates whether a network-specific Markov abnormality feature
improves MLP port-scan detection across two traffic environments. Network A is
the Mac-side client environment; Network B's protected servers and gateway are
hosted in the Ubuntu VM. Packet capture, four-feature window extraction, state
encoding, Markov training/scoring helpers, seeded benign clients, and reference
capture statistics and baseline/enhanced MLP training are implemented.
Fine-tuning and the paired fraction experiment runner are implemented; full
acquisition orchestration and real adaptation collections remain pending. Network A/B
experiment identity is determined by the benign profile, not by the physical
Mac/VM location.

The project requirements are summarized in the repository-root `AGENTS.md`.
This document describes the current files and distinguishes working first-stage
code from scaffolding that remains to be implemented.

## Current packet-to-feature data path

```text
Mac client or another lab source
        |
        v
Ubuntu VM: Network B gateway namespace, interface uplink0
        |
        +--> traffic.packet_capture.capture_packets()
        |       optional raw PCAP output
        v
features.tcp_window_extractor.TCPWindowFeatureExtractor
        |
        +--> features.window_csv: six-column CSV rows
        |
        +--> traffic.capture_live: print rows as live windows complete
        +--> traffic.extract_pcap: write rows from a saved PCAP
```

Live and offline entry points both use the same extractor, so feature semantics
do not depend on which mode supplied the packets.

## Current modules

### Packet capture and feature extraction

- `traffic/packet_capture.py` — live Scapy interface capture. It optionally
  writes captured packets to PCAP and passes them to a callback. Its timestamp
  normalizer clamps backward timestamps to the previous value before both
  processing and writing, preventing one out-of-order live timestamp from
  stopping extraction; it warns when this adjustment occurs.
- `traffic/capture_live.py` — live/debug command-line entry point. It reads
  capture settings, invokes the capture adapter, feeds packets to the extractor,
  and prints CSV windows as they complete. Ctrl+C flushes the current partial
  window and closes capture.
- `traffic/extract_pcap.py` — offline command-line entry point. It streams
  packets from a PCAP/PCAPNG file into the same extractor and writes the same CSV
  schema as live mode.
- `traffic/capture_config.py` — reads interface and timing settings from
  `config.yaml`, and derives the configured protected subnet from the gateway's
  protected address.
- `features/tcp_window_extractor.py` — core TCP flow tracking and window
  aggregation. It counts initial SYNs to the configured protected subnet,
  de-duplicates pending SYN retransmissions, recognizes SYN-ACK plus the
  initiator's final ACK, and records a target-originated RST before establishment
  as a rejection.
- `features/window_csv.py` — owns the exact six-column CSV header and writes
  `window_start`, `window_end`, and the four required count features.

### Network testbed

- `network/namespaces.sh` — common namespace names and Linux helper functions.
- `network/setup.sh` — creates the client, gateway, protected bridge and three
  server namespaces; adds the VM-root-to-gateway uplink; configures routes and
  scoped forwarding rules; starts TCP echo services; invokes verification.
- `network/teardown.sh` — removes the selected testbed's processes, namespaces,
  uplink and managed forwarding state.
- `network/verify.sh` — checks namespace/link/address/route/forwarding setup and
  verifies client-to-server TCP echo connectivity.
- `network/tcp_service.py` — simple threaded TCP echo service run by each server.
- `network/config.py` — validates network YAML settings and emits shell-safe
  values for the namespace scripts.

### Configuration, tests, and remaining project areas

- `config.yaml` — network topology and packet capture parameters. The current
  capture defaults are `uplink0`, 10-second windows, and a 120-second flow-state
  timeout.
- `tests/test_features.py` — synthetic TCP packet and PCAP tests for successful
  handshakes, resets, retransmissions, distinct ports, window boundaries,
  protected-subnet filtering, and live timestamp normalization.
- `features/state_encoder.py` — deterministic reversible base-3 encoding of
  the four discretized feature counts; covered by `tests/test_states.py`.
- `markov/model.py`, `markov/train.py`, and `markov/score.py` — additive-smoothed
  transition estimation and negative-log probability scoring; covered by
  `tests/test_markov.py`. Manifest-based CSV integration and calibration split checks are implemented
  in `markov/pipeline.py`; see [MARKOV_AUGMENTATION.md](MARKOV_AUGMENTATION.md).
- `traffic/benign_generator.py` and `traffic/run_clients.py` — seeded benign
  event generation, real TCP sessions, and run metadata.
- `traffic/extract_reference_profile.py` — streams known-benign reference
  captures into window CSVs and JSON statistics with source/config hashes.
  Reference subnet filtering is configured independently from the lab subnet.
- `features/extract_windows.py`,
  `experiments/run_all.py`, `experiments/run_baseline.py`, `experiments/run_cross_network.py`, `evaluation/plots.py`, and `evaluation/summarize.py`
  — remaining scaffolding.
- `traffic/run_experiment.py` and `traffic/scan_generator.sh` — configured
  lab-only Nmap scans with success/failure metadata. `features/labels.py`
  labels raw windows from explicit capture sessions and emits dataset manifests.

## Reference parameterization and next milestone

Run from `markov-nids` with the project dependencies installed:

```sh
python3 -m traffic.extract_reference_profile ../pcap/ctu-idseval-6-benign-user-traffic-1.pcap --network network_b --output data/reference/network_b/profile.json
```

The output contains TCP attempt rate, observed initiator count, destination-port
distribution, rejection fraction, observed session duration, and a companion
10-second window CSV. Duration is measured from SYN to first FIN/RST for flows
with an observed SYN-ACK; missing/unfinished flows are excluded. Application
protocols are not inferred. Input must be timestamp ordered and known benign.
The first and last feature windows may be partial.

Both reference captures have been processed and validated. Their rates,
observed duration means, rejection fractions, supported-port distributions,
and full-window count groups now parameterize `traffic.profiles` in
`config.yaml`. `traffic.parameterize_profiles` regenerates the mapping and
`data/reference/parameterization.json` binds it to input and configuration hashes.
See [REFERENCE_PARAMETERIZATION.md](REFERENCE_PARAMETERIZATION.md) for explicit
aggregation, port conditioning, sparse B behavior, and temporal limitations.

Scan-run metadata and window labeling are now implemented; see
[SCAN_LABELING.md](SCAN_LABELING.md). Next acquire explicitly separate A
calibration/training and B calibration/adaptation/evaluation runs.
Reference-derived statistics parameterize generators; they are not substitutes
for separate lab-network benign Markov calibration traffic.

## TCP-flow and window semantics

Each TCP attempt is keyed by the protocol number and directional endpoint tuple:

```text
(TCP, source_ip, source_port, destination_ip, destination_port)
```

An inbound SYN with ACK clear creates one pending attempt. A later SYN with the
same pending key is a retransmission and does not increase counts. A SYN-ACK
matching the reverse tuple records the target's reply; a subsequent ACK from
the original initiator marks the handshake complete. A reverse-direction RST
before establishment increments the rejected-attempt count. Destination ports
are stored in a set per window, so multiple attempts to the same port count once
for `distinct_destination_port_count`.

Windows are aligned to Unix-epoch multiples of the configured duration and are
half-open intervals `[window_start, window_end)`. A packet at exactly a boundary
belongs to the new window. Completion/rejection events are counted in the window
where their respective packets occur, while the initial attempt is counted in
the SYN's window. Missing windows between observed packet timestamps are emitted
with zero counts. The extractor expects timestamp-ordered packets; offline PCAP
packets normally satisfy this, and the live capture adapter normalizes backwards
timestamps before feeding them to the extractor.

## Commands

Run from the project directory in Ubuntu. The live interface is inside the
gateway namespace, hence `ip netns exec`:

```sh
sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live
sudo ip netns exec mnids-b-gateway python3 -m traffic.capture_live --write-pcap data/captures/network_b/live.pcap
python3 -m traffic.extract_pcap data/captures/network_b/live.pcap -o data/processed/live-windows.csv
```

Live mode prints completed windows to standard output. Offline mode takes an
input capture and writes the exact same six-column CSV. Neither command performs
Markov scoring or ML prediction.

## Classifier training

`models/mlp.py` shares one scikit-learn SGD MLP configuration across four-input
baseline and five-input enhanced classifiers. A StandardScaler is fitted only
on the explicit Network A training dataset. `models/data.py` validates manifest
roles, CSV hashes, run membership, labels, and feature values; enhanced training
requires a separate benign-only Network A calibration manifest. Enhanced manifests are generated by `markov.score`; training recomputes scores
and verifies preserved source rows against recorded benign calibration artifacts.
`models/train.py` saves a model/scaler bundle and readable metadata sidecar,
including training-only diagnostic F1, precision, and recall from
`evaluation/metrics.py`. See the README for the manifest contract and CLI.
`tests/test_mlp.py` checks synthetic learning, determinism, persistence, fixed
scaling, and rejection of invalid or overlapping partitions. These checks do
not establish detection performance on real traffic.

## Markov augmentation implementation status

The manifest-based calibration and augmentation stage is implemented.
[MARKOV_AUGMENTATION.md](MARKOV_AUGMENTATION.md#implementation-record--2026-10-20)
records the changed modules, configuration, scoring behavior, 41 passing tests,
and remaining lab-data and experiment prerequisites. Enhanced training now
verifies generated scores against benign calibration rather than accepting a
calibration declaration alone.

## Network B practical scaling

The active B profile uses declared rate/activity overrides in
`reference.generator_overrides`, fixed before B evaluation. It offers 1
attempt/second on average with state probabilities 0.25/0.50/0.25 and
multipliers 0.2/1.0/1.8; CTU-derived ports, duration and rejection rate remain.
The parameterization report includes raw and effective controls. See
[REFERENCE_PARAMETERIZATION.md](REFERENCE_PARAMETERIZATION.md) for rationale,
provenance and required separation of old sparse pilots from new scaled runs.
A settings, saved A models and scan behavior were not changed.

## First cross-network result

The fixed A baseline and enhanced MLPs were evaluated on 60 windows from the
independent scaled B capture `b-evaluation-001`. Both achieved F1, precision and
recall of 1.0 (11 TP, 49 TN, zero errors); this run shows no measured Markov
benefit. B's separate benign calibration supplied Markov scores and A's saved
scalers were retained. See [B_EVALUATION_001.md](B_EVALUATION_001.md) for source
selection, per-window artifacts, integrity checks, and single-capture limitations.

## Few-shot adaptation implementation

`models/finetune.py` supports independent copies of the original A model with
fixed A scaling and five constant-SGD epochs at 0.1 times the original rate.
`experiments/run_fewshot.py` uses identical nested adaptation subsets for both
variants, retains a fixed benign B Markov model, and reports every predefined
fraction against a separate B evaluation manifest. Role, run and declared source
hash checks prevent partition mixing. Nonzero subsets rounding to zero are
explicitly skipped. See [FEWSHOT_FINETUNING.md](FEWSHOT_FINETUNING.md) for commands,
artifact metadata, sampling details and implementation checks. Real experiments
await dedicated B adaptation and fresh evaluation captures.
