"""Markov transition model for benign traffic scoring.

The project models each 10-second window as a discretized 4-tuple state
``(connection_attempts, distinct_port_count, completed_handshakes, rejections)``.
The Markov model is trained only on benign traffic and is used to generate an
abnormality feature by evaluating how likely the current state is given the
previous state.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable, Sequence

from features.state_encoder import decode_state, encode_state


class MarkovModel:
    """Estimate smoothed transition probabilities between discretized states.

    Each transition probability follows the additive-smoothing estimator:

        P(S_t | S_{t-1}) = (count(S_{t-1}, S_t) + alpha) /
                          (count(S_{t-1}) + alpha * num_states)

    with alpha = 1 by default. The anomaly score is the negative log probability,
    so increasingly unlikely transitions produce larger abnormality values.
    """

    def __init__(self, alpha: float = 1.0, num_states: int = 81):
        if alpha <= 0:
            raise ValueError("alpha must be positive.")
        if num_states <= 0:
            raise ValueError("num_states must be positive.")
        self.alpha = float(alpha)
        self.num_states = int(num_states)
        self.transition_counts: dict[int, dict[int, int]] = defaultdict(dict)
        self.previous_totals: dict[int, int] = defaultdict(int)

    @staticmethod
    def _normalize_state(state: int | Sequence[int] | tuple[int, ...] | list[int]) -> tuple[int, int, int, int]:
        if isinstance(state, int):
            if not 0 <= state < 81:
                raise ValueError(f"Encoded state must be in [0, 80], got {state!r}.")
            return decode_state(state)
        if isinstance(state, (tuple, list)):
            if len(state) != 4:
                raise ValueError(f"State must contain exactly 4 values, got {state!r}.")
            values = tuple(int(value) for value in state)
            if any(value < 0 for value in values):
                raise ValueError(f"State values must be non-negative, got {state!r}.")
            return values
        raise ValueError(f"Unsupported state representation: {state!r}.")

    @staticmethod
    def _state_code(state: int | Sequence[int]) -> int:
        normalized = MarkovModel._normalize_state(state)
        return encode_state(normalized)

    def fit(self, states: Iterable[int | Sequence[int]]) -> "MarkovModel":
        """Train the model on a sequence of states.

        Each adjacent pair contributes one transition, with the state at index i
        serving as the previous state and index i + 1 as the current state.
        """
        state_list = list(states)
        if not state_list:
            return self

        for previous_state, current_state in zip(state_list, state_list[1:]):
            prev_code = self._state_code(previous_state)
            current_code = self._state_code(current_state)
            self.transition_counts[prev_code][current_code] = (
                self.transition_counts[prev_code].get(current_code, 0) + 1
            )
            self.previous_totals[prev_code] = self.previous_totals.get(prev_code, 0) + 1

        return self

    def transition_probability(self, previous_state: int | Sequence[int], current_state: int | Sequence[int]) -> float:
        """Return P(current | previous) with additive smoothing."""
        prev_code = self._state_code(previous_state)
        curr_code = self._state_code(current_state)

        count = self.transition_counts.get(prev_code, {}).get(curr_code, 0)
        total = self.previous_totals.get(prev_code, 0)
        denominator = total + self.alpha * self.num_states
        numerator = count + self.alpha
        return float(numerator / denominator)

    def score_transition(self, previous_state: int | Sequence[int], current_state: int | Sequence[int]) -> float:
        """Return the abnormality score for one state transition."""
        probability = self.transition_probability(previous_state, current_state)
        return -math.log(probability)

    def score_sequence(self, states: Sequence[int | Sequence[int]]) -> float:
        """Compute the average negative log-probability over a state sequence."""
        if len(states) < 2:
            return 0.0

        scores = [
            self.score_transition(previous_state, current_state)
            for previous_state, current_state in zip(states, states[1:])
        ]
        return float(sum(scores) / len(scores))

    def fit_from_sequence(self, states: Iterable[int | Sequence[int]]) -> "MarkovModel":
        return self.fit(states)


def fit_markov_model(states: Iterable[int | Sequence[int]], alpha: float = 1.0, num_states: int = 81) -> MarkovModel:
    model = MarkovModel(alpha=alpha, num_states=num_states)
    return model.fit(states)


def train_markov_model(states: Iterable[int | Sequence[int]], alpha: float = 1.0, num_states: int = 81) -> MarkovModel:
    return fit_markov_model(states, alpha=alpha, num_states=num_states)


__all__ = [
    "MarkovModel",
    "fit_markov_model",
    "train_markov_model",
]
