"""Convenience functions for computing Markov abnormality scores."""

from __future__ import annotations

from typing import Sequence

from markov.model import MarkovModel


def score_transition(model: MarkovModel, previous_state, current_state) -> float:
    """Score a single transition using the trained Markov model."""
    return model.score_transition(previous_state, current_state)


def score_sequence(model: MarkovModel, states: Sequence) -> float:
    """Average negative log-probability over the sequence of states."""
    return model.score_sequence(states)


def score_window(model: MarkovModel, previous_state, current_state) -> float:
    """Alias for a single transition abnormality score."""
    return score_transition(model, previous_state, current_state)


def markov_abnormality(model: MarkovModel, states: Sequence) -> float:
    """Return the Markov abnormality score for a sequence."""
    return score_sequence(model, states)


__all__ = [
    "score_transition",
    "score_sequence",
    "score_window",
    "markov_abnormality",
]


def main():
    import argparse
    from markov.pipeline import augment_csv
    parser = argparse.ArgumentParser(description='Append calibrated Markov scores to lab windows')
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--model', required=True)
    parser.add_argument('--output', required=True, help='New augmented .json dataset manifest')
    args = parser.parse_args()
    augment_csv(args.manifest, args.model, args.output)
    print(f'Saved augmented dataset: {args.output}')


if __name__ == '__main__':
    main()
