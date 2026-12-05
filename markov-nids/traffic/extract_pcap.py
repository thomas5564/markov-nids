"""Offline CLI: extract TCP feature windows from a PCAP file."""

import argparse
import sys
from pathlib import Path
from typing import TextIO

from scapy.utils import PcapReader

from features.tcp_window_extractor import TCPWindowFeatureExtractor
from features.window_csv import write_header, write_window
from traffic.capture_config import DEFAULT_CONFIG, load_capture_settings


def extract_pcap(
    pcap_path: str | Path,
    output: TextIO,
    window_seconds: float = 10.0,
    flow_timeout_seconds: float = 120.0,
    target_subnet: str | None = None,
) -> None:
    # Keep offline replay on the same feature path as live capture.
    extractor = TCPWindowFeatureExtractor(window_seconds, flow_timeout_seconds, target_subnet)
    writer = write_header(output)
    with PcapReader(str(pcap_path)) as packets:
        for packet in packets:
            for window in extractor.feed(packet):
                write_window(writer, window)
    for window in extractor.finish():
        write_window(writer, window)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pcap", help="input PCAP/PCAPNG file")
    parser.add_argument("-o", "--output", default="-", help="CSV output path (default: stdout)")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="project YAML config")
    parser.add_argument("--window-seconds", type=float, help="override configured window size")
    parser.add_argument("--flow-timeout-seconds", type=float, help="override stale-flow timeout")
    args = parser.parse_args()

    settings = load_capture_settings(args.config)
    window_seconds = (
        args.window_seconds if args.window_seconds is not None else settings["window_seconds"]
    )
    flow_timeout = (
        args.flow_timeout_seconds
        if args.flow_timeout_seconds is not None
        else settings["flow_timeout_seconds"]
    )
    target_subnet = settings["target_subnet"]
    if args.output == "-":
        extract_pcap(args.pcap, sys.stdout, window_seconds, flow_timeout, target_subnet)
        return

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="") as output:
        extract_pcap(args.pcap, output, window_seconds, flow_timeout, target_subnet)


if __name__ == "__main__":
    main()
