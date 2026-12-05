"""Training entry points for Markov calibration."""

from __future__ import annotations

from typing import Iterable

from markov.model import MarkovModel, fit_markov_model


def train_markov_model(states: Iterable, alpha: float = 1.0, num_states: int = 81) -> MarkovModel:
    """Train and return a Markov model from a benign state sequence."""
    return fit_markov_model(states, alpha=alpha, num_states=num_states)


def learn_markov_model(states: Iterable, alpha: float = 1.0, num_states: int = 81) -> MarkovModel:
    """Alias for training a Markov model from a benign state sequence."""
    return train_markov_model(states, alpha=alpha, num_states=num_states)


__all__ = [
    "train_markov_model",
    "learn_markov_model",
]


def main():
    import argparse
    from traffic.capture_config import DEFAULT_CONFIG
    from markov.pipeline import train_csv
    parser = argparse.ArgumentParser(description='Calibrate Markov from benign lab windows')
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--config', default=DEFAULT_CONFIG)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = train_csv(args.manifest, args.config, args.output)
    print(f"Saved {args.output}: {result['transition_count']} within-run transitions")


if __name__ == '__main__':
    main()
