#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/namespaces.sh" "${1:-network_b}"
require_host
load_config
command -v iptables >/dev/null || { echo 'Install iptables.' >&2; exit 1; }
MAC_CLIENT_IF="$(mac_client_interface)"
[[ -n "$MAC_CLIENT_IF" ]] || { echo "No directly connected route for $MAC_CLIENT_SUBNET." >&2; exit 1; }
fail() { echo "FAIL: $*" >&2; exit 1; }
check_address() {
    ns_ip "$1" -o -4 address show dev "$2" | awk '{print $4}' | grep -Fxq "$3" || fail "$1: missing address $3 on $2"
    ns_ip "$1" -o link show dev "$2" | grep -q '<[^>]*UP[,>]' || fail "$1: $2 is down"
}
check_route() {
    ns_ip "$1" route show default | grep -Fq "default via $2 dev eth0" || fail "$1: incorrect default route"
}
for ns in "${NAMESPACES[@]}"; do ns_exists "$ns" || fail "Missing namespace $ns"; done
check_address "$CLIENT_NS" eth0 "$CLIENT_ADDRESS"
check_address "$GATEWAY_NS" client0 "$GATEWAY_CLIENT_ADDRESS"
check_address "$GATEWAY_NS" protected0 "$GATEWAY_PROTECTED_ADDRESS"
check_address "$GATEWAY_NS" "$GATEWAY_UPLINK_IF" "$GATEWAY_UPLINK_ADDRESS"
check_route "$CLIENT_NS" "$CLIENT_GATEWAY"
for subnet in "$CLIENT_SUBNET" "$PROTECTED_SUBNET"; do
    ns_ip "$GATEWAY_NS" route show | grep -Fq "$subnet " || fail "Gateway missing route to $subnet"
done
[[ "$(ip netns exec "$GATEWAY_NS" sysctl -n net.ipv4.ip_forward)" == 1 ]] || fail 'Gateway forwarding is disabled'
ip -o -4 address show dev "$HOST_UPLINK_IF" | awk '{print $4}' | grep -Fxq "$ROOT_UPLINK_ADDRESS" || fail "VM root namespace missing $ROOT_UPLINK_ADDRESS on $HOST_UPLINK_IF"
ip -o link show dev "$HOST_UPLINK_IF" | grep -q '<[^>]*UP[,>]' || fail "$HOST_UPLINK_IF is down"
ip -4 route show "$PROTECTED_SUBNET" | grep -Fq "via $GATEWAY_UPLINK_IP dev $HOST_UPLINK_IF" || fail 'VM root namespace missing route to protected subnet'
ns_ip "$GATEWAY_NS" route show "$MAC_CLIENT_SUBNET" | grep -Fq "via $ROOT_UPLINK_IP dev $GATEWAY_UPLINK_IF" || fail 'Gateway missing return route to Mac client subnet'
[[ "$(sysctl -n net.ipv4.ip_forward)" == 1 ]] || fail 'VM root namespace forwarding is disabled'
iptables -C FORWARD -i "$MAC_CLIENT_IF" -o "$HOST_UPLINK_IF" \
    -s "$MAC_CLIENT_SUBNET" -d "$PROTECTED_SUBNET" \
    -m comment --comment "$FIREWALL_TAG" -j ACCEPT 2>/dev/null || fail 'Missing scoped Mac-to-lab forwarding rule'
iptables -C FORWARD -i "$HOST_UPLINK_IF" -o "$MAC_CLIENT_IF" \
    -s "$PROTECTED_SUBNET" -d "$MAC_CLIENT_SUBNET" \
    -m conntrack --ctstate ESTABLISHED,RELATED \
    -m comment --comment "$FIREWALL_TAG" -j ACCEPT 2>/dev/null || fail 'Missing scoped return-traffic forwarding rule'
for i in 1 2 3; do
    ns="${SERVER_NAMES[$((i-1))]}"
    address_var="SERVER_${i}_ADDRESS"
    address="${!address_var}"
    check_address "$ns" eth0 "$address"
    check_route "$ns" "$SERVER_GATEWAY"
    ns_ip "$GATEWAY_NS" -o link show dev "server$i" | grep -q 'master protected0' || fail "server$i is not connected to protected0"
    ip netns exec "$CLIENT_NS" python3 - "${address%/*}" "$CONNECT_TIMEOUT" "${SERVER_PORTS[@]}" <<'PROBE'
import socket
import sys
import time
host, timeout = sys.argv[1], float(sys.argv[2])
for port in map(int, sys.argv[3:]):
    deadline = time.monotonic() + timeout
    while True:
        try:
            with socket.create_connection((host, port), timeout=timeout) as conn:
                conn.settimeout(timeout)
                payload = b"markov-nids verification"
                conn.sendall(payload)
                received = b""
                while len(received) < len(payload):
                    chunk = conn.recv(len(payload) - len(received))
                    if not chunk:
                        raise RuntimeError("Service closed before echoing the probe")
                    received += chunk
                assert received == payload, "Unexpected TCP service response"
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.1)
    print(f"PASS: client -> {host}:{port}")
PROBE
done
echo "PASS: $NETWORK namespaces, addresses, routes, forwarding, firewall, and TCP connectivity."
echo "The Mac is the Network A client. Add a route for $PROTECTED_SUBNET via the VM's Shared Network address, then test the Network B servers."
