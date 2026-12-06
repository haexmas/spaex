"""The decisions store in schema version 2 (Spec 032, research R2, R7, R9)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spaex.behavior.decisions import (
    LEGACY_SCHEMA_VERSION,
    AnalysisState,
    Checked,
    DecisionsStoreError,
    DecisionStore,
    OpenFinding,
    PassageRef,
    load,
    save,
    valid_open_findings,
)
from spaex.behavior.passages import text_hash

from ._fragments import make_fragment


def _open(first: str = "use tabs", second: str = "use spaces") -> OpenFinding:
    return OpenFinding(
        kind="contradiction",
        summary="they disagree",
        passages=(
            PassageRef("m/a", text_hash(first), first),
            PassageRef("m/b", text_hash(second), second),
        ),
    )


def test_a_missing_file_is_an_empty_store_in_the_current_schema(tmp_path: Path) -> None:
    store = load(tmp_path / "decisions.json")

    assert store.schema_version == LEGACY_SCHEMA_VERSION
    assert store.analysis is None
    assert store.open == ()


def test_schema_2_round_trips_analysis_state_and_open_findings(tmp_path: Path) -> None:
    path = tmp_path / "decisions.json"
    store = DecisionStore(
        analysis=AnalysisState(prompt_hash="p" * 64, fragments={"m/a": "1" * 64, "m/b": "2" * 64}),
        open=(_open(),),
    )

    save(path, store)

    assert load(path) == store
    written = json.loads(path.read_text(encoding="utf-8"))
    assert list(written) == ["schema_version", "analysis", "open", "decisions"]
    assert written["schema_version"] == 2
    assert "checked" not in written


def test_a_schema_1_file_is_read_and_written_back_as_schema_1(tmp_path: Path) -> None:
    path = tmp_path / "decisions.json"
    original = (
        json.dumps(
            {
                "schema_version": 1,
                "checked": {"source_hash": "s" * 64, "prompt_hash": "p" * 64},
                "decisions": {},
            },
            indent=2,
        )
        + "\n"
    )
    path.write_text(original, encoding="utf-8")

    store = load(path)
    save(path, store)

    assert store.schema_version == 1
    assert store.checked == Checked("s" * 64, "p" * 64)
    assert path.read_text(encoding="utf-8") == original


def test_any_other_schema_version_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "decisions.json"
    path.write_text('{"schema_version": 3, "decisions": {}}', encoding="utf-8")

    with pytest.raises(DecisionsStoreError, match="schema_version"):
        load(path)


def test_an_open_finding_is_dropped_when_one_of_its_passages_is_gone() -> None:
    fragments = (
        make_fragment("m", "a", "first line\nuse tabs\n"),
        make_fragment("m", "b", "use spaces\n"),
    )
    store = DecisionStore(open=(_open(), _open(second="use two spaces")))

    assert valid_open_findings(store, fragments) == (_open(),)
