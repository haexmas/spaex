"""Which pairs of a finding's passages still need the operator (Spec 032, R5 and R6).

A decision is about a pair of passages. A finding with more than two passages
is its pairs, so a finding that comes back regrouped is asked only for the
pairs nobody answered. Free of model calls, like `state`.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

from spaex.behavior.decisions import Decision, PassageRef
from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.passages import finding_key, fragment_index, locate
from spaex.behavior.render import excluded_ranges

Span = tuple[str, int, int]


def undecided_pairs(
    passages: Sequence[PassageRef],
    *,
    fragments: Sequence[BehaviorFragment],
    decisions: Sequence[Decision],
    kind: str | None = None,
) -> tuple[tuple[PassageRef, PassageRef], ...]:
    """Pairs of `passages` that are neither decided nor moot, in the given order.

    A pair is decided when a valid same-kind decision has, for each of its two passages,
    a passage in the same fragment that overlaps it; this is how a decision made
    about a narrower line range covers the unit it lies in. A pair is moot when
    one of its passages is excluded, because that passage is no longer an
    instruction.
    """
    index = fragment_index(fragments)

    def span(ref: PassageRef) -> Span | None:
        fragment = index.get(ref.scoped_id)
        found = locate(fragment, ref.text) if fragment is not None else None
        return (ref.scoped_id, found[0], found[1]) if found is not None else None

    excluded = [
        (scoped_id, gone.start, gone.end)
        for scoped_id, ranges in excluded_ranges(fragments, decisions).items()
        for gone in ranges
    ]
    decided = [
        (
            decision,
            [located for located in map(span, decision.passages) if located is not None],
        )
        for decision in decisions
        if kind is None or decision.kind == kind
    ]
    result: list[tuple[PassageRef, PassageRef]] = []
    for first, second in combinations(passages, 2):
        first_span, second_span = span(first), span(second)
        if first_span is None or second_span is None:
            continue
        if any(
            _fully_excluded(first_span, gone) or _fully_excluded(second_span, gone)
            for gone in excluded
        ):
            continue
        pair_key = finding_key(
            ((first.scoped_id, first.text_hash), (second.scoped_id, second.text_hash))
        )
        if any(
            decision.key == pair_key
            if decision.match_mode == "exact"
            else _covers(spans, first_span, second_span)
            for decision, spans in decided
        ):
            continue
        result.append((first, second))
    return tuple(result)


def _overlap(one: Span, other: Span) -> bool:
    return one[0] == other[0] and one[1] <= other[2] and other[1] <= one[2]


def _fully_excluded(passage: Span, excluded: Span) -> bool:
    """An exclusion makes a passage moot only when it covers the whole unit."""
    return (
        passage[0] == excluded[0]
        and excluded[1] <= passage[1]
        and passage[2] <= excluded[2]
    )


def _covers(decision_spans: Sequence[Span], first: Span, second: Span) -> bool:
    return any(
        _overlap(one, first) and _overlap(other, second)
        for one in decision_spans
        for other in decision_spans
        if one is not other
    )


__all__ = ["undecided_pairs"]
