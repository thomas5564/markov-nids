"""Live/debug CLI: print completed TCP feature windows while capturing."""

import argparse
import csv
import sys

from features.tcp_window_extractor import TCPWindowFeatureExtractor
from features.window_csv import write_header, write_window
from traffic.capture_config import DEFAULT_CONFIG, load_capture_settings
from traffic.packet_capture import capture_packets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="project YAML config")
    parser.add_argument("--interface", help="override configured capture interface")
    parser.add_argument("--window-seconds", type=float, help="override configured window size")
    parser.add_argument("--flow-timeout-seconds", type=float, help="override stale-flow timeout")
    parser.add_argument("--write-pcap", help="also save raw captured packets to this PCAP path")
    args = parser.parse_args()

    settings = load_capture_settings(args.config)
    interface = args.interface or settings["interface"]
    window_seconds = (
        args.window_seconds if args.window_seconds is not None else settings["window_seconds"]
    )
    flow_timeout = (
        args.flow_timeout_seconds
        if args.flow_timeout_seconds is not None
        else settings["flow_timeout_seconds"]
    )
    extractor = TCPWindowFeatureExtractor(
        window_seconds, flow_timeout, settings["target_subnet"]
    )
    writer = write_header(sys.stdout)
    print(f"Capturing on {interface}; press Ctrl+C to stop.", file=sys.stderr, flush=True)

    def process_packet(packet: object) -> None:
        # The extractor returns windows closed by this packet's timestamp;
        # the current partial window is emitted when capture is interrupted.
        for window in extractor.feed(packet):
            write_window(writer, window)
            sys.stdout.flush()

    try:
        capture_packets(interface, process_packet, args.write_pcap)
    except KeyboardInterrupt:
        pass
    finally:
        for window in extractor.finish():
            write_window(writer, window)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
