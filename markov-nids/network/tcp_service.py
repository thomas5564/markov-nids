"""Persistent threaded TCP echo service for the namespace testbed."""
import socketserver
import sys
import threading

class EchoHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(10)
        try:
            while True:
                data = self.request.recv(4096)
                if not data:
                    return
                self.request.sendall(data)
        except (TimeoutError, ConnectionError):
            pass

class EchoServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_servers(ports):
    """Bind a threaded TCP echo listener to each configured port."""
    servers = [EchoServer(("0.0.0.0", int(port)), EchoHandler) for port in ports]
    if not servers:
        raise ValueError("At least one TCP port is required")
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    return servers


if __name__ == "__main__":
    servers = start_servers(sys.argv[1:])
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
