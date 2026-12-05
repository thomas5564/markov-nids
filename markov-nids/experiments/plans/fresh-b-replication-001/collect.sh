#!/usr/bin/env bash
set -euo pipefail
# Run from the Ubuntu markov-nids directory after verifying the existing Network B testbed.
# Sessions run sequentially. Existing output directories cause the collector to refuse overwrite.
sudo bash network/verify.sh network_b
sudo .venv/bin/python -m traffic.collect_session --network network_b --role adaptation --run-id b-balanced-adaptation-002 --seed 7101 --config experiments/plans/fresh-b-replication-001/config.yaml --output data/collections/b-balanced-adaptation-002
sudo .venv/bin/python -m traffic.collect_session --network network_b --role evaluation --run-id b-fresh-evaluation-001 --seed 7201 --config experiments/plans/fresh-b-replication-001/config.yaml --output data/collections/b-fresh-evaluation-001
sudo .venv/bin/python -m traffic.collect_session --network network_b --role evaluation --run-id b-fresh-evaluation-002 --seed 7202 --config experiments/plans/fresh-b-replication-001/config.yaml --output data/collections/b-fresh-evaluation-002
sudo .venv/bin/python -m traffic.collect_session --network network_b --role evaluation --run-id b-fresh-evaluation-003 --seed 7203 --config experiments/plans/fresh-b-replication-001/config.yaml --output data/collections/b-fresh-evaluation-003
