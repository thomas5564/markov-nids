"""Measure a known-benign reference capture without using lab subnet filters."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
from pathlib import Path

import yaml
from scapy.layers.inet import IP, TCP
from scapy.layers.inet6 import IPv6
from scapy.utils import PcapReader

from features.tcp_window_extractor import TCPWindowFeatureExtractor
from features.window_csv import write_header, write_window
from traffic.capture_config import DEFAULT_CONFIG


def extract_reference_profile(pcap_path, output_path, network, config_path=DEFAULT_CONFIG):
    """Write reference statistics and companion windows; never alter lab profiles."""
    source = Path(pcap_path).resolve()
    output = Path(output_path)
    config = yaml.safe_load(Path(config_path).read_text())
    settings = config["capture"]
    reference = config["reference"]
    extractor = TCPWindowFeatureExtractor(
        settings["window_seconds"], settings["flow_timeout_seconds"],
        reference.get("target_subnet"),
    )
    ports, clients = Counter(), set()
    pending, active = {}, {}
    durations = []
    totals = Counter()
    first = last = None
    packet_count = window_count = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    csv_path = output.with_suffix(".windows.csv")
    with csv_path.open("w", newline="") as handle:
        writer = write_header(handle)

        def emit(windows):
            nonlocal window_count
            for window in windows:
                write_window(writer, window)
                window_count += 1
                for name in ("connection_attempt_count", "completed_handshake_count", "rejected_attempt_count"):
                    totals[name] += getattr(window, name)

        with PcapReader(str(source)) as packets:
            for packet in packets:
                timestamp = float(packet.time)
                first = timestamp if first is None else first
                last = timestamp
                packet_count += 1
                emit(extractor.feed(packet))
                layer = packet.getlayer(IP) or packet.getlayer(IPv6)
                if layer is None or TCP not in packet:
                    continue
                tcp = packet[TCP]
                key = (layer.src, int(tcp.sport), layer.dst, int(tcp.dport))
                reverse = (layer.dst, int(tcp.dport), layer.src, int(tcp.sport))
                for flow, seen in list(pending.items()):
                    if timestamp - seen > settings["flow_timeout_seconds"]:
                        del pending[flow]
                if int(tcp.flags) & 2 and not int(tcp.flags) & 16:
                    if extractor.target_network is not None:
                        if ipaddress.ip_address(layer.dst) not in extractor.target_network:
                            continue
                    if key not in pending and key not in active:
                        ports[int(tcp.dport)] += 1
                        clients.add(layer.src)
                        pending[key] = timestamp
                if int(tcp.flags) & 18 == 18 and reverse in pending:
                    active[reverse] = pending.pop(reverse)
                if int(tcp.flags) & 5:
                    flow = key if key in active else reverse
                    if flow in active:
                        durations.append(timestamp - active.pop(flow))
                    pending.pop(key, None)
                    pending.pop(reverse, None)
        emit(extractor.finish())
    if first is None or not ports:
        raise ValueError("Reference capture contains no matching initial TCP SYNs")
    elapsed = last - first
    if elapsed <= 0:
        raise ValueError("Reference capture must span a positive time interval")
    digest = hashlib.sha256()
    with source.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    attempts = totals["connection_attempt_count"]
    lab_ports = set(config["network"]["server_ports"])
    supported = sum(count for port, count in ports.items() if port in lab_ports)
    result = {
        "network": network, "role": "benign_reference_parameterization",
        "dataset": reference["datasets"][network],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_path": str(source), "source_sha256": digest.hexdigest(),
        "config_sha256": hashlib.sha256(Path(config_path).read_bytes()).hexdigest(),
        "settings": {"window_seconds": settings["window_seconds"],
                     "flow_timeout_seconds": settings["flow_timeout_seconds"],
                     "target_subnet": reference.get("target_subnet")},
        "capture_start": first, "capture_end": last, "duration_seconds": elapsed,
        "packet_count": packet_count, "window_count": window_count,
        "feature_totals": dict(totals), "observed_initiator_count": len(clients),
        "aggregate_connection_rate_per_second": attempts / elapsed,
        "per_observed_initiator_rate_per_second": attempts / elapsed / len(clients),
        "rejected_attempt_fraction": totals["rejected_attempt_count"] / attempts,
        "destination_port_distribution": {str(port): count / sum(ports.values()) for port, count in sorted(ports.items())},
        "lab_open_port_coverage": supported / sum(ports.values()),
        "observed_closed_session_count": len(durations),
        "mean_syn_to_first_fin_or_rst_seconds": sum(durations) / len(durations) if durations else None,
        "windows_path": str(csv_path.resolve()),
        "limitations": [
            "Known-benign input is assumed; this tool does not establish labels.",
            "TCP-only statistics; application protocols are not inferred from port numbers.",
            "Session duration requires an observed SYN-ACK, excludes unclosed sessions, and ends at the first FIN/RST; final handshake ACK is not required for this duration statistic.",
            "First and last windows may be partial; no cross-capture transitions are created.",
            "Lab port mapping and quiet/normal/busy parameters require an explicit modeling decision; config profiles are unchanged.",
        ],
    }
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pcap", type=Path)
    parser.add_argument("--network", required=True, choices=("network_a", "network_b"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    result = extract_reference_profile(args.pcap, args.output, args.network, args.config)
    print(f"Saved {args.output}: {result['feature_totals']['connection_attempt_count']} TCP attempts, {result['window_count']} windows")


if __name__ == "__main__":
    main()
