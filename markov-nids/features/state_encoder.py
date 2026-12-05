"""State encoding for 4-tuple Markov features.

Each feature is mapped to a ternary digit in the set {0, 1, 2}, where:
    0 = zero
    1 = one
    2 = multiple

The 4-tuple is then encoded into a reversible integer using base-3 positional
weighting, so the state space is exactly 3^4 = 81 states.
"""

STATE_DIGIT_BASE = 3
STATE_COMPONENTS = 4
STATE_WEIGHTS = (27, 9, 3, 1)


def discretize_value(value: int) -> int:
    """Convert a raw feature count into a canonical state digit."""
    if value < 0:
        raise ValueError(f"Feature count must be non-negative, got {value!r}.")
    if value == 0:
        return 0
    if value == 1:
        return 1
    return 2


def encode_state(state: tuple[int, ...] | list[int]) -> int:
    """Encode a four-feature state into a deterministic reversible integer.

    The runtime contract still requires exactly four feature values; this wider
    annotation keeps static type checking happy for validation tests that pass an
    intentionally invalid tuple before the function raises ValueError.
    """
    if not isinstance(state, (tuple, list)):
        raise ValueError("State must be a tuple or list of feature values.")
    if len(state) != STATE_COMPONENTS:
        raise ValueError(f"State must contain exactly {STATE_COMPONENTS} values.")

    digits = []
    for raw_value in state:
        if not isinstance(raw_value, int):
            raise ValueError(f"State values must be integers, got {raw_value!r}.")
        digits.append(discretize_value(raw_value))

    encoded = 0
    for weight, digit in zip(STATE_WEIGHTS, digits):
        encoded += digit * weight
    return encoded


def decode_state(code: int) -> tuple[int, int, int, int]:
    """Reverse the base-3 encoding back to the original 4-tuple state."""
    if not isinstance(code, int):
        code = int(code)
    if code < 0 or code >= STATE_DIGIT_BASE ** STATE_COMPONENTS:
        raise ValueError(
            f"Encoded state must be between 0 and {STATE_DIGIT_BASE ** STATE_COMPONENTS - 1}."
        )

    remaining = code
    digits = []
    for weight in STATE_WEIGHTS:
        digit, remaining = divmod(remaining, weight)
        digits.append(digit)
    return tuple(digits)
