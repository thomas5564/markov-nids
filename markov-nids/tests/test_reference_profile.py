import hashlib
import json

import pytest
from scapy.layers.inet import IP, TCP
from scapy.utils import wrpcap

from traffic.extract_reference_profile import extract_reference_profile


def test_reference_stats_include_non_lab_addresses_and_deduplicate_syn(tmp_path):
    def packet(time, reverse=False, flags="S"):
        endpoints = dict(src="192.0.2.1", dst="198.51.100.1")
        ports = dict(sport=40000, dport=443)
        if reverse:
            endpoints = dict(src="198.51.100.1", dst="192.0.2.1")
            ports = dict(sport=443, dport=40000)
        value = IP(**endpoints) / TCP(**ports, flags=flags)
        value.time = time
        return value

    source = tmp_path / "benign.pcap"
    wrpcap(str(source), [packet(100), packet(101), packet(102, True, "SA"),
                         packet(103, flags="A"), packet(112, flags="FA")])
    output = tmp_path / "profile.json"
    result = extract_reference_profile(source, output, "network_b")
    assert result["feature_totals"]["connection_attempt_count"] == 1
    assert result["feature_totals"]["completed_handshake_count"] == 1
    assert result["aggregate_connection_rate_per_second"] == pytest.approx(1 / 12)
    assert result["mean_syn_to_first_fin_or_rst_seconds"] == 12
    assert result["destination_port_distribution"] == {"443": 1.0}
    assert result["window_count"] == 2
    assert result["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert json.loads(output.read_text()) == result
    assert output.with_suffix(".windows.csv").exists()


def test_reference_without_attempts_is_rejected(tmp_path):
    source = tmp_path / "empty.pcap"
    packet = IP(src="192.0.2.1", dst="198.51.100.1") / TCP(flags="A")
    packet.time = 100
    wrpcap(str(source), [packet])
    with pytest.raises(ValueError, match="no matching initial TCP SYNs"):
        extract_reference_profile(source, tmp_path / "profile.json", "network_b")
