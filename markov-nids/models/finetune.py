"""Adapt a fresh copy of an A model, preserving its fitted feature scaler."""
import copy
import math

import numpy as np


def select_rows(labels, fractions, seed, strategy='random', window_starts=None, window_seconds=None):
    """Seeded, nested floor(fraction * N) subsets, without replacement.

    Random sampling is label-independent. Balanced sampling alternates classes.
    Contiguous balanced sampling picks unbroken time blocks (see contiguous_blocks).
    The runner skips empty subsets and balanced subsets containing only one row.
    """
    labels = np.asarray(labels)
    if labels.ndim != 1 or not len(labels) or not set(labels.tolist()) <= {0, 1}:
        raise ValueError('Expected a nonempty binary adaptation label vector')
    if any(not math.isfinite(f) or not 0 <= f <= 1 for f in fractions) or len(set(fractions)) != len(fractions):
        raise ValueError('Fractions must be unique finite values in [0, 1]')
    rng = np.random.default_rng(seed)
    if strategy == 'contiguous_balanced':
        return contiguous_blocks(labels, fractions, rng, window_starts, window_seconds)
    if strategy == 'random':
        order = rng.permutation(len(labels))
    elif strategy == 'balanced':
        maximum = max((int(math.floor(f*len(labels))) for f in fractions), default=0)
        negative = rng.permutation(np.flatnonzero(labels==0))
        positive = rng.permutation(np.flatnonzero(labels==1))
        # Alternation gives nested, unique, balanced prefixes. An odd-sized
        # subset has one extra benign row; never duplicate minority examples.
        if len(negative) < (maximum+1)//2 or len(positive) < maximum//2:
            raise ValueError('Insufficient unique examples for balanced subsets; collect more adaptation data')
        order = np.empty(maximum,dtype=int)
        order[::2] = negative[:(maximum+1)//2]
        order[1::2] = positive[:maximum//2]
    else:
        raise ValueError('Unknown adaptation sampling strategy')
    return {f: order[:int(math.floor(f * len(labels)))] for f in fractions}


def contiguous_blocks(labels, fractions, rng, window_starts, window_seconds):
    """Nested blocks of consecutive windows with ceil(n/2) benign and floor(n/2) scan rows.

    The largest block is drawn uniformly from all valid starts; each smaller block
    is drawn from the valid starts inside the next larger one. A block never spans
    a gap in window_starts. No valid block raises instead of relaxing balance.
    """
    starts = np.asarray(window_starts, dtype=float) if window_starts is not None else None
    if starts is None or starts.shape != labels.shape or not window_seconds or window_seconds <= 0:
        raise ValueError('Contiguous sampling requires window_starts per row and positive window_seconds')
    steps = np.diff(starts)
    if (steps <= 0).any():
        raise ValueError('Contiguous sampling requires rows in increasing time order')
    segment = np.r_[0, np.cumsum(~np.isclose(steps, window_seconds))]
    scans = np.r_[0, np.cumsum(labels)]
    subsets, low, high = {}, 0, len(labels)
    for fraction in sorted(fractions, reverse=True):
        n = int(math.floor(fraction * len(labels)))
        if n == 0:
            subsets[fraction] = np.empty(0, dtype=int)
            continue
        valid = [s for s in range(low, high - n + 1)
                 if segment[s] == segment[s + n - 1] and scans[s + n] - scans[s] == n // 2]
        if not valid:
            raise ValueError(f'No contiguous balanced block of {n} rows; collect more adaptation data')
        low = int(rng.choice(valid))
        high = low + n
        subsets[fraction] = np.arange(low, high)
    return {f: subsets[f] for f in fractions}


def finetune(model, x, labels, indices, *, epochs, learning_rate_multiplier, seed, exploratory=False):
    """Five-epoch constant-SGD continuation, without scaler fitting.

    The SGD optimizer caches its active rate separately from sklearn's estimator
    parameter. Set both to avoid silently continuing at the original rate.
    This is deliberately restricted to the project's no-momentum constant SGD.
    """
    if (epochs != 5 or not math.isfinite(learning_rate_multiplier) or learning_rate_multiplier <= 0
            or (learning_rate_multiplier != .1 and not exploratory)):
        raise ValueError('Protocol requires five epochs at 0.1 times original learning rate')
    if not model.fitted:
        raise ValueError('Source model must be fitted')
    adapted = copy.deepcopy(model)
    indices = np.asarray(indices)
    if indices.ndim != 1 or indices.dtype.kind not in 'iu' or len(set(indices.tolist())) != len(indices):
        raise ValueError('Indices must be a unique integer vector')
    labels = np.asarray(labels)
    if labels.ndim != 1 or len(labels) != len(x) or not set(labels.tolist()) <= {0, 1}:
        raise ValueError('Expected matching binary labels')
    if (indices < 0).any() or (indices >= len(labels)).any():
        raise ValueError('Adaptation index out of range')
    if not len(indices):
        return adapted, []
    classifier = adapted.classifier
    if classifier.solver != 'sgd' or classifier.learning_rate != 'constant' or classifier.momentum != 0:
        raise ValueError('Fine-tuning supports only no-momentum constant SGD')
    rate = model.settings['learning_rate'] * learning_rate_multiplier
    classifier.set_params(learning_rate_init=rate, random_state=seed,
                          batch_size=min(model.settings['batch_size'], len(indices)))
    if not hasattr(classifier, '_optimizer') or not hasattr(classifier._optimizer, 'learning_rate'):
        raise ValueError('Unsupported sklearn optimizer state')
    classifier._optimizer.learning_rate = rate
    classifier._optimizer.learning_rate_init = rate
    scaled = adapted.scaler.transform(adapted._matrix(np.asarray(x)[indices]))
    losses = []
    for _ in range(epochs):
        classifier.partial_fit(scaled, labels[indices])
        losses.append(float(classifier.loss_))
    # model.settings records original A training settings; adaptation is separate.
    adapted.adaptation = dict(epochs=epochs, learning_rate=rate, seed=seed, rows=len(indices), losses=losses)
    return adapted, losses
