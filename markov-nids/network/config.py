"""Validate testbed configuration and emit safely quoted shell assignments."""
import ipaddress
import shlex
import sys
from pathlib import Path
import yaml

cfg = yaml.safe_load(Path(sys.argv[1]).read_text())["network"]
client = ipaddress.IPv4Interface(cfg["client_address"])
gc = ipaddress.IPv4Interface(cfg["gateway_client_address"])
gp = ipaddress.IPv4Interface(cfg["gateway_protected_address"])
servers = [ipaddress.IPv4Interface(s) for s in cfg["server_addresses"]]
server_ports = [int(port) for port in cfg["server_ports"]]
closed_server_ports = [int(port) for port in cfg.get("closed_server_ports", [])]
mac_client = ipaddress.IPv4Network(cfg["mac_client_subnet"], strict=False)
uplink_root = ipaddress.IPv4Interface(cfg[f"{sys.argv[2]}_uplink_root_address"])
uplink_gateway = ipaddress.IPv4Interface(cfg[f"{sys.argv[2]}_uplink_gateway_address"])
assert len(servers) == 3, "Exactly three servers are required"
assert server_ports and len(set(server_ports)) == len(server_ports), "Server ports must be non-empty and unique"
assert all(1 <= port <= 65535 for port in server_ports + closed_server_ports)
assert len(set(closed_server_ports)) == len(closed_server_ports), "Closed server ports must be unique"
assert not set(server_ports) & set(closed_server_ports), "Open and closed server ports must not overlap"
assert client.network == gc.network and gc.network != gp.network
assert all(s.network == gp.network for s in servers)
assert uplink_root.network == uplink_gateway.network, "Uplink addresses must share a subnet"
assert uplink_root.network.prefixlen == 30, "Use a dedicated /30 point-to-point uplink"
networks = [client.network, gp.network, mac_client, uplink_root.network]
assert all(not left.overlaps(right) for i, left in enumerate(networks)
           for right in networks[i + 1:]), "Client, protected, host, and uplink subnets must not overlap"
addresses = [client, gc, gp, *servers]
addresses.extend([uplink_root, uplink_gateway])
assert len({a.ip for a in addresses}) == 8, "Addresses must be unique"
assert all(a.ip not in (a.network.network_address, a.network.broadcast_address) for a in addresses)
assert uplink_root.ip != uplink_gateway.ip
assert uplink_root.ip not in (uplink_root.network.network_address, uplink_root.network.broadcast_address)
assert uplink_gateway.ip not in (uplink_gateway.network.network_address, uplink_gateway.network.broadcast_address)
timeout = float(cfg["connect_timeout_seconds"])
assert server_ports and len(set(server_ports)) == len(server_ports), "Server ports must be non-empty and unique"
assert all(1 <= port <= 65535 for port in server_ports), "Server ports must be between 1 and 65535"
assert timeout > 0
values = dict(CLIENT_ADDRESS=client, GATEWAY_CLIENT_ADDRESS=gc,
              GATEWAY_PROTECTED_ADDRESS=gp, CLIENT_GATEWAY=gc.ip,
              SERVER_GATEWAY=gp.ip, CLIENT_SUBNET=gc.network,
              PROTECTED_SUBNET=gp.network, CONNECT_TIMEOUT=timeout)
values.update(MAC_CLIENT_SUBNET=mac_client,
              MAC_CLIENT_PROBE_IP=mac_client.network_address + 1,
              ROOT_UPLINK_ADDRESS=uplink_root,
              ROOT_UPLINK_IP=uplink_root.ip,
              GATEWAY_UPLINK_ADDRESS=uplink_gateway,
              GATEWAY_UPLINK_IP=uplink_gateway.ip,
              UPLINK_SUBNET=uplink_root.network)
values.update({f"SERVER_{i}_ADDRESS": s for i, s in enumerate(servers, 1)})
for key, value in values.items():
    print(f"{key}={shlex.quote(str(value))}")
print(f"SERVER_PORTS=({' '.join(str(port) for port in server_ports)})")
print(f"CLOSED_SERVER_PORTS=({' '.join(str(port) for port in closed_server_ports)})")
