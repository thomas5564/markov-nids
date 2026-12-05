

#!/usr/bin/env bash
# Shared helpers; source from the entry scripts.
NETWORK_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "$NETWORK_DIR/.." && pwd)"
NETWORK="${1:-network_b}"
case "$NETWORK" in
    network_a) PREFIX=mnids-a; HOST_UPLINK_IF=mna-up; OTHER_HOST_UPLINK_IF=mnb-up ;;
    network_b) PREFIX=mnids-b; HOST_UPLINK_IF=mnb-up; OTHER_HOST_UPLINK_IF=mna-up ;;
    *) echo "Usage: $0 [network_a|network_b]" >&2; exit 2 ;;
esac
GATEWAY_UPLINK_IF=uplink0
CLIENT_NS="$PREFIX-client"
GATEWAY_NS="$PREFIX-gateway"
SERVER_NAMES=("$PREFIX-server1" "$PREFIX-server2" "$PREFIX-server3")
NAMESPACES=("$CLIENT_NS" "$GATEWAY_NS" "${SERVER_NAMES[@]}")
NETWORK_STATE_DIR=/run/markov-nids
NETWORK_STATE_FILE="$NETWORK_STATE_DIR/$NETWORK.state"
GLOBAL_FORWARD_STATE="$NETWORK_STATE_DIR/ip_forward.original"
FIREWALL_TAG="markov-nids-$NETWORK"
require_host() {
    [[ "$(uname -s)" == Linux ]] || { echo 'Linux is required for network namespaces.' >&2; exit 1; }
    [[ "$EUID" == 0 ]] || { echo 'Run this script as root (sudo).' >&2; exit 1; }
    command -v ip >/dev/null || { echo 'Install iproute2.' >&2; exit 1; }
}
load_config() {
    command -v python3 >/dev/null || { echo 'Install Python 3 and requirements.txt.' >&2; exit 1; }
    local assignments
    assignments="$(python3 "$NETWORK_DIR/config.py" "$PROJECT_DIR/config.yaml" "$NETWORK")" || return
    eval "$assignments"
}
ns_exists() { ip netns list | awk '{print $1}' | awk -v ns="$1" '$0 == ns {found=1} END {exit !found}'; }
ns_ip() { local ns="$1"; shift; ip -n "$ns" "$@"; }
mac_client_interface() {
    ip -o -4 route show "$MAC_CLIENT_SUBNET" | awk -v subnet="$MAC_CLIENT_SUBNET" \
        '$1 == subnet {for (i = 1; i < NF; i++) if ($i == "dev") {print $(i + 1); exit}}'
}
