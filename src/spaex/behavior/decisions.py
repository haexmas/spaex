"""Persisted operator decisions about findings (Spec 030, research R5 and R8).

`.spaex/decisions.json` holds the operator's answers about findings, bound to
the exact text of the passages they concern. The composed constitution is a
pure function of the fragments and the valid decisions.

Schema version 2 (Spec 032) also holds what was analyzed, per fragment, and the
findings that were reported and not decided. Schema version 1 held one hash
over all fragments (`checked`) instead; it is still read and preserved by
non-analysis writes. A missing file starts as an empty schema-2 store, while
`spaex analyze` records per-fragment analysis.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.passages import PassageError, fragment_index, locate, validate_range

SCHEMA_VERSION = 2
LEGACY_SCHEMA_VERSION = 1
DECISIONS_FILENAME = "decisions.json"
FORMAT_VERSION = "2"


class DecisionsStoreError(ValueError):
    """Raised when the on-disk decisions file is unusable."""


@dataclass(frozen=True)
class PassageRef:
    """A passage a decision concerns: fragment, text hash and the text itself."""

    scoped_id: str
    text_hash: str
    text: str

    def as_json(self) -> dict[str, str]:
        return {"scoped_id": self.scoped_id, "text_hash": self.text_hash, "text": self.text}

    @staticmethod
    def from_json(obj: Mapping[str, Any]) -> PassageRef:
        try:
            return PassageRef(
                scoped_id=str(obj["scoped_id"]),
                text_hash=str(obj["text_hash"]),
                text=str(obj["text"]),
            )
        except KeyError as exc:
            raise DecisionsStoreError(f"passage entry missing field {exc}") from exc


@dataclass(frozen=True)
class Choice:
    """`keep` one passage (index into `passages`), or `keep_all`."""

    kind: Literal["keep", "keep_all"]
    kept: int | None = None

    def as_json(self) -> dict[str, Any]:
        if self.kind == "keep":
            return {"kind": "keep", "kept": self.kept}
        return {"kind": "keep_all"}

    @staticmethod
    def from_json(obj: Mapping[str, Any]) -> Choice:
        kind = obj.get("kind")
        if kind == "keep_all":
            return Choice(kind="keep_all")
        if (
            kind == "keep"
            and isinstance(obj.get("kept"), int)
            and not isinstance(obj.get("kept"), bool)
        ):
            return Choice(kind="keep", kept=int(obj["kept"]))
        raise DecisionsStoreError(f"unknown choice {dict(obj)!r}")


@dataclass(frozen=True)
class Decision:
    """The operator's answer to one finding."""

    key: str
    kind: str
    summary: str
    passages: tuple[PassageRef, ...]
    choice: Choice
    asked_at: str
    answered_at: str
    # Missing in existing schema-2 records; those retain passage-overlap
    # matching for decisions made by spec 030.
    match_mode: Literal["overlap", "exact"] = "overlap"

    def as_json(self) -> dict[str, Any]:
        value = {
            "kind": self.kind,
            "summary": self.summary,
            "passages": [p.as_json() for p in self.passages],
            "choice": self.choice.as_json(),
            "asked_at": self.asked_at,
            "answered_at": self.answered_at,
        }
        if self.match_mode == "exact":
            value["match_mode"] = "exact"
        return value

    @staticmethod
    def from_json(key: str, obj: Mapping[str, Any]) -> Decision:
        try:
            raw_passages = obj["passages"]
            if not isinstance(raw_passages, list) or any(
                not isinstance(passage, Mapping) for passage in raw_passages
            ):
                raise DecisionsStoreError(f"decision {key!r}: passages must be a list of objects")
            raw_choice = obj["choice"]
            if not isinstance(raw_choice, Mapping):
                raise DecisionsStoreError(f"decision {key!r}: choice must be an object")
            passages = tuple(PassageRef.from_json(p) for p in raw_passages)
            choice = Choice.from_json(raw_choice)
            if choice.kind == "keep" and not (
                choice.kept is not None and 0 <= choice.kept < len(passages)
            ):
                raise DecisionsStoreError(f"decision {key!r}: kept index out of range")
            match_mode = obj.get("match_mode", "overlap")
            if match_mode not in ("overlap", "exact"):
                raise DecisionsStoreError(f"decision {key!r}: unknown match mode {match_mode!r}")
            return Decision(
                key=key,
                kind=str(obj["kind"]),
                summary=str(obj["summary"]),
                passages=passages,
                choice=choice,
                asked_at=str(obj["asked_at"]),
                answered_at=str(obj["answered_at"]),
                match_mode=match_mode,
            )
        except KeyError as exc:
            raise DecisionsStoreError(f"decision {key!r} missing field {exc}") from exc


@dataclass(frozen=True)
class Checked:
    """Schema 1: fingerprint of all fragments and prompt of the last completed check."""

    source_hash: str
    prompt_hash: str


@dataclass(frozen=True)
class AnalysisState:
    """Schema 2: the analysis prompt and, per analyzed fragment, the hash of its text."""

    prompt_hash: str
    fragments: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class OpenFinding:
    """A finding of the last analysis that the operator has not decided."""

    kind: str
    summary: str
    passages: tuple[PassageRef, ...]

    def as_json(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "summary": self.summary,
            "passages": [p.as_json() for p in self.passages],
        }

    @staticmethod
    def from_json(obj: Mapping[str, Any]) -> OpenFinding:
        try:
            raw_passages = obj["passages"]
            if not isinstance(raw_passages, list) or any(
                not isinstance(passage, Mapping) for passage in raw_passages
            ):
                raise DecisionsStoreError("open finding: passages must be a list of objects")
            return OpenFinding(
                kind=str(obj["kind"]),
                summary=str(obj["summary"]),
                passages=tuple(PassageRef.from_json(p) for p in raw_passages),
            )
        except KeyError as exc:
            raise DecisionsStoreError(f"open finding missing field {exc}") from exc


@dataclass(frozen=True)
class DecisionStore:
    """Whole `decisions.json` in memory."""

    schema_version: int = SCHEMA_VERSION
    checked: Checked | None = None
    analysis: AnalysisState | None = None
    open: tuple[OpenFinding, ...] = ()
    decisions: Mapping[str, Decision] = field(default_factory=dict)

    def with_decision(self, decision: Decision) -> DecisionStore:
        updated = dict(self.decisions)
        updated[decision.key] = decision
        return replace(self, decisions=updated)

    def with_checked(self, checked: Checked | None) -> DecisionStore:
        return replace(self, checked=checked)

    def as_json(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"schema_version": self.schema_version}
        if self.checked is not None:
            payload["checked"] = {
                "source_hash": self.checked.source_hash,
                "prompt_hash": self.checked.prompt_hash,
            }
        if self.schema_version != LEGACY_SCHEMA_VERSION:
            if self.analysis is not None:
                payload["analysis"] = {
                    "prompt_hash": self.analysis.prompt_hash,
                    "fragments": {
                        key: self.analysis.fragments[key]
                        for key in sorted(self.analysis.fragments)
                    },
                }
            payload["open"] = [finding.as_json() for finding in self.open]
        payload["decisions"] = {
            key: self.decisions[key].as_json() for key in sorted(self.decisions)
        }
        return payload


def load(path: Path) -> DecisionStore:
    """Read `decisions.json` in either schema version.

    Absent, the store is empty and in the current schema: a store that does not
    exist yet has nothing to migrate.
    """
    if not path.exists():
        return DecisionStore(schema_version=SCHEMA_VERSION)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DecisionsStoreError(
            f"could not parse {path}: {exc}. Restore from git or delete."
        ) from exc
    if not isinstance(data, dict):
        raise DecisionsStoreError(f"{path} top-level must be an object")
    schema_version = data.get("schema_version")
    if schema_version not in (LEGACY_SCHEMA_VERSION, SCHEMA_VERSION):
        raise DecisionsStoreError(
            f"{path} schema_version {schema_version!r} is not supported "
            f"(current: {SCHEMA_VERSION})"
        )
    checked_raw = data.get("checked")
    checked: Checked | None = None
    if checked_raw is not None:
        if not isinstance(checked_raw, dict):
            raise DecisionsStoreError(f"{path} 'checked' must be an object")
        try:
            checked = Checked(
                source_hash=str(checked_raw["source_hash"]),
                prompt_hash=str(checked_raw["prompt_hash"]),
            )
        except KeyError as exc:
            raise DecisionsStoreError(f"{path} 'checked' missing field {exc}") from exc
    raw_decisions = data.get("decisions", {})
    if not isinstance(raw_decisions, dict):
        raise DecisionsStoreError(f"{path} 'decisions' must be an object")
    decisions: dict[str, Decision] = {}
    for key, obj in raw_decisions.items():
        if not isinstance(obj, dict):
            raise DecisionsStoreError(f"decision {key!r} must be an object")
        decisions[str(key)] = Decision.from_json(str(key), obj)
    return DecisionStore(
        schema_version=schema_version,
        checked=checked,
        analysis=_load_analysis(path, data.get("analysis")),
        open=_load_open(path, data.get("open", [])),
        decisions=decisions,
    )


def _load_analysis(path: Path, raw: object) -> AnalysisState | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("fragments", {}), dict):
        raise DecisionsStoreError(f"{path} 'analysis' must be an object with 'fragments'")
    try:
        return AnalysisState(
            prompt_hash=str(raw["prompt_hash"]),
            fragments={str(key): str(value) for key, value in raw.get("fragments", {}).items()},
        )
    except KeyError as exc:
        raise DecisionsStoreError(f"{path} 'analysis' missing field {exc}") from exc


def _load_open(path: Path, raw: object) -> tuple[OpenFinding, ...]:
    if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
        raise DecisionsStoreError(f"{path} 'open' must be a list of objects")
    return tuple(OpenFinding.from_json(item) for item in raw)


def save(path: Path, store: DecisionStore) -> None:
    """Atomic tmp+rename write of the whole store."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes((json.dumps(store.as_json(), indent=2) + "\n").encode("utf-8"))
    os.replace(tmp, path)


def valid_decisions(
    store: DecisionStore, fragments: Sequence[BehaviorFragment]
) -> tuple[Decision, ...]:
    """Decisions whose passages all still occur exactly once in their fragments.

    Sorted by key. A decision about a passage that changed or vanished is not
    valid; the finding is asked again if the check still reports it.
    """
    index = fragment_index(fragments)
    return tuple(
        store.decisions[key]
        for key in sorted(store.decisions)
        if _passages_exist(store.decisions[key].passages, index)
    )


def valid_open_findings(
    store: DecisionStore, fragments: Sequence[BehaviorFragment]
) -> tuple[OpenFinding, ...]:
    """Keep open findings with at least one surviving undecided passage pair."""
    index = fragment_index(fragments)
    result: list[OpenFinding] = []
    for finding in store.open:
        surviving = tuple(
            passage
            for passage in finding.passages
            if _passages_exist((passage,), index)
        )
        if len(surviving) >= 2:
            result.append(replace(finding, passages=surviving))
    return tuple(result)


def _passages_exist(
    passages: Sequence[PassageRef], index: Mapping[str, BehaviorFragment]
) -> bool:
    for ref in passages:
        fragment = index.get(ref.scoped_id)
        if fragment is None:
            return False
        span = locate(fragment, ref.text)
        if span is None:
            return False
        try:
            validate_range(fragment, *span)
        except PassageError:
            return False
    return True


def utc_timestamp() -> str:
    """Current UTC time in the `YYYY-MM-DDTHH:MM:SSZ` form the file uses."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_input_hash(decisions: Sequence[Decision]) -> str:
    """Header fingerprint of the valid decisions (contracts/spaex-md-format-v2.md).

    Covers the format version and the key and choice of every valid decision,
    nothing about the check, so a changed check prompt never changes the text.
    """
    lines = [f"format|{FORMAT_VERSION}"]
    for decision in sorted(decisions, key=lambda d: d.key):
        choice = (
            f"keep:{decision.choice.kept}"
            if decision.choice.kind == "keep"
            else "keep_all"
        )
        lines.append(f"{decision.key}|{choice}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


__all__ = [
    "DECISIONS_FILENAME",
    "FORMAT_VERSION",
    "LEGACY_SCHEMA_VERSION",
    "SCHEMA_VERSION",
    "AnalysisState",
    "Checked",
    "Choice",
    "Decision",
    "DecisionStore",
    "DecisionsStoreError",
    "OpenFinding",
    "PassageRef",
    "build_input_hash",
    "load",
    "save",
    "utc_timestamp",
    "valid_decisions",
    "valid_open_findings",
]
