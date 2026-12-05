"""Load packet-capture and TCP-window settings from the project config."""

from pathlib import Path
import ipaddress
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"


def load_capture_settings(config_path: str | Path = DEFAULT_CONFIG) -> dict[str, Any]:
    config = yaml.safe_load(Path(config_path).read_text()) or {}
    settings = config.get("capture", {})
    if not isinstance(settings, dict):
        raise ValueError("The capture section in config.yaml must be a mapping")
    network = config.get("network", {})
    protected_address = network.get("gateway_protected_address")
    target_subnet = (
        str(ipaddress.ip_interface(protected_address).network)
        if protected_address
        else None
    )
    return {
        "interface": str(settings.get("interface", "uplink0")),
        "window_seconds": float(settings.get("window_seconds", 10.0)),
        "flow_timeout_seconds": float(settings.get("flow_timeout_seconds", 120.0)),
        "target_subnet": target_subnet,
    }
