"""The analysis: contradictions and duplicates, found on request (Spec 032).

`spaex analyze` runs this. It is the only path that calls a model for
findings; an install never does. One run:

1. takes the fragments that are not analyzed (all of them with `analyze_all`)
   and sends every fragment to the model, marked as changed or not;
2. widens each reported passage to whole units and drops every finding in
   which no passage lies in a changed fragment, whatever the model returned;
3. records the fragments as analyzed and the findings as open, before asking,
   so an interrupted run does not repeat the model call;
4. asks the operator about open contradictions (and, on request, duplicates),
   pair by pair, and stores each answer when it is given;
5. renders the constitution through `orchestrate.run`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from spaex.behavior import orchestrate
from spaex.behavior.ask import OperatorDecision
from spaex.behavior.composer.check import Finding, check_fragments
from spaex.behavior.composer.invoke import (
    InvokeOptions,
    resolve_composer_log_path,
    truncate_composer_log,
)
from spaex.behavior.decisions import (
    DECISIONS_FILENAME,
    SCHEMA_VERSION,
    AnalysisState,
    Decision,
    DecisionStore,
    OpenFinding,
    PassageRef,
    save,
    utc_timestamp,
)
from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.pairs import undecided_pairs
from spaex.behavior.passages import (
    Passage,
    finding_key,
    fragment_index,
    locate,
    validate_range,
    widen_to_units,
)
from spaex.behavior.state import fragment_hash
from spaex.constitution.resolve import ResolvedMolecule

KINDS_BY_URGENCY = ("contradiction", "duplicate")


@dataclass(frozen=True)
class AnalysisOutcome:
    """What one analysis did and what is open after it."""

    fragment_count: int = 0
    analyzed: tuple[str, ...] = ()
    contradictions: tuple[OpenFinding, ...] = ()
    duplicates: tuple[OpenFinding, ...] = ()


def analyze(
    *,
    repo_root: Path,
    state_root: Path,
    resolved: Sequence[ResolvedMolecule],
    project_local: Sequence[BehaviorFragment] = (),
    spaex_dir: Path | None = None,
    preamble: str = "",
    invoke_options: InvokeOptions | None = None,
    operator_decision: OperatorDecision | None = None,
    decide_duplicates: bool = False,
    analyze_all: bool = False,
) -> AnalysisOutcome:
    """Analyze what changed, ask what is the operator's to decide, render.

    `operator_decision` is `None` when nobody can be asked: the findings are
    recorded and reported, and stay open. With `decide_duplicates` the operator
    is asked about open duplicates too; otherwise only about contradictions.
    """
    spaex_dir = spaex_dir if spaex_dir is not None else repo_root / orchestrate.SPAEX_DIR
    assessment = orchestrate.current_assessment(
        repo_root=repo_root,
        state_root=state_root,
        resolved=resolved,
        project_local=project_local,
        spaex_dir=spaex_dir,
    )
    if assessment is None:
        return AnalysisOutcome()
    fragments = assessment.fragments
    changed = (
        tuple(sorted(fragment.scoped_id for fragment in fragments))
        if analyze_all
        else assessment.unanalyzed
    )

    reported: tuple[OpenFinding, ...] = ()
    if changed:
        truncate_composer_log(
            resolve_composer_log_path(invoke_options or InvokeOptions(), repo_root)
        )
        reported = in_scope(
            check_fragments(
                fragments,
                repo_root=repo_root,
                options=invoke_options,
                prompt_text=assessment.prompt_text,
                changed=frozenset(changed),
            ),
            fragments,
            frozenset(changed),
        )

    store = replace(
        assessment.store,
        schema_version=SCHEMA_VERSION,
        checked=None,
        analysis=AnalysisState(
            prompt_hash=assessment.prompt_hash,
            fragments={fragment.scoped_id: fragment_hash(fragment) for fragment in fragments},
        ),
        decisions={decision.key: decision for decision in assessment.valid},
    )
    store = _with_open(store, (*assessment.open_findings, *reported), fragments)
    path = spaex_dir / DECISIONS_FILENAME
    save(path, store)

    try:
        if operator_decision is not None:
            kinds = KINDS_BY_URGENCY if decide_duplicates else KINDS_BY_URGENCY[:1]
            store = _ask(store, fragments, operator_decision, kinds, path)
    finally:
        # Answers given before an interruption are stored; render with them.
        orchestrate.run(
            repo_root=repo_root,
            state_root=state_root,
            resolved=resolved,
            project_local=project_local,
            spaex_dir=spaex_dir,
            preamble=preamble,
        )
    return AnalysisOutcome(
        fragment_count=len(fragments),
        analyzed=changed,
        contradictions=tuple(f for f in store.open if f.kind == "contradiction"),
        duplicates=tuple(f for f in store.open if f.kind == "duplicate"),
    )


def in_scope(
    findings: Iterable[Finding],
    fragments: Sequence[BehaviorFragment],
    changed: frozenset[str],
) -> tuple[OpenFinding, ...]:
    """Findings on whole units that involve a changed fragment, each once.

    This is what guarantees that an analysis only raises what an update
    touched (FR-007); the prompt asks the model for the same, but is not relied on.
    """
    index = fragment_index(fragments)
    result: dict[str, OpenFinding] = {}
    for finding in findings:
        refs: list[PassageRef] = []
        for passage in finding.passages:
            fragment = index[passage.scoped_id]
            unit = validate_range(
                fragment, *widen_to_units(fragment, passage.start, passage.end)
            )
            if locate(fragment, unit.text) is None:
                break  # the same text twice in one fragment cannot be told apart later
            refs.append(PassageRef(unit.scoped_id, unit.text_hash, unit.text))
        else:
            if any(ref.scoped_id in changed for ref in refs):
                candidate = OpenFinding(finding.kind, finding.summary, tuple(refs))
                result.setdefault(_key(candidate.passages), candidate)
    return tuple(result.values())


def _key(passages: Sequence[PassageRef]) -> str:
    return finding_key([(ref.scoped_id, ref.text_hash) for ref in passages])


def _with_open(
    store: DecisionStore,
    candidates: Iterable[OpenFinding],
    fragments: Sequence[BehaviorFragment],
) -> DecisionStore:
    """`store` with exactly those candidates open that still have a pair to decide."""
    decisions = tuple(store.decisions.values())
    unique: dict[str, OpenFinding] = {}
    for finding in candidates:
        if undecided_pairs(finding.passages, fragments=fragments, decisions=decisions):
            unique.setdefault(_key(finding.passages), finding)
    ordered = sorted(
        unique.values(),
        key=lambda f: (
            KINDS_BY_URGENCY.index(f.kind) if f.kind in KINDS_BY_URGENCY else len(KINDS_BY_URGENCY),
            f.passages[0].scoped_id,
            _key(f.passages),
        ),
    )
    return replace(store, open=tuple(ordered))


def _ask(
    store: DecisionStore,
    fragments: Sequence[BehaviorFragment],
    operator_decision: OperatorDecision,
    kinds: Sequence[str],
    path: Path,
) -> DecisionStore:
    """Put every undecided pair of the open findings of `kinds` to the operator."""
    index = fragment_index(fragments)

    def passage(ref: PassageRef) -> Passage:
        fragment = index[ref.scoped_id]
        span = locate(fragment, ref.text)
        assert span is not None  # open findings are validated against the fragments
        return validate_range(fragment, *span)

    asked: set[str] = set()
    for finding in [f for kind in kinds for f in store.open if f.kind == kind]:
        while True:
            # A pair is asked once per run: asking ends even if an answer fails to settle it.
            pair = next(
                (
                    candidate
                    for candidate in undecided_pairs(
                        finding.passages,
                        fragments=fragments,
                        decisions=tuple(store.decisions.values()),
                    )
                    if _key(candidate) not in asked
                ),
                None,
            )
            if pair is None:
                break
            first, second = pair
            asked.add(_key(pair))
            asked_at = utc_timestamp()
            choice = operator_decision(
                Finding(
                    kind=finding.kind,
                    summary=finding.summary,
                    passages=(passage(first), passage(second)),
                )
            )
            store = store.with_decision(
                Decision(
                    key=_key((first, second)),
                    kind=finding.kind,
                    summary=finding.summary,
                    passages=(first, second),
                    choice=choice,
                    asked_at=asked_at,
                    answered_at=utc_timestamp(),
                )
            )
            store = _with_open(store, store.open, fragments)
            save(path, store)
    return store


__all__ = ["AnalysisOutcome", "analyze", "in_scope"]
