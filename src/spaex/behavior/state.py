"""What the composed constitution should be, and whether the file on disk is (Spec 030).

Shared by `orchestrate.run` (which writes it), `spaex constitution build --check`
and the status report (which only look). Everything here is free of model calls:
the expected text is a pure function of the fragments and the valid decisions.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from spaex.behavior.composer.prompt import effective_prompt_sha256, load_effective_check_prompt
from spaex.behavior.decisions import (
    DECISIONS_FILENAME,
    LEGACY_SCHEMA_VERSION,
    Checked,
    Decision,
    DecisionStore,
    OpenFinding,
    build_input_hash,
    valid_decisions,
    valid_open_findings,
)
from spaex.behavior.decisions import load as load_decisions
from spaex.behavior.emit import compute_source_hash
from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.pairs import undecided_pairs
from spaex.behavior.passages import canonical_body
from spaex.behavior.render import render

Diagnosis = Literal[
    "current", "missing", "version", "out-of-date", "unanalyzed", "open-contradiction"
]


def _fingerprint_line(fragment: BehaviorFragment) -> str:
    return (
        f"{fragment.scoped_id}|{fragment.modality.value if fragment.modality else ''}|"
        f"{hashlib.sha256(canonical_body(fragment.body).encode()).hexdigest()}"
    )


def fragment_hash(fragment: BehaviorFragment) -> str:
    """Hash of one fragment's exact text and declared modality (Spec 032, R2)."""
    return hashlib.sha256(_fingerprint_line(fragment).encode("utf-8")).hexdigest()


def fragments_fingerprint(fragments: Sequence[BehaviorFragment]) -> str:
    """Hash of the exact text and declared modality of every fragment.

    Schema 1 of the store records this as its check state, not the
    whitespace-normalized `source_hash`, so an edit that only changes whitespace
    inside a passage still counts as a change and cannot silently void a decision.
    """
    lines = [
        _fingerprint_line(fragment) for fragment in sorted(fragments, key=lambda f: f.scoped_id)
    ]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Assessment:
    """The fragments, the persisted decisions and what follows from them."""

    fragments: tuple[BehaviorFragment, ...]
    source_hash: str
    fingerprint: str
    prompt_hash: str
    prompt_text: str
    store: DecisionStore
    valid: tuple[Decision, ...]
    analyzed: Mapping[str, str]
    open_findings: tuple[OpenFinding, ...]

    @property
    def unanalyzed(self) -> tuple[str, ...]:
        """Scoped ids of the fragments whose current text was not analyzed."""
        return tuple(
            sorted(
                fragment.scoped_id
                for fragment in self.fragments
                if self.analyzed.get(fragment.scoped_id) != fragment_hash(fragment)
            )
        )

    @property
    def open_contradictions(self) -> tuple[OpenFinding, ...]:
        """Reported contradictions with a pair that is neither decided nor moot."""
        return tuple(
            finding
            for finding in self.open_findings
            if finding.kind == "contradiction"
            and undecided_pairs(
                finding.passages,
                fragments=self.fragments,
                decisions=self.valid,
                kind="contradiction",
            )
        )


def assess(
    fragments: Sequence[BehaviorFragment], *, repo_root: Path, spaex_dir: Path
) -> Assessment:
    """Load the decisions next to `spaex_dir` and relate them to `fragments`."""
    store = load_decisions(spaex_dir / DECISIONS_FILENAME)
    prompt_text = load_effective_check_prompt(repo_root)
    fingerprint = fragments_fingerprint(fragments)
    prompt_hash = effective_prompt_sha256(prompt_text)
    return Assessment(
        fragments=tuple(fragments),
        source_hash=compute_source_hash(fragments),
        fingerprint=fingerprint,
        prompt_hash=prompt_hash,
        prompt_text=prompt_text,
        store=store,
        valid=valid_decisions(store, fragments),
        analyzed=_analyzed(store, fragments, fingerprint=fingerprint, prompt_hash=prompt_hash),
        open_findings=valid_open_findings(store, fragments),
    )


def _analyzed(
    store: DecisionStore,
    fragments: Sequence[BehaviorFragment],
    *,
    fingerprint: str,
    prompt_hash: str,
) -> Mapping[str, str]:
    """What the store says was analyzed under the current prompt.

    Schema 1 knows one hash over all fragments: it covers every fragment or
    none. Schema 2 knows each fragment's hash.
    """
    if store.schema_version == LEGACY_SCHEMA_VERSION:
        if store.checked == Checked(fingerprint, prompt_hash):
            return {fragment.scoped_id: fragment_hash(fragment) for fragment in fragments}
        return {}
    if store.analysis is None:
        if store.checked == Checked(fingerprint, prompt_hash):
            return {fragment.scoped_id: fragment_hash(fragment) for fragment in fragments}
        return {}
    if store.analysis.prompt_hash != prompt_hash:
        return {}
    valid_keys = {decision.key for decision in valid_decisions(store, fragments)}
    invalidated_fragments = {
        passage.scoped_id
        for key, decision in store.decisions.items()
        if key not in valid_keys
        for passage in decision.passages
    }
    return {
        key: value
        for key, value in store.analysis.fragments.items()
        if key not in invalidated_fragments
    }


def expected_text(
    fragments: Sequence[BehaviorFragment],
    decisions: Sequence[Decision],
    *,
    preamble: str = "",
) -> str:
    """The composed constitution for these fragments and valid decisions."""
    return render(
        fragments,
        decisions,
        source_hash=compute_source_hash(fragments),
        build_input_hash=build_input_hash(decisions),
        preamble=preamble,
    )


def diagnose(
    assessment: Assessment, existing: str | None, *, preamble: str = ""
) -> Diagnosis:
    """Compare the file on disk (`existing`, `None` if absent) with the expectation."""
    if existing is None:
        return "missing"
    if existing.split("\n", 1)[0].endswith('version="1" -->'):
        return "version"
    if existing != expected_text(assessment.fragments, assessment.valid, preamble=preamble):
        return "out-of-date"
    if assessment.unanalyzed:
        return "unanalyzed"
    if assessment.open_contradictions:
        return "open-contradiction"
    return "current"


__all__ = [
    "Assessment",
    "Diagnosis",
    "assess",
    "diagnose",
    "expected_text",
    "fragment_hash",
    "fragments_fingerprint",
]
