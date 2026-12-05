# Slower scan follow-up: preparation

A separate `configs/slow-scan-finetuning.yaml` prepares less concentrated lab
traffic. No live scan or capture was launched, and no existing result or slide
was modified. Lower intensity is a test condition; it does not guarantee lower
detection performance.

| Control | Previous low-intensity profile | New `slow_connect` profile |
|---|---|---|
| Targets | Three configured lab servers | Same |
| Ports per target | 21–25,80,443,8080 | Same |
| Total probes per episode | 24 | 24 |
| Port delay | 3 seconds | 10 seconds |
| Expected episode duration | About 24 seconds | About 80 seconds |
| Adaptation episode spacing | 60 seconds in balanced protocol | 120 seconds |
| Adaptation generation | 35 minutes | 35 minutes |
| Adaptation episodes | 35 | 17 |
| Evaluation episodes | 5 over 10 minutes | 5 over 10 minutes |

The slower scan spreads its probes over more 10-second feature windows. It keeps
ordered ports, zero retries and the existing laboratory target restriction.
The new profile adds no target-discovery or identity-hiding mechanisms.

## Schedule and labels

Longer episodes cannot fit the earlier 60-second schedule. The new adaptation
schedule runs at offsets 30, 150, ..., 1950 seconds. A 90-second episode budget rejects
planned overlaps or scans extending past generation. Runtime checks still stop
the session if an episode has not finished before the next scheduled start.
A per-scan timeout of 180 seconds handles unexpected delays; that timeout is not
an expected episode duration.

Ground truth remains protocol-attributed scan SYNs, with the existing exclusive
port 24 anchor and unique target/port/timing checks. The recorded scan delay drives
packet reconstruction, so the matcher supports the 10-second cadence. Ambiguous
or missing matches fail rather than guess labels. Calibration remains scan-free.
Fine-tuning retains balanced unique subsets, five epochs and fixed A scaling.

## Prepare the Ubuntu VM

From the Mac project directory, sync these files:

```sh
sudo scp traffic/run_experiment.py traffic/collect_session.py traffic/finalize_session.py \
  thomas@192.168.64.5:~/markov-nids/traffic/
sudo scp features/scan_packets.py \
  thomas@192.168.64.5:~/markov-nids/features/
sudo scp configs/slow-scan-finetuning.yaml \
  thomas@192.168.64.5:~/markov-nids/slow-scan-finetuning.yaml
```

On Ubuntu, inspect a plan without launching traffic:

```sh
cd ~/markov-nids
sudo .venv/bin/python -m traffic.collect_session \
  --network network_b \
  --role adaptation \
  --run-id b-slow-adaptation-001 \
  --seed 6101 \
  --config slow-scan-finetuning.yaml \
  --output data/collections/b-slow-adaptation-001 \
  --dry-run
```

Remove `--dry-run` only when ready to collect. This is approximately 35 minutes
of generation plus session draining, with 17 scan episodes. Wait for `Completed`;
the preferred finalized input will be `finalized/packet-dataset.json`.

## Experimental interpretation

This changes attack timing from the previous pilot. Testing the old A models on
slow B traffic is an attack-profile-shift diagnostic as well as a cross-network
comparison. For a matched A/B experiment, use this same slow profile for separate
A mixed training and B adaptation/evaluation captures, while preserving distinct
roles and run IDs. Choose the protocol before reporting new evaluation results.
Keep previous profiles and captures separate; do not tune the delay against the
already inspected B evaluation scores. New performance results require new data.

Validation includes configured command checks, dry-run collection plans,
non-overlap checks and synthetic packet-label reconstruction at the slower
cadence. Live Nmap timing and labeling remain to be checked on Ubuntu.
