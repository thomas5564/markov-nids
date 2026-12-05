"""Live packet capture adapter, independent of feature extraction."""

from collections.abc import Callable
from pathlib import Path
import sys
from typing import Any

from scapy.sendrecv import sniff
from scapy.utils import PcapWriter


class CaptureTimestampNormalizer:
    """Clamp backward live timestamps to the last observed capture time."""

    def __init__(self) -> None:
        self.last_timestamp: float | None = None
        self.adjusted_packets = 0

    def normalize(self, packet: Any) -> None:
        """Make timestamps monotonic while preserving the capture packet order."""
        timestamp = float(packet.time)
        if self.last_timestamp is not None and timestamp < self.last_timestamp:
            packet.time = self.last_timestamp
            self.adjusted_packets += 1
        else:
            self.last_timestamp = timestamp


def capture_packets(
    interface: str,
    on_packet: Callable[[Any], None],
    pcap_path: str | Path | None = None,
) -> None:
    """Capture packets on an interface and pass each to a callback.

    If ``pcap_path`` is provided, the raw packets are also streamed to that
    file. Ctrl+C in the calling program stops sniffing and closes the writer.
    """
    writer = None
    timestamp_normalizer = CaptureTimestampNormalizer()
    if pcap_path is not None:
        # Ensure the output directory exists; append=False starts a fresh
        # capture for this run, while sync=True flushes packets promptly.
        path = Path(pcap_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        writer = PcapWriter(str(path), append=False, sync=True)

    def handle(packet: Any) -> None:
        # This callback runs once per captured packet. Keep PCAP recording and
        # feature processing in the same order so offline replay matches live.
        # Scapy/kernel timestamps can arrive slightly out of order. Normalize
        # before both processing and writing so offline replay matches live.
        timestamp_normalizer.normalize(packet)
        if writer is not None:
            writer.write(packet)
        on_packet(packet)

    try:
        # store=False avoids buffering the entire live stream in memory;
        # prn routes each packet to handle() as soon as Scapy receives it.
        sniff(iface=interface, store=False, prn=handle)
    finally:
        # Close the PCAP even if sniffing is interrupted or the callback fails.
        if writer is not None:
            writer.close()
        if timestamp_normalizer.adjusted_packets:
            print(
                "Warning: normalized backward timestamps on "
                f"{timestamp_normalizer.adjusted_packets} live packet(s); "
                "their timestamps were clamped to the previous packet time.",
                file=sys.stderr,
            )
