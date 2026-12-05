import unittest
import socket
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from network.tcp_service import start_servers
from traffic.run_clients import run_clients


class ClientConnectionTests(unittest.TestCase):
    def test_events_create_real_tcp_sessions_to_configured_server(self):
        [server] = start_servers([0])
        try:
            port = server.server_address[1]
            config = {
                "network": {
                    "server_addresses": ["127.0.0.1/8"],
                    "server_ports": [port],
                    "closed_server_ports": [],
                    "connect_timeout_seconds": 1,
                },
                "capture": {"window_seconds": 0.05},
                "traffic": {
                    "max_concurrent_connections": 16,
                    "profiles": {
                        "network_a": {
                            "profile_name": "network_a",
                            "num_clients": 1,
                            "connection_rate_per_second": 1000,
                            "avg_connection_duration_seconds": 0.01,
                            "rejection_probability": 0,
                            "port_distribution": {port: 1},
                            "protocol_mix": {"tcp": 1},
                            "target_subnet": "127.0.0.0/8",
                            "seed": 41,
                        },
                    },
                },
            }
            with TemporaryDirectory() as directory:
                config_path = Path(directory) / "config.yaml"
                config_path.write_text(yaml.safe_dump(config))
                counts = run_clients(
                    "network_a",
                    duration_seconds=0.2,
                    seed=41,
                    config_path=config_path,
                )

            self.assertGreater(counts["events"], 0)
            self.assertEqual(counts["connected"], counts["events"])
            self.assertEqual(counts["failed"], 0)
            self.assertEqual(counts["outcome_mismatches"], 0)
        finally:
            server.shutdown()
            server.server_close()

    def test_seeded_rejection_targets_unlistened_port(self):
        [server] = start_servers([0])
        closed_socket = socket.socket()
        closed_socket.bind(("127.0.0.1", 0))
        closed_port = closed_socket.getsockname()[1]
        closed_socket.close()
        try:
            open_port = server.server_address[1]
            config = {
                "network": {
                    "server_addresses": ["127.0.0.1/8"],
                    "server_ports": [open_port],
                    "closed_server_ports": [closed_port],
                    "connect_timeout_seconds": 1,
                },
                "capture": {"window_seconds": 0.05},
                "traffic": {
                    "max_concurrent_connections": 8,
                    "profiles": {
                        "network_a": {
                            "profile_name": "network_a",
                            "num_clients": 1,
                            "connection_rate_per_second": 1000,
                            "avg_connection_duration_seconds": 0.01,
                            "rejection_probability": 1,
                            "port_distribution": {open_port: 1},
                            "protocol_mix": {"tcp": 1},
                            "target_subnet": "127.0.0.0/8",
                            "seed": 7,
                        },
                    },
                },
            }
            with TemporaryDirectory() as directory:
                config_path = Path(directory) / "config.yaml"
                config_path.write_text(yaml.safe_dump(config))
                counts = run_clients(
                    "network_a",
                    duration_seconds=0.1,
                    seed=7,
                    config_path=config_path,
                )

            self.assertGreater(counts["events"], 0)
            self.assertEqual(counts["failed"], counts["events"])
            self.assertEqual(counts["outcome_mismatches"], 0)
            self.assertEqual(counts["IS_SCAN"], 0)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()