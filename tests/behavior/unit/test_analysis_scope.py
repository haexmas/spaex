"""What an analysis may raise: only findings that involve a changed fragment (Spec 032 FR-007)."""

from __future__ import annotations

from pathlib import Path

from spaex.behavior import analysis
from spaex.behavior.decisions import (
    DECISIONS_FILENAME,
    Choice,
    Decision,
    DecisionStore,
    PassageRef,
    load,
    save,
)
from spaex.behavior.passages import finding_key, text_hash

from ..conftest import Operator, StubCheck, make_finding
from ._fragments import make_fragment

A = make_fragment("m", "a", "- use tabs\n  everywhere\n- keep lines short\n")
B = make_fragment("m", "b", "- use spaces\n")
C = make_fragment("m", "c", "- indent with two spaces\n")


def test_a_finding_between_unchanged_fragments_is_dropped_whatever_the_model_returns() -> None:
    reported = [
        make_finding([A, B, C], "contradiction", ("m/a", 1, 1), ("m/b", 1, 1)),
        make_finding([A, B, C], "contradiction", ("m/b", 1, 1), ("m/c", 1, 1)),
    ]

    kept = analysis.in_scope(reported, [A, B, C], frozenset({"m/c"}))

    assert [[ref.scoped_id for ref in finding.passages] for finding in kept] == [["m/b", "m/c"]]


def test_a_cited_line_becomes_the_whole_list_item() -> None:
    reported = [make_finding([A, B], "contradiction", ("m/a", 2, 2), ("m/b", 1, 1))]

    (finding,) = analysis.in_scope(reported, [A, B], frozenset({"m/a", "m/b"}))

    assert finding.passages[0].text == "- use tabs\n  everywhere"


def test_the_same_finding_cut_differently_is_one_finding() -> None:
    reported = [
        make_finding([A, B], "contradiction", ("m/a", 1, 1), ("m/b", 1, 1)),
        make_finding([A, B], "contradiction", ("m/a", 1, 2), ("m/b", 1, 1)),
    ]

    assert len(analysis.in_scope(reported, [A, B], frozenset({"m/a"}))) == 1


def _analyze(tmp_path: Path, fragments, **kwargs) -> analysis.AnalysisOutcome:
    repo = tmp_path / "repo"
    repo.mkdir(exist_ok=True)
    return analysis.analyze(
        repo_root=repo,
        state_root=tmp_path / "state",
        resolved=[],
        project_local=[_local(fragment) for fragment in fragments],
        **kwargs,
    )


def _local(fragment):
    """The same fragment as a project-local one, which needs no molecule cache."""
    return make_fragment("_project", fragment.id, fragment.body)


def test_only_the_changed_fragment_is_sent_as_changed_and_old_pairs_are_not_raised_again(
    tmp_path: Path, stub_check: StubCheck, operator: Operator
) -> None:
    def everything(fragments):
        ids = sorted(f.scoped_id for f in fragments)
        return [
            make_finding(fragments, "contradiction", (first, 1, 1), (second, 1, 1))
            for index, first in enumerate(ids)
            for second in ids[index + 1 :]
        ]

    stub_check.factory = everything
    operator.default = Choice(kind="keep_all")
    _analyze(tmp_path, [A, B], operator_decision=operator)
    assert len(operator.asked) == 1

    _analyze(tmp_path, [A, B, C], operator_decision=operator)

    assert stub_check.changed[-1] == ("_project/c",)
    assert [[p.scoped_id for p in finding.passages] for finding in operator.asked[1:]] == [
        ["_project/a", "_project/c"],
        ["_project/b", "_project/c"],
    ]


def test_nothing_changed_means_no_model_call(tmp_path: Path, stub_check: StubCheck) -> None:
    _analyze(tmp_path, [A, B])
    _analyze(tmp_path, [A, B])

    assert stub_check.calls == 1


def test_a_decided_pair_reported_again_with_a_third_passage_asks_nothing_about_that_pair(
    tmp_path: Path, stub_check: StubCheck, operator: Operator
) -> None:
    """The case of 2026-12-06: an answer about two passages, then the same two reported
    together with a third. Under spec 030 the whole group was asked again."""
    refs = (
        PassageRef("_project/a", text_hash("- use tabs"), "- use tabs"),
        PassageRef("_project/b", text_hash("- use spaces"), "- use spaces"),
    )
    earlier = Decision(
        key=finding_key([(r.scoped_id, r.text_hash) for r in refs]),
        kind="duplicate",
        summary="same rule",
        passages=refs,
        choice=Choice(kind="keep_all"),
        asked_at="2026-11-22T10:00:00Z",
        answered_at="2026-11-22T10:00:05Z",
    )
    spaex_dir = tmp_path / "repo" / ".spaex"
    save(
        spaex_dir / DECISIONS_FILENAME,
        DecisionStore(schema_version=1, decisions={earlier.key: earlier}),
    )
    stub_check.factory = lambda received: [
        make_finding(
            received,
            "duplicate",
            ("_project/a", 1, 1),
            ("_project/b", 1, 1),
            ("_project/c", 1, 1),
        )
    ]

    outcome = _analyze(tmp_path, [A, B, C], operator_decision=operator)

    assert operator.asked == [], "a duplicate is never asked on its own"
    assert outcome.contradictions == ()
    assert len(outcome.duplicates) == 1, "the pairs with the third passage are still open"
    store = load(spaex_dir / DECISIONS_FILENAME)
    assert store.schema_version == 2
    assert earlier.key in store.decisions, "the earlier answer is kept as it was"
    assert "<!-- spaex-excluded" not in (spaex_dir / "constitution.md").read_text(encoding="utf-8")

    operator.default = Choice(kind="keep_all")
    _analyze(tmp_path, [A, B, C], operator_decision=operator, decide_duplicates=True)

    assert [[p.scoped_id for p in finding.passages] for finding in operator.asked] == [
        ["_project/a", "_project/c"],
        ["_project/b", "_project/c"],
    ], "on request, only the pairs nobody answered are asked"


def test_a_pair_is_asked_at_most_once_per_run_even_if_its_answer_does_not_settle_it(
    tmp_path: Path,
    stub_check: StubCheck,
    operator: Operator,
    monkeypatch,
) -> None:
    """A guard, not a feature: asking must end even if deciding a pair fails to mark it
    decided (two passages whose text cannot be told apart, or a defect)."""
    stub_check.factory = lambda received: [
        make_finding(received, "contradiction", ("_project/a", 1, 1), ("_project/b", 1, 1))
    ]
    operator.choices = [Choice(kind="keep_all")]  # a second question fails the test
    tabs = "- use tabs\n  everywhere"
    first = PassageRef("_project/a", text_hash(tabs), tabs)
    second = PassageRef("_project/b", text_hash("- use spaces"), "- use spaces")
    monkeypatch.setattr(analysis, "undecided_pairs", lambda *_a, **_k: ((first, second),))

    _analyze(tmp_path, [A, B], operator_decision=operator)

    assert len(operator.asked) == 1
