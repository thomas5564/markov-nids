#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/namespaces.sh" "${1:-network_b}"
require_host
if [[ -f "$NETWORK_STATE_FILE" ]]; then
    mapfile -t state_values < "$NETWORK_STATE_FILE"
    mac_if="${state_values[0]:-}"
    mac_subnet="${state_values[1]:-}"
    protected_subnet="${state_values[2]:-}"
    gateway_uplink_ip="${state_values[3]:-}"
    if command -v iptables >/dev/null && [[ -n "$mac_if" && -n "$mac_subnet" && -n "$protected_subnet" ]]; then
        while iptables -C FORWARD -i "$mac_if" -o "$HOST_UPLINK_IF" \
            -s "$mac_subnet" -d "$protected_subnet" \
            -m comment --comment "$FIREWALL_TAG" -j ACCEPT 2>/dev/null; do
            iptables -D FORWARD -i "$mac_if" -o "$HOST_UPLINK_IF" \
                -s "$mac_subnet" -d "$protected_subnet" \
                -m comment --comment "$FIREWALL_TAG" -j ACCEPT
        done
        while iptables -C FORWARD -i "$HOST_UPLINK_IF" -o "$mac_if" \
            -s "$protected_subnet" -d "$mac_subnet" \
            -m conntrack --ctstate ESTABLISHED,RELATED \
            -m comment --comment "$FIREWALL_TAG" -j ACCEPT 2>/dev/null; do
            iptables -D FORWARD -i "$HOST_UPLINK_IF" -o "$mac_if" \
                -s "$protected_subnet" -d "$mac_subnet" \
                -m conntrack --ctstate ESTABLISHED,RELATED \
                -m comment --comment "$FIREWALL_TAG" -j ACCEPT
        done
    elif ! command -v iptables >/dev/null; then
        echo 'Warning: iptables is missing; cannot remove the managed forwarding rules.' >&2
    fi
    if [[ -n "$gateway_uplink_ip" && -n "$protected_subnet" ]]; then
        ip route del "$protected_subnet" via "$gateway_uplink_ip" dev "$HOST_UPLINK_IF" 2>/dev/null || true
    fi
    rm -f "$NETWORK_STATE_FILE"
fi

for ns in "${NAMESPACES[@]}"; do
    if ns_exists "$ns"; then
        pids="$(ip netns pids "$ns")"
        for pid in $pids; do kill "$pid" 2>/dev/null || true; done
        # Closing namespace processes ensures interfaces are released on deletion.
        for pid in $pids; do kill -KILL "$pid" 2>/dev/null || true; done
        ip netns delete "$ns"
    fi
done

ip link delete "$HOST_UPLINK_IF" 2>/dev/null || true
if ! ip link show dev "$OTHER_HOST_UPLINK_IF" >/dev/null 2>&1; then
    if [[ -f "$GLOBAL_FORWARD_STATE" ]]; then
        original_forward="$(cat "$GLOBAL_FORWARD_STATE")"
        sysctl -q -w "net.ipv4.ip_forward=$original_forward"
        rm -f "$GLOBAL_FORWARD_STATE"
    fi
fi
echo "Removed $NETWORK testbed."
