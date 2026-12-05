"""Deterministic benign-traffic profile generation for Network A and Network B.

The generator is designed as a stream: callers can iterate indefinitely until
stopped, with the rate, duration, protocol mix, and rejection probability all
controlled by the selected network profile.
"""

from __future__ import annotations

import random
import socket
import math
import time
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"


class WindowTrafficSchedule:
    """Seeded traffic state shared by all clients within each capture window."""

    def __init__(
        self,
        profile: Mapping[str, Any],
        *,
        window_seconds: float,
        seed: int,
        start_timestamp: float,
    ) -> None:
        if window_seconds <= 0:
            raise ValueError("window_seconds must be greater than zero")
        self.window_seconds = float(window_seconds)
        self.seed = int(seed)
        self.start_timestamp = float(start_timestamp)
        self.probabilities = {
            str(state): float(weight)
            for state, weight in profile.get("window_state_probabilities", {"normal": 1.0}).items()
        }
        self.rate_multipliers = {
            str(state): float(multiplier)
            for state, multiplier in profile.get("window_rate_multipliers", {"normal": 1.0}).items()
        }
        self.port_pools = {
            str(state): [int(port) for port in ports]
            for state, ports in profile.get(
                "window_port_pools",
                {state: list(profile.get("port_distribution", {})) for state in self.probabilities},
            ).items()
        }
        states = set(self.probabilities)
        if not states or states != set(self.rate_multipliers) or states != set(self.port_pools):
            raise ValueError("Window probabilities, rate multipliers, and port pools must define identical states")
        if any(weight < 0 for weight in self.probabilities.values()) or sum(self.probabilities.values()) <= 0:
            raise ValueError("Window state probabilities must be non-negative with a positive total")
        if any(multiplier < 0 for multiplier in self.rate_multipliers.values()):
            raise ValueError("Window rate multipliers must be non-negative")
        available_ports = {int(port) for port in profile.get("port_distribution", {})}
        if any(not ports or not set(ports) <= available_ports for ports in self.port_pools.values()):
            raise ValueError("Every window port pool must be non-empty and contained in port_distribution")
        self._states_by_index: dict[int, str] = {}

    def window_index(self, timestamp: float) -> int:
        """Return the capture-aligned window index relative to this run."""
        return max(0, math.floor((float(timestamp) - self.start_timestamp) / self.window_seconds))

    def state_for_timestamp(self, timestamp: float) -> str:
        """Return a deterministic, shared state for the timestamp's window."""
        index = self.window_index(timestamp)
        if index not in self._states_by_index:
            state_rng = random.Random(self.seed + index * 1_000_003)
            states = list(self.probabilities)
            self._states_by_index[index] = state_rng.choices(
                states,
                weights=[self.probabilities[state] for state in states],
                k=1,
            )[0]
        return self._states_by_index[index]

    def settings_for_timestamp(self, timestamp: float) -> dict[str, Any]:
        """Return the selected state's rate and active destination ports."""
        state = self.state_for_timestamp(timestamp)
        return {
            "state": state,
            "rate_multiplier": self.rate_multipliers[state],
            "active_ports": self.port_pools[state],
        }

    def next_boundary(self, timestamp: float) -> float:
        """Return the next window boundary, measured from the run start."""
        elapsed = max(0.0, float(timestamp) - self.start_timestamp)
        index = math.floor(elapsed / self.window_seconds)
        return self.start_timestamp + (index + 1) * self.window_seconds

    @property
    def states_used(self) -> dict[int, str]:
        """Return a copy of the window-index to selected-state mapping."""
        return dict(self._states_by_index)


class Client:
    """A single benign-traffic client with its own seeded event generator."""

    def __init__(
        self,
        profile: dict[str, Any],
        client_id: int,
        *,
        stop_after: float | None = None,
        schedule: WindowTrafficSchedule | None = None,
    ) -> None:
        self.profile = dict(profile)
        self.client_id = int(client_id)
        self.stop_after = stop_after
        self.schedule = schedule
        self.rejection_probability = float(self.profile.get("rejection_probability", 0.0))
        if not 0.0 <= self.rejection_probability <= 1.0:
            raise ValueError("rejection_probability must be between zero and one")
        self.closed_ports = [int(port) for port in self.profile.get("closed_ports", [])]
        if self.rejection_probability > 0 and not self.closed_ports:
            raise ValueError("closed_ports must be configured when rejection_probability is positive")
        self.rng = random.Random(int(self.profile["seed"]) + self.client_id * 9973)
        self.event_index = 0
        self.generator = self._generate_connections()

    def _generate_connections(self) -> Iterator[dict[str, Any]]:
        """Yield connection-level events forever unless stopped."""
        start_time = time.monotonic()
        deadline = start_time + self.stop_after if self.stop_after is not None else None
        base_rate = float(self.profile.get("connection_rate_per_second", 1.0))
        all_ports = self.profile.get("port_distribution", {})
        protocols = self.profile.get("protocol_mix", {})
        target_subnet = self.profile.get("target_subnet", "10.64.0.0/24")

        while self.stop_after is None or (time.monotonic() - start_time) < self.stop_after:
            now = time.time()
            settings = self.schedule.settings_for_timestamp(now) if self.schedule else {
                "state": "normal",
                "rate_multiplier": 1.0,
                "active_ports": list(all_ports),
            }
            rate = base_rate * float(settings["rate_multiplier"])
            interarrival = self.rng.expovariate(rate) if rate > 0 else math.inf
            wait_seconds = interarrival
            crosses_window = False
            if self.schedule is not None:
                until_boundary = max(0.0, self.schedule.next_boundary(now) - now)
                if until_boundary < wait_seconds:
                    wait_seconds = until_boundary
                    crosses_window = True
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or wait_seconds >= remaining:
                    if remaining > 0:
                        time.sleep(remaining)
                    return
            time.sleep(wait_seconds)
            if crosses_window:
                continue

            event_timestamp = time.time()
            event_settings = (
                self.schedule.settings_for_timestamp(event_timestamp)
                if self.schedule
                else settings
            )
            active_weights = {
                port: weight
                for port, weight in all_ports.items()
                if int(port) in event_settings["active_ports"]
            }
            rejection_intended = self.rng.random() < self.rejection_probability
            if rejection_intended:
                port = self.rng.choice(self.closed_ports)
            else:
                port = _weighted_choice(self.rng, active_weights)
            protocol = _weighted_choice(self.rng, protocols)
            duration_seconds = max(
                0.1,
                self.rng.expovariate(
                    1.0 / max(float(self.profile.get("avg_connection_duration_seconds", 1.0)), 1e-6)
                ),
            )
            success = not rejection_intended

            yield {
                "event_id": self.event_index,
                "client_id": self.client_id,
                "network": self.profile.get("profile_name", "unknown"),
                "timestamp": event_timestamp,
                "destination_port": int(port),
                "protocol": protocol,
                "target_subnet": target_subnet,
                "duration_seconds": duration_seconds,
                "success": success,
                "rejection_intended": rejection_intended,
                "traffic_state": event_settings["state"],
                "IS_SCAN": 0,
            }
            self.event_index += 1

    def generate_connection(self) -> dict[str, Any]:
        """Generate the next benign connection event for this client."""
        return next(self.generator)

    def next_event(self) -> dict[str, Any]:
        """Alias for generate_connection for convenience."""
        return self.generate_connection()

    def connect(self, event: Mapping[str, Any], destination_ip: str, timeout: float) -> bool:
        """Open a TCP session for an event and hold it for its modeled duration.

        The destination host must run the project's raw TCP echo service. The
        event's protocol value is descriptive; this method does not negotiate
        HTTP, HTTPS, SSH, or FTP.
        """
        address = (destination_ip, int(event["destination_port"]))
        payload = f"client={self.client_id} event={event['event_id']}\n".encode()
        try:
            with socket.create_connection(address, timeout=timeout) as connection:
                end_time = time.monotonic() + max(0.0, float(event["duration_seconds"]))
                connection.settimeout(timeout)
                while True:
                    remaining = end_time - time.monotonic()
                    if remaining <= 0:
                        return True
                    connection.sendall(payload)
                    received = bytearray()
                    while len(received) < len(payload):
                        chunk = connection.recv(len(payload) - len(received))
                        if not chunk:
                            return False
                        received.extend(chunk)
                    if bytes(received) != payload:
                        return False
                    time.sleep(min(5.0, remaining))
        except OSError:
            return False


def load_benign_profiles(config_path: str | Path = DEFAULT_CONFIG) -> dict[str, dict[str, Any]]:
    """Load the benign traffic profiles defined in config.yaml."""
    config = yaml.safe_load(Path(config_path).read_text()) or {}
    traffic = config.get("traffic", {})
    profiles = traffic.get("profiles", {})
    if not isinstance(profiles, dict):
        raise ValueError("The traffic.profiles section in config.yaml must be a mapping.")
    closed_ports = config.get("network", {}).get("closed_server_ports", [])
    return {
        name: {**dict(profile), "closed_ports": list(closed_ports)}
        for name, profile in profiles.items()
    }


def sample_profile(
    network_name: str,
    *,
    seed: int | None = None,
    num_clients: int | None = None,
    config_path: str | Path = DEFAULT_CONFIG,
) -> dict[str, Any]:
    """Return a profile for the requested network, optionally overriding its seed."""
    profiles = load_benign_profiles(config_path)
    try:
        profile = dict(profiles[network_name])
    except KeyError as exc:  # pragma: no cover - exercised by explicit caller errors
        raise KeyError(f"Unknown benign profile: {network_name!r}") from exc

    if seed is not None:
        profile["seed"] = int(seed)
    else:
        profile.setdefault("seed", 0)

    if num_clients is not None:
        profile["num_clients"] = int(num_clients)
    else:
        profile.setdefault("num_clients", 1)
    return profile


def _weighted_choice(rng: random.Random, weights: dict[str, float] | Sequence[float], values: Sequence[str] | None = None):
    """Sample a value from a weight map or sequence."""
    if isinstance(weights, dict):
        values = list(weights.keys())
        weight_values = [float(value) for value in weights.values()]
        return rng.choices(values, weights=weight_values, k=1)[0]
    if values is None:
        raise ValueError("A values sequence is required when weights are passed as a sequence.")
    return rng.choices(values, weights=[float(weight) for weight in weights], k=1)[0]


def _client_stream(
    network_name: str,
    client_id: int,
    profile: dict[str, Any],
    *,
    stop_after: float | None = None,
    tick_seconds: float = 0.1,
    start_offset: float = 0.0,
) -> Iterator[dict[str, Any]]:
    """Yield events for a single client as a deterministic stream."""
    client = Client(profile, client_id, stop_after=stop_after)
    while True:
        event = client.generate_connection()
        if stop_after is not None and event["timestamp"] > time.time() + stop_after:
            break
        yield event
        if tick_seconds > 0:
            time.sleep(tick_seconds)


def iter_benign_events(
    network_name: str,
    *,
    seed: int | None = None,
    stop_after: float | None = None,
    tick_seconds: float = 0.1,
    num_clients: int | None = None,
    config_path: str | Path = DEFAULT_CONFIG,
) -> Iterator[dict[str, Any]]:
    """Yield benign events from a configurable number of client streams."""
    profile = sample_profile(network_name, seed=seed, num_clients=num_clients, config_path=config_path)
    client_count = max(1, int(profile.get("num_clients", 1)))

    clients: list[Iterator[dict[str, Any]]] = []
    for client_id in range(client_count):
        offset = client_id * 0.05
        clients.append(
            _client_stream(
                network_name,
                client_id,
                profile,
                stop_after=stop_after,
                tick_seconds=tick_seconds,
                start_offset=offset,
            )
        )

    while True:
        active = False
        for client_id, client_stream in enumerate(clients):
            try:
                event = next(client_stream)
                active = True
                yield event
            except StopIteration:
                continue
        if not active:
            break


def generate_benign_events(
    network_name: str,
    *,
    count: int = 10,
    seed: int | None = None,
    num_clients: int = 1,
    config_path: str | Path = DEFAULT_CONFIG,
) -> list[dict[str, Any]]:
    """Convenience helper for finite, testable generations from the aggregate stream."""
    events: list[dict[str, Any]] = []
    for event in iter_benign_events(
        network_name,
        seed=seed,
        stop_after=None,
        num_clients=num_clients,
        config_path=config_path,
    ):
        events.append(event)
        if len(events) >= max(1, count):
            break
    return events


__all__ = [
    "Client",
    "DEFAULT_CONFIG",
    "WindowTrafficSchedule",
    "generate_benign_events",
    "iter_benign_events",
    "load_benign_profiles",
    "sample_profile",
]
