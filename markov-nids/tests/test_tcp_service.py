import socket
import unittest

from network.tcp_service import start_servers


class TCPServiceTests(unittest.TestCase):
    def test_each_listener_accepts_and_echoes_tcp(self):
        servers = start_servers([0, 0])
        try:
            self.assertEqual(len({server.server_address[1] for server in servers}), 2)
            for server in servers:
                with socket.create_connection(("127.0.0.1", server.server_address[1]), timeout=2) as client:
                    client.sendall(b"listener test")
                    self.assertEqual(client.recv(64), b"listener test")
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()