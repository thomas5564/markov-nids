#!/usr/bin/env bash
set -euo pipefail # run the script in strict mode. dont fail silently.
# Load shared names/config helpers. For the Mac-client/Ubuntu-server layout,
# Network B is the default profile hosted by this VM.
source "$(dirname -- "$0")/namespaces.sh" "${1:-network_b}" #run namespaces.sh
require_host
load_config

# Check prerequisites and identify the Ubuntu interface/IP on UTM's subnet.
# The host needs this interface as the next hop for the temporary Mac route.
command -v iptables >/dev/null || { echo 'Install iptables.' >&2; exit 1; }
MAC_CLIENT_IF="$(mac_client_interface)"
[[ -n "$MAC_CLIENT_IF" ]] || {
    echo "No directly connected route for $MAC_CLIENT_SUBNET; set network.mac_client_subnet in config.yaml to the Mac/UTM Shared subnet." >&2
    exit 1
}

HOST_VM_IP="$(ip -o -4 route get "$MAC_CLIENT_PROBE_IP" | awk '{for (i = 1; i <= NF; i++) if ($i == "src") {print $(i + 1); exit}}')"
[[ -n "$HOST_VM_IP" ]] || { echo "Could not determine the VM address on $MAC_CLIENT_SUBNET." >&2; exit 1; }

# Confirm the TCP service dependency before removing/rebuilding an existing lab.
python3 -c 'import socketserver'  # Check dependencies before replacing an existing testbed.
bash "$NETWORK_DIR/teardown.sh" "$NETWORK"

# A and B currently use the same protected IP subnet, so their uplinks cannot
# both be active at once without ambiguous host routing.
if ip link show dev "$OTHER_HOST_UPLINK_IF" >/dev/null 2>&1; then
    echo 'Only one Mac-routed testbed can be active: Network A and B share the same protected subnet. Tear down the other network first.' >&2
    exit 1
fi

# Save only the information teardown needs to remove this profile's firewall
# rules and route. Preserve the VM's pre-testbed forwarding value once.
mkdir -p "$NETWORK_STATE_DIR"
chmod 700 "$NETWORK_STATE_DIR"
printf '%s\n%s\n%s\n%s\n' "$MAC_CLIENT_IF" "$MAC_CLIENT_SUBNET" "$PROTECTED_SUBNET" "$GATEWAY_UPLINK_IP" > "$NETWORK_STATE_FILE"
chmod 600 "$NETWORK_STATE_FILE"
# On any setup error, remove the partially created testbed and owned host state.
trap 'bash "$NETWORK_DIR/teardown.sh" "$NETWORK" >&2' ERR

# Create isolated client, gateway, and three server namespaces; loopback is
# brought up explicitly because new namespaces start with it down.
for ns in "${NAMESPACES[@]}"; do
    ip netns add "$ns"
    ns_ip "$ns" link set lo up
done

# Connect the namespace smoke-test client to the gateway and give it a default
# route through the gateway's client-facing address.
ns_ip "$CLIENT_NS" link add eth0 type veth peer name client0 netns "$GATEWAY_NS"
ns_ip "$CLIENT_NS" address add "$CLIENT_ADDRESS" dev eth0
ns_ip "$CLIENT_NS" link set eth0 up
ns_ip "$CLIENT_NS" route add default via "$CLIENT_GATEWAY"
ns_ip "$GATEWAY_NS" address add "$GATEWAY_CLIENT_ADDRESS" dev client0
ns_ip "$GATEWAY_NS" link set client0 up

# The protected-subnet bridge connects all three server-side veth peers and
# holds the gateway's address on that subnet.
ns_ip "$GATEWAY_NS" link add protected0 type bridge
ns_ip "$GATEWAY_NS" address add "$GATEWAY_PROTECTED_ADDRESS" dev protected0
ns_ip "$GATEWAY_NS" link set protected0 up

# Attach each server namespace to the protected bridge and route server replies
# through the gateway. The host-side peer names are unique per server.
for i in 1 2 3; do
    ns="${SERVER_NAMES[$((i-1))]}"
    address_var="SERVER_${i}_ADDRESS"
    ns_ip "$ns" link add eth0 type veth peer name "server$i" netns "$GATEWAY_NS" #link serverx to gateway with veth cable 
    ns_ip "$ns" address add "${!address_var}" dev eth0 #add address variable of server into name space
    ns_ip "$ns" link set eth0 up #activate the veth
    ns_ip "$ns" route add default via "$SERVER_GATEWAY" #default input is server gateway
    ns_ip "$GATEWAY_NS" link set "server$i" master protected0
    ns_ip "$GATEWAY_NS" link set "server$i" up
done

# Add the routed uplink from Ubuntu's root namespace into this gateway. The Mac
# sends protected-subnet traffic to Ubuntu; Ubuntu sends it across this veth.
ip link add "$HOST_UPLINK_IF" type veth peer name "$GATEWAY_UPLINK_IF" netns "$GATEWAY_NS"
ip address add "$ROOT_UPLINK_ADDRESS" dev "$HOST_UPLINK_IF"
ip link set "$HOST_UPLINK_IF" up
ns_ip "$GATEWAY_NS" address add "$GATEWAY_UPLINK_ADDRESS" dev "$GATEWAY_UPLINK_IF"
ns_ip "$GATEWAY_NS" link set "$GATEWAY_UPLINK_IF" up
ip route add "$PROTECTED_SUBNET" via "$GATEWAY_UPLINK_IP" dev "$HOST_UPLINK_IF"
# Return packets use the reverse path back through Ubuntu to the Mac's subnet.
ns_ip "$GATEWAY_NS" route add "$MAC_CLIENT_SUBNET" via "$ROOT_UPLINK_IP" dev "$GATEWAY_UPLINK_IF"

# Enable forwarding in Ubuntu while remembering its original setting so
# teardown can restore it. The gateway namespace has its own forwarding flag.
if [[ ! -f "$GLOBAL_FORWARD_STATE" ]]; then
    sysctl -n net.ipv4.ip_forward > "$GLOBAL_FORWARD_STATE"
    chmod 600 "$GLOBAL_FORWARD_STATE"
fi
sysctl -q -w net.ipv4.ip_forward=1

# Restrict host forwarding to Mac-subnet -> protected-subnet traffic and
# established/related replies; comment tags let teardown find these exact rules.
iptables -I FORWARD 1 -i "$MAC_CLIENT_IF" -o "$HOST_UPLINK_IF" \
    -s "$MAC_CLIENT_SUBNET" -d "$PROTECTED_SUBNET" \
    -m comment --comment "$FIREWALL_TAG" -j ACCEPT
iptables -I FORWARD 1 -i "$HOST_UPLINK_IF" -o "$MAC_CLIENT_IF" \
    -s "$PROTECTED_SUBNET" -d "$MAC_CLIENT_SUBNET" \
    -m conntrack --ctstate ESTABLISHED,RELATED \
    -m comment --comment "$FIREWALL_TAG" -j ACCEPT

# Enable routing inside the testbed gateway and start TCP echo listeners on all
# configured ports in each server namespace.
ip netns exec "$GATEWAY_NS" sysctl -q -w net.ipv4.ip_forward=1
for ns in "${SERVER_NAMES[@]}"; do
    ip netns exec "$ns" python3 "$NETWORK_DIR/tcp_service.py" "${SERVER_PORTS[@]}" </dev/null >/dev/null 2>&1 &
done

# Verify internal client-to-server connectivity and all configured routes before
# declaring setup successful. Remove the failure cleanup trap only on success.
bash "$NETWORK_DIR/verify.sh" "$NETWORK"
trap - ERR
echo "Ready: $NETWORK. Capture internal-client traffic on $GATEWAY_NS/client0 or Mac-routed traffic on $GATEWAY_NS/$GATEWAY_UPLINK_IF."
echo "On the Mac (Network A client), add the route with: sudo route -n add -net $PROTECTED_SUBNET $HOST_VM_IP"
