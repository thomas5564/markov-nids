import unittest
import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from scapy.layers.inet import IP, TCP
from scapy.utils import wrpcap

from features.tcp_window_extractor import TCPWindowFeatureExtractor
from traffic.packet_capture import CaptureTimestampNormalizer
from traffic.extract_pcap import extract_pcap


def tcp_packet(timestamp, source, destination, source_port, destination_port, flags):
	packet = IP(src=source, dst=destination) / TCP(
		sport=source_port,
		dport=destination_port,
		flags=flags,
	)
	packet.time = timestamp
	return packet


class TCPWindowFeatureExtractorTests(unittest.TestCase):
	def make_extractor(self):
		return TCPWindowFeatureExtractor(window_seconds=10)

	def test_successful_three_way_handshake(self):
		extractor = self.make_extractor()
		packets = [
			tcp_packet(1, "192.168.64.2", "10.64.0.12", 41000, 8080, "S"),
			tcp_packet(1.1, "10.64.0.12", "192.168.64.2", 8080, 41000, "SA"),
			tcp_packet(1.2, "192.168.64.2", "10.64.0.12", 41000, 8080, "A"),
		]
		for packet in packets:
			extractor.feed(packet)

		[window] = extractor.finish()
		self.assertEqual(window.connection_attempt_count, 1)
		self.assertEqual(window.distinct_destination_port_count, 1)
		self.assertEqual(window.completed_handshake_count, 1)
		self.assertEqual(window.rejected_attempt_count, 0)

	def test_target_rst_rejects_pending_attempt(self):
		extractor = self.make_extractor()
		extractor.feed(tcp_packet(1, "192.168.64.2", "10.64.0.12", 41000, 23, "S"))
		extractor.feed(tcp_packet(1.1, "10.64.0.12", "192.168.64.2", 23, 41000, "RA"))

		[window] = extractor.finish()
		self.assertEqual(window.connection_attempt_count, 1)
		self.assertEqual(window.completed_handshake_count, 0)
		self.assertEqual(window.rejected_attempt_count, 1)

	def test_syn_retransmission_is_counted_once(self):
		extractor = self.make_extractor()
		syn = tcp_packet(1, "192.168.64.2", "10.64.0.12", 41000, 8080, "S")
		retry = tcp_packet(2, "192.168.64.2", "10.64.0.12", 41000, 8080, "S")
		extractor.feed(syn)
		extractor.feed(retry)
		extractor.feed(tcp_packet(2.1, "10.64.0.12", "192.168.64.2", 8080, 41000, "SA"))
		extractor.feed(tcp_packet(2.2, "192.168.64.2", "10.64.0.12", 41000, 8080, "A"))

		[window] = extractor.finish()
		self.assertEqual(window.connection_attempt_count, 1)
		self.assertEqual(window.completed_handshake_count, 1)

	def test_distinct_destination_ports(self):
		extractor = self.make_extractor()
		for index, destination_port in enumerate((22, 80, 22)):
			source_port = 42000 + index
			timestamp = 1 + index
			extractor.feed(tcp_packet(timestamp, "192.168.64.2", "10.64.0.12", source_port, destination_port, "S"))

		[window] = extractor.finish()
		self.assertEqual(window.connection_attempt_count, 3)
		self.assertEqual(window.distinct_destination_port_count, 2)

	def test_half_open_window_boundaries_and_cross_window_handshake(self):
		extractor = self.make_extractor()
		extractor.feed(tcp_packet(9.999, "192.168.64.2", "10.64.0.12", 41000, 80, "S"))
		first_completed = extractor.feed(
			tcp_packet(10.0, "10.64.0.12", "192.168.64.2", 80, 41000, "SA")
		)
		self.assertEqual(len(first_completed), 1)
		self.assertEqual(first_completed[0].window_start, 0)
		self.assertEqual(first_completed[0].connection_attempt_count, 1)
		self.assertEqual(first_completed[0].completed_handshake_count, 0)

		extractor.feed(tcp_packet(10.001, "192.168.64.2", "10.64.0.12", 41000, 80, "A"))
		extractor.feed(tcp_packet(19.999, "192.168.64.2", "10.64.0.12", 41001, 443, "S"))
		second_completed = extractor.feed(
			tcp_packet(20.0, "10.64.0.12", "192.168.64.2", 443, 41001, "R")
		)
		self.assertEqual(second_completed[0].window_start, 10)
		self.assertEqual(second_completed[0].connection_attempt_count, 1)
		self.assertEqual(second_completed[0].completed_handshake_count, 1)

		[last_window] = extractor.finish()
		self.assertEqual(last_window.window_start, 20)
		self.assertEqual(last_window.rejected_attempt_count, 1)

	def test_offline_pcap_uses_same_feature_extraction(self):
		packets = [
			tcp_packet(1, "192.168.64.2", "10.64.0.12", 41000, 8080, "S"),
			tcp_packet(1.1, "10.64.0.12", "192.168.64.2", 8080, 41000, "SA"),
			tcp_packet(1.2, "192.168.64.2", "10.64.0.12", 41000, 8080, "A"),
		]
		with TemporaryDirectory() as directory:
			pcap_path = Path(directory) / "test.pcap"
			wrpcap(str(pcap_path), packets)
			output = StringIO()
			extract_pcap(pcap_path, output, target_subnet="10.64.0.0/24")

		rows = list(csv.DictReader(StringIO(output.getvalue())))
		self.assertEqual(
			list(rows[0]),
			[
				"window_start",
				"window_end",
				"connection_attempt_count",
				"distinct_destination_port_count",
				"completed_handshake_count",
				"rejected_attempt_count",
			],
		)
		self.assertEqual(rows[0]["connection_attempt_count"], "1")
		self.assertEqual(rows[0]["distinct_destination_port_count"], "1")
		self.assertEqual(rows[0]["completed_handshake_count"], "1")
		self.assertEqual(rows[0]["rejected_attempt_count"], "0")

	def test_only_attempts_to_configured_target_subnet_are_counted(self):
		extractor = TCPWindowFeatureExtractor(target_subnet="10.64.0.0/24")
		extractor.feed(tcp_packet(1, "10.64.0.12", "192.168.64.2", 8080, 41000, "S"))

		[window] = extractor.finish()
		self.assertEqual(window.connection_attempt_count, 0)

	def test_live_timestamp_normalizer_clamps_backward_timestamps(self):
		normalizer = CaptureTimestampNormalizer()
		first = tcp_packet(10.2, "192.168.64.2", "10.64.0.12", 41000, 80, "S")
		second = tcp_packet(10.1, "192.168.64.2", "10.64.0.12", 41001, 443, "S")

		normalizer.normalize(first)
		normalizer.normalize(second)

		self.assertEqual(float(second.time), 10.2)
		self.assertEqual(normalizer.adjusted_packets, 1)


if __name__ == "__main__":
	unittest.main()
