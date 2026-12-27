"""Experimental split contract for V2 (#16); does not replace legacy validation.

Inspired by the timestamp-based purging design in TalyxTerminal
(d24906dfe47a4798a931ce7824e06b8b2844c7d5, signal_engine/generators.py).
Independent implementation. Times are integer UTC epoch milliseconds.
"""
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class TemporalSplit:
    train: tuple[int, ...]
    validation: tuple[int, ...]
    test: tuple[int, ...]


def purged_splits(
    decisions: Sequence[int],
    label_available: Sequence[int | None],
    *,
    train_size: int,
    validation_size: int,
    test_size: int,
    expanding: bool = False,
) -> tuple[TemporalSplit, ...]:
    """Return nonoverlapping test blocks on a common, strictly sorted clock.

    Each entry represents a decision time across the entire universe; aggregate
    label availability conservatively (latest of the eligible assets).
    None means immature/unavailable. A label available at exactly the next
    decision is excluded: ordering within that instant is not established.
    Test entries are prediction opportunities, NOT necessarily mature labels.
    Final scoring must separately restrict test labels to the evaluation as-of.
    """
    if any(type(n) is not int or n < 1 for n in (train_size, validation_size, test_size)):
        raise ValueError("sizes must be positive integers")
    d, a = tuple(decisions), tuple(label_available)
    if len(d) != len(a):
        raise ValueError("clock and labels must have equal length")
    if any(type(t) is not int for t in d) or any(x >= y for x, y in zip(d, d[1:])):
        raise ValueError("decisions must be strictly increasing integer UTC milliseconds")
    if any(t is not None and (type(t) is not int or t < d[i]) for i, t in enumerate(a)):
        raise ValueError("invalid label availability")
    output = []
    start = train_size + validation_size
    while start + test_size <= len(d):
        val = tuple(i for i in range(start) if a[i] is not None and a[i] < d[start])
        val = val[-validation_size:]
        train = ()
        if len(val) == validation_size:
            train = tuple(i for i in range(val[0]) if a[i] is not None and a[i] < d[val[0]])
        if len(train) < train_size:
            start += 1
            continue
        if not expanding:
            train = train[-train_size:]
        output.append(TemporalSplit(train, val, tuple(range(start, start + test_size))))
        start += test_size
    return tuple(output)


def mature_test_rows(split: TemporalSplit, label_available: Sequence[int | None], as_of: int) -> tuple[int, ...]:
    """Score only labels whose availability is strictly before evaluation time."""
    if type(as_of) is not int:
        raise ValueError("as_of must be integer UTC milliseconds")
    return tuple(i for i in split.test if label_available[i] is not None and label_available[i] < as_of)
