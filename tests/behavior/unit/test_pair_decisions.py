"""Decisions hold per pair of passages (Spec 032, research R5 and R6)."""

from __future__ import annotations

from spaex.behavior.decisions import Choice, Decision, PassageRef
from spaex.behavior.pairs import undecided_pairs
from spaex.behavior.passages import finding_key, text_hash

from ._fragments import make_fragment

A = make_fragment("m", "a", "# A\n\n- use tabs\n  everywhere\n- other rule\n")
B = make_fragment("m", "b", "- use spaces\n")
C = make_fragment("m", "c", "- indent with two spaces\n")
FRAGMENTS = (A, B, C)

TABS = PassageRef("m/a", text_hash("- use tabs\n  everywhere"), "- use tabs\n  everywhere")
SPACES = PassageRef("m/b", text_hash("- use spaces"), "- use spaces")
TWO = PassageRef("m/c", text_hash("- indent with two spaces"), "- indent with two spaces")


def _decision(*refs: PassageRef, choice: Choice) -> Decision:
    return Decision(
        key=finding_key([(r.scoped_id, r.text_hash) for r in refs]),
        kind="contradiction",
        summary="s",
        passages=refs,
        choice=choice,
        asked_at="2026-12-06T10:00:00Z",
        answered_at="2026-12-06T10:00:05Z",
    )


def test_a_finding_without_decisions_has_every_pair_undecided() -> None:
    pairs = undecided_pairs((TABS, SPACES, TWO), fragments=FRAGMENTS, decisions=())

    assert pairs == ((TABS, SPACES), (TABS, TWO), (SPACES, TWO))


def test_a_decided_pair_is_not_asked_when_it_comes_back_in_a_larger_group() -> None:
    kept_all = _decision(TABS, SPACES, choice=Choice(kind="keep_all"))

    pairs = undecided_pairs((TABS, SPACES, TWO), fragments=FRAGMENTS, decisions=(kept_all,))

    assert pairs == ((TABS, TWO), (SPACES, TWO))


def test_a_pair_with_an_excluded_passage_is_moot() -> None:
    keep_tabs = _decision(TABS, SPACES, choice=Choice(kind="keep", kept=0))

    pairs = undecided_pairs((TABS, SPACES, TWO), fragments=FRAGMENTS, decisions=(keep_tabs,))

    assert pairs == ((TABS, TWO),)


def test_an_earlier_decision_about_a_narrower_range_covers_the_pair_of_units() -> None:
    one_line = PassageRef("m/a", text_hash("- use tabs"), "- use tabs")
    narrow = _decision(one_line, SPACES, choice=Choice(kind="keep_all"))

    pairs = undecided_pairs((TABS, SPACES), fragments=FRAGMENTS, decisions=(narrow,))

    assert pairs == ()


def test_a_decision_about_other_passages_of_the_same_fragments_does_not_cover_the_pair() -> None:
    other = PassageRef("m/a", text_hash("- other rule"), "- other rule")
    unrelated = _decision(other, SPACES, choice=Choice(kind="keep_all"))

    pairs = undecided_pairs((TABS, SPACES), fragments=FRAGMENTS, decisions=(unrelated,))

    assert pairs == ((TABS, SPACES),)
