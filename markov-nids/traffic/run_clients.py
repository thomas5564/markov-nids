"""Generate real TCP sessions from benign client events."""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import math
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

import yaml

from traffic.benign_generator import Client, DEFAULT_CONFIG, WindowTrafficSchedule, sample_profile


def load_server_addresses(config_path: str | Path) -> list[str]:
    """Read and validate the configured destination server addresses."""
    config = yaml.safe_load(Path(config_path).read_text()) or {}
    network = config.get("network", {})
    raw_addresses = network.get("server_addresses", [])
    addresses = [str(ipaddress.ip_interface(value).ip) for value in raw_addresses]
    if not addresses:
        raise ValueError("network.server_addresses must contain at least one server")
    return addresses


def run_clients(
    network_name: str,
    *,
    duration_seconds: float,
    seed: int | None = None,
    num_clients: int | None = None,
    config_path: str | Path = DEFAULT_CONFIG,
    progress: bool = False,
) -> dict[str, Any]:
    """Run concurrent logical clients and return connection outcome counts."""
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be greater than zero")

    config_text = Path(config_path).read_bytes()
    config = yaml.safe_load(config_text) or {}
    profile = sample_profile(
        network_name,
        seed=seed,
        num_clients=num_clients,
        config_path=config_path,
    )
    target_network = ipaddress.ip_network(profile["target_subnet"])
    server_addresses = load_server_addresses(config_path)
    if any(ipaddress.ip_address(address) not in target_network for address in server_addresses):
        raise ValueError("Every network.server_addresses entry must be inside the profile target_subnet")

    client_count = max(1, int(profile["num_clients"]))
    traffic_config = config.get("traffic", {})
    network_config = config.get("network", {})
    open_ports = {int(port) for port in network_config.get("server_ports", [])}
    closed_ports = [int(port) for port in network_config.get("closed_server_ports", [])]
    if not open_ports:
        raise ValueError("network.server_ports must contain at least one listening port")
    if not closed_ports and float(profile.get("rejection_probability", 0.0)) > 0:
        raise ValueError("network.closed_server_ports is required when rejection_probability is positive")
    if open_ports & set(closed_ports):
        raise ValueError("network.closed_server_ports must not overlap network.server_ports")
    if any(not 1 <= port <= 65535 for port in open_ports | set(closed_ports)):
        raise ValueError("Configured server ports must be between 1 and 65535")
    profile_open_ports = {int(port) for port in profile.get("port_distribution", {})}
    if not profile_open_ports <= open_ports:
        raise ValueError("Profile port_distribution may only contain configured listening ports")
    profile["closed_ports"] = closed_ports

    window_seconds = float(config.get("capture", {}).get("window_seconds", 10.0))
    if window_seconds <= 0:
        raise ValueError("capture.window_seconds must be greater than zero")
    # Begin at an epoch-aligned capture boundary so seed + relative window index
    # reproduces the same traffic-state sequence across runs.
    start_timestamp = math.ceil(time.time() / window_seconds) * window_seconds
    schedule = WindowTrafficSchedule(
        profile,
        window_seconds=window_seconds,
        seed=int(profile["seed"]),
        start_timestamp=start_timestamp,
    )

    max_connections = int(traffic_config.get("max_concurrent_connections", 256))
    if max_connections < 1:
        raise ValueError("traffic.max_concurrent_connections must be at least one")
    timeout = float(config.get("network", {}).get("connect_timeout_seconds", 3.0))

    counts: dict[str, Any] = {
        "events": 0,
        "connected": 0,
        "failed": 0,
        "outcome_mismatches": 0,
        "IS_SCAN": 0,
    }
    counts_lock = threading.Lock()
    session_slots = threading.BoundedSemaphore(max_connections)

    def record_result(future: Future[bool], event: dict[str, Any]) -> None:
        try:
            connected = future.result()
        except Exception:
            connected = False
        with counts_lock:
            counts["connected" if connected else "failed"] += 1
            if connected != bool(event["success"]):
                counts["outcome_mismatches"] += 1
        session_slots.release()

    def produce(client_id: int, executor: ThreadPoolExecutor) -> None:
        client = Client(profile, client_id, stop_after=duration_seconds, schedule=schedule)
        while True:
            try:
                event = client.generate_connection()
            except StopIteration:
                return
            event["destination_ip"] = client.rng.choice(server_addresses)
            with counts_lock:
                counts["events"] += 1
            session_slots.acquire()
            future = executor.submit(client.connect, event, event["destination_ip"], timeout)
            future.add_done_callback(lambda result, item=event: record_result(result, item))

    stop_reporting, draining = threading.Event(), threading.Event()
    reporter = None
    if progress:
        interval = float(traffic_config.get("status_interval_seconds", 10.0))
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("traffic.status_interval_seconds must be finite and positive")
        print(
            f"Starting {network_name}: clients={client_count} seed={profile['seed']} "
            f"generation={duration_seconds:g}s targets={','.join(server_addresses)}; "
            f"waiting {max(0.0, start_timestamp - time.time()):.1f}s for window alignment.",
            file=sys.stderr, flush=True,
        )

        def report():
            while not stop_reporting.wait(interval):
                with counts_lock:
                    snapshot = dict(counts)
                pending = snapshot["events"] - snapshot["connected"] - snapshot["failed"]
                phase = "draining" if draining.is_set() else "generating/alignment"
                print(
                    f"Progress [{phase}]: events={snapshot['events']} "
                    f"finished_ok={snapshot['connected']} finished_failed={snapshot['failed']} "
                    f"pending_or_active={pending}", file=sys.stderr, flush=True,
                )

        reporter = threading.Thread(target=report, name="traffic-progress", daemon=True)
        reporter.start()
    try:
        time.sleep(max(0.0, start_timestamp - time.time()))
        if progress:
            print("Generating new TCP sessions...", file=sys.stderr, flush=True)
        with ThreadPoolExecutor(max_workers=max_connections) as executor:
            producers = [
                threading.Thread(target=produce, args=(client_id, executor), name=f"client-{client_id}")
                for client_id in range(client_count)
            ]
            for producer in producers:
                producer.start()
            for producer in producers:
                producer.join()

            draining.set()
            if progress:
                print("Generation stopped; waiting for existing sessions to finish...", file=sys.stderr, flush=True)
    finally:
        stop_reporting.set()
        if reporter is not None:
            reporter.join()

    run_end_timestamp = time.time()
    counts["profile"] = profile
    counts["config_sha256"] = hashlib.sha256(config_text).hexdigest()
    counts["seed"] = int(profile["seed"])
    counts["window_states"] = schedule.states_used
    counts["network"] = network_name
    counts["run_start_timestamp"] = start_timestamp
    counts["run_end_timestamp"] = run_end_timestamp
    counts["duration_seconds"] = duration_seconds
    counts["window_seconds"] = window_seconds
    counts["rejection_probability"] = float(profile.get("rejection_probability", 0.0))
    counts["window_state_probabilities"] = profile.get("window_state_probabilities", {"normal": 1.0})
    counts["window_rate_multipliers"] = profile.get("window_rate_multipliers", {"normal": 1.0})
    counts["window_port_pools"] = profile.get(
        "window_port_pools", {"normal": list(profile.get("port_distribution", {}))}
    )
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", choices=("network_a", "network_b"), default="network_a")
    parser.add_argument("--duration-seconds", type=float, default=60.0)
    parser.add_argument("--clients", type=int, help="Override the profile's logical client count")
    parser.add_argument("--seed", type=int, help="Override the profile seed for reproducible events")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument(
        "--metadata-output",
        type=Path,
        help="JSON sidecar path (defaults to traffic.metadata_directory in config.yaml)",
    )
    args = parser.parse_args()

    counts = run_clients(
        args.network,
        duration_seconds=args.duration_seconds,
        seed=args.seed,
        num_clients=args.clients,
        config_path=args.config,
        progress=True,
    )
    metadata_directory = Path(
        yaml.safe_load(args.config.read_text()).get("traffic", {}).get("metadata_directory", "data/processed")
    )
    if not metadata_directory.is_absolute():
        metadata_directory = args.config.resolve().parent / metadata_directory
    run_stamp = int(counts["run_start_timestamp"])
    run_id = time.time_ns()
    metadata_path = args.metadata_output or metadata_directory / (
        f"{counts['network']}-benign-run-{run_stamp}-{run_id}.json"
    )
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n")
    print(
        "TCP run complete: "
        f"events={counts['events']} connected={counts['connected']} "
        f"failed={counts['failed']} modeled_outcome_mismatches={counts['outcome_mismatches']} "
        f"IS_SCAN={counts['IS_SCAN']} seed={counts['seed']} "
        f"window_states={counts['window_states']} metadata={metadata_path}",
        flush=True,
    )


if __name__ == "__main__":
    main()
