"""Extract TCP connection features into fixed, non-overlapping time windows."""

from __future__ import annotations

from dataclasses import dataclass, field
import ipaddress
import math
from typing import Any

from scapy.layers.inet import IP, TCP
from scapy.layers.inet6 import IPv6


# Keep direction in the key: the reverse tuple identifies replies from the target.
FlowKey = tuple[int, str, int, str, int]


@dataclass(frozen=True)
class FeatureWindow:
    """The four required feature counts for one half-open time window."""

    window_start: float
    window_end: float
    connection_attempt_count: int
    distinct_destination_port_count: int
    completed_handshake_count: int
    rejected_attempt_count: int


@dataclass
class _WindowCounts:
    """Mutable counters for one window; a set makes destination-port counts unique."""

    connection_attempt_count: int = 0
    destination_ports: set[int] = field(default_factory=set)
    completed_handshake_count: int = 0
    rejected_attempt_count: int = 0


@dataclass
class _ConnectionAttempt:
    """Handshake state retained across windows until completion, rejection, or expiry."""

    initiator_ip: str
    initiator_port: int
    target_ip: str
    target_port: int
    last_seen: float
    saw_syn_ack: bool = False
    established: bool = False
    rejected: bool = False


class TCPWindowFeatureExtractor:
    """Track TCP attempts and emit per-window features.

    Windows are aligned to Unix epoch multiples of ``window_seconds`` and use
    half-open intervals: ``[window_start, window_end)``. Input packets must be
    in nondecreasing capture-timestamp order (as produced by live sniffing and
    ordinary PCAP files).
    """

    SYN = 0x02
    ACK = 0x10
    RST = 0x04
    TCP_PROTOCOL = 6

    def __init__(
        self,
        window_seconds: float = 10.0,
        flow_timeout_seconds: float = 120.0,
        target_subnet: str | None = None,
    ):
        if window_seconds <= 0:
            raise ValueError("window_seconds must be greater than zero")
        if flow_timeout_seconds <= 0:
            raise ValueError("flow_timeout_seconds must be greater than zero")
        self.window_seconds = float(window_seconds)
        self.flow_timeout_seconds = float(flow_timeout_seconds)
        self.target_network = ipaddress.ip_network(target_subnet) if target_subnet else None
        self._window_index: int | None = None
        self._counts = _WindowCounts()
        self._attempts: dict[FlowKey, _ConnectionAttempt] = {}
        self._last_timestamp: float | None = None
        self._finished = False

    def feed(self, packet: Any) -> list[FeatureWindow]:
        """Consume one Scapy packet and return any windows completed by it."""
        if self._finished:
            raise RuntimeError("Cannot feed packets after finish()")

        timestamp = self._packet_timestamp(packet)
        if self._last_timestamp is not None and timestamp < self._last_timestamp:
            raise ValueError("Packets must be supplied in nondecreasing timestamp order")
        self._last_timestamp = timestamp

        window_index = math.floor(timestamp / self.window_seconds)
        completed: list[FeatureWindow] = []
        if self._window_index is None:
            self._window_index = window_index
        elif window_index > self._window_index:
            # Emit every elapsed interval, including empty ones, so downstream
            # rows form a continuous fixed-duration time series.
            completed.append(self._make_window(self._window_index))
            for empty_index in range(self._window_index + 1, window_index):
                completed.append(self._make_window(empty_index, _WindowCounts()))
            self._window_index = window_index
            self._counts = _WindowCounts()
            self._expire_old_attempts(timestamp)

        self._process_tcp_packet(packet, timestamp)
        return completed

    def finish(self) -> list[FeatureWindow]:
        """Emit the final partially observed window, if any, exactly once."""
        if self._finished:
            return []
        self._finished = True
        if self._window_index is None:
            return []
        window = self._make_window(self._window_index)
        self._window_index = None
        return [window]

    @staticmethod
    def _packet_timestamp(packet: Any) -> float:
        try:
            timestamp = float(packet.time)
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError("Each packet must have a numeric capture timestamp") from exc
        if not math.isfinite(timestamp):
            raise ValueError("Packet timestamp must be finite")
        return timestamp

    def _process_tcp_packet(self, packet: Any, timestamp: float) -> None:
        if TCP not in packet:
            return
        if IP in packet:
            source_ip = packet[IP].src
            target_ip = packet[IP].dst
        elif IPv6 in packet:
            source_ip = packet[IPv6].src
            target_ip = packet[IPv6].dst
        else:
            return

        tcp = packet[TCP]
        source_port = int(tcp.sport)
        target_port = int(tcp.dport)
        flags = int(tcp.flags)
        # The reverse key is used to associate server replies with the original SYN.
        key: FlowKey = (self.TCP_PROTOCOL, source_ip, source_port, target_ip, target_port)
        reverse_key: FlowKey = (self.TCP_PROTOCOL, target_ip, target_port, source_ip, source_port)

        # An initial SYN (SYN set, ACK clear) starts a new connection attempt.
        if flags & self.SYN and not flags & self.ACK:
            if self.target_network is not None:
                destination = ipaddress.ip_address(target_ip)
                if (
                    destination.version != self.target_network.version
                    or destination not in self.target_network
                ):
                    return
            existing = self._attempts.get(key)
            if existing is not None and not (existing.established or existing.rejected):
                # Same directional 5-tuple while pending: this is a SYN retry.
                existing.last_seen = timestamp
                return
            attempt = _ConnectionAttempt(
                initiator_ip=source_ip,
                initiator_port=source_port,
                target_ip=target_ip,
                target_port=target_port,
                last_seen=timestamp,
            )
            self._attempts[key] = attempt
            self._counts.connection_attempt_count += 1
            self._counts.destination_ports.add(target_port)
            return

        attempt = self._attempts.get(key)
        packet_from_initiator = attempt is not None
        if attempt is None:
            attempt = self._attempts.get(reverse_key)
            packet_from_initiator = False
        if attempt is None:
            return
        attempt.last_seen = timestamp

        if flags & self.RST:
            # Only a target-originated reset rejects the pending inbound attempt.
            if not packet_from_initiator and not attempt.established and not attempt.rejected:
                attempt.rejected = True
                self._counts.rejected_attempt_count += 1
            return

        # The target's SYN-ACK is the second handshake leg.
        if not packet_from_initiator and flags & self.SYN and flags & self.ACK:
            attempt.saw_syn_ack = True
            return

        # An ACK from the original initiator after SYN-ACK completes the third leg.
        if (
            packet_from_initiator
            and attempt.saw_syn_ack
            and not attempt.established
            and not flags & self.SYN
            and flags & self.ACK
        ):
            attempt.established = True
            self._counts.completed_handshake_count += 1

    def _expire_old_attempts(self, timestamp: float) -> None:
        cutoff = timestamp - self.flow_timeout_seconds
        self._attempts = {
            key: attempt for key, attempt in self._attempts.items()
            if attempt.last_seen >= cutoff
        }

    def _make_window(self, index: int, counts: _WindowCounts | None = None) -> FeatureWindow:
        values = counts if counts is not None else self._counts
        start = index * self.window_seconds
        return FeatureWindow(
            window_start=start,
            window_end=start + self.window_seconds,
            connection_attempt_count=values.connection_attempt_count,
            distinct_destination_port_count=len(values.destination_ports),
            completed_handshake_count=values.completed_handshake_count,
            rejected_attempt_count=values.rejected_attempt_count,
        )