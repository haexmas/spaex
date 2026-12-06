"""Findings are reported by `spaex analyze`, decided and applied by commenting out.

Spec 030 T015, moved out of the install by Spec 032: an install never asks.
Two molecules contradict each other (`tabs` / `spaces`), a third repeats the
first (`tabs-copy`). The model call is stubbed to report them; the operator is
stubbed too, except where nobody is at the terminal. A contradiction is asked,
a duplicate only on request. The composed file must keep every line, with the
passage that was not kept commented out, and a decision must last.
"""

from __future__ import annotations

import io
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

from spaex.behavior.composer.failure import ComposerFailureCategory, raise_for
from spaex.behavior.decisions import Choice
from spaex.cli import analyze as analyze_cli
from spaex.cli import install as install_cli
from spaex.util.errors import HaexError

from ..conftest import (
    Operator,
    StubCheck,
    make_finding,
    migrate_decisions_for_test,
    run_analyze,
)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git binary required")

_TABS = "com.example.publisher.tabs"
_SPACES = "com.example.publisher.spaces"
_COPY = "com.example.publisher.tabs-copy"
_TABS_RULE = "**MUST** always use tabs for indentation."
_SPACES_RULE = "**MUST** never use tabs for indentation."


def _fragment(fragment_id: str, lines: list[str]) -> str:
    return (
        f"---\nid: {fragment_id}\nkind: constitution_fragment\n"
        f"atom_source: pkg.{fragment_id}\n---\n" + "\n\n".join(lines) + "\n"
    )


def _molecule(path: str, fragment_id: str, lines: list[str]) -> dict:
    return {
        "path": path,
        "version": "1.0.0",
        "atoms": {"behavior": ["rule.md"]},
        "files": {"rule.md": _fragment(fragment_id, lines)},
    }


def _tabs_lines(intro: str = "intro of tabs", rule: str = _TABS_RULE) -> list[str]:
    return [intro, rule, "outro of tabs"]


@pytest.fixture
def scene(tmp_path: Path, haex_add_helpers, monkeypatch, git_binary: str) -> SimpleNamespace:
    helpers = haex_add_helpers
    canonical, head, state_root = helpers["make_publisher"](
        tmp_path,
        {
            _TABS: _molecule("tabs", "tabs", _tabs_lines()),
            _SPACES: _molecule("spaces", "spaces", ["alpha", _SPACES_RULE, "omega"]),
            _COPY: _molecule("copy", "tabs-copy", ["copy intro", _TABS_RULE, "copy outro"]),
        },
    )
    consumer = helpers["make_consumer"](tmp_path)
    working = tmp_path / "publisher-working"

    def add(ids: str) -> int:
        return helpers["run_add"](
            consumer, state_root, monkeypatch, source_url=canonical, revision=head, molecule_ids=ids
        )

    def remove(ids: str) -> int:
        return helpers["run_remove"](consumer, state_root, monkeypatch, ids)

    def publish(path: str, fragment_id: str, lines: list[str]) -> None:
        """Commit a new version of one fragment and re-pin the consumer to it."""
        (working / path / "rule.md").write_text(_fragment(fragment_id, lines))
        helpers["git"](working, "add", ".")
        helpers["git"](working, "commit", "-q", "-m", f"edit {fragment_id}")
        new_head = helpers["git"](working, "rev-parse", "HEAD")
        clone = helpers["clone_dir"](state_root, canonical)
        helpers["git"](clone, "fetch", "-q", str(working), "+main:main")
        manifest = consumer / ".spaex/manifest.json"
        data = json.loads(manifest.read_text())
        for compound in data["compounds"]:
            compound["revision"] = new_head
        manifest.write_text(json.dumps(data, indent=2))

    def install() -> int:
        monkeypatch.setenv("SPAEX_STATE", str(state_root))
        return install_cli.run(SimpleNamespace(repo_root=str(consumer), lock_timeout=5.0))

    def analyze(*, decide: bool = False, analyze_all: bool = False) -> int:
        return run_analyze(
            consumer,
            state_root,
            monkeypatch,
            decide=decide,
            analyze_all=analyze_all,
        )

    def snapshot() -> dict[str, bytes]:
        return {
            str(p.relative_to(consumer)): p.read_bytes()
            for p in sorted(consumer.rglob("*"))
            if p.is_file() and p.name != "composer.log"
        }

    return SimpleNamespace(
        consumer=consumer,
        state_root=state_root,
        add=add,
        remove=remove,
        publish=publish,
        install=install,
        analyze=analyze,
        snapshot=snapshot,
        composed=lambda: (consumer / ".spaex/constitution.md").read_text(encoding="utf-8"),
        decisions=lambda: json.loads((consumer / ".spaex/decisions.json").read_text("utf-8")),
    )


def _report(first: str, second: str, kind: str) -> Callable:
    """A stub check that reports `first` against `second` when both fragments exist.

    Both passages are line 3 of their fragment: the rule is a paragraph of its own
    between an intro and an outro.
    """

    def factory(fragments):
        ids = {f.scoped_id for f in fragments}
        if (
            f"{first}/{first.rsplit('.', 1)[1]}" in ids
            and f"{second}/{second.rsplit('.', 1)[1]}" in ids
        ):
            return [
                make_finding(
                    fragments,
                    kind,
                    (f"{first}/{first.rsplit('.', 1)[1]}", 3, 3),
                    (f"{second}/{second.rsplit('.', 1)[1]}", 3, 3),
                    summary=f"{kind} between {first} and {second}",
                )
            ]
        return []

    return factory


def _failure(call: Callable[[], int]) -> HaexError:
    """The error a failing `add`/`install` raises (`add` wraps the install's own error)."""
    with pytest.raises(HaexError) as caught:
        call()
    return caught.value


def _install_exit_code(error: HaexError) -> int:
    """Exit code of the install behind an `add` failure (or the error's own code)."""
    return int(error.context.get("install_exit_code", error.exit_code))


def test_an_install_asks_nothing_and_the_analysis_asks_about_the_contradiction(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep", kept=0)

    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert stub_check.calls == 0, "an install calls no model"
    assert operator.asked == []
    assert "<!-- spaex-excluded" not in scene.composed()

    assert scene.analyze() == 0

    (finding,) = operator.asked
    assert finding.kind == "contradiction"
    assert [(p.scoped_id, p.text) for p in finding.passages] == [
        (f"{_TABS}/tabs", _TABS_RULE),
        (f"{_SPACES}/spaces", _SPACES_RULE),
    ]
    text = scene.composed()
    decision_key = next(iter(scene.decisions()["decisions"]))[:12]
    assert (
        f'<!-- spaex-excluded kept="{_TABS}/tabs:3-3" decision="{decision_key}"\n'
        f"{_SPACES_RULE}\n-->"
    ) in text
    # the kept passage and everything around the excluded one is untouched
    assert f"intro of tabs\n\n{_TABS_RULE}\n\noutro of tabs\n" in text
    assert "alpha\n\n<!-- spaex-excluded" in text
    assert "-->\n\nomega\n" in text


def test_keeping_the_second_passage_comments_out_the_first(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep", kept=1)
    assert scene.add(f"{_TABS},{_SPACES}") == 0

    assert scene.analyze() == 0

    text = scene.composed()
    assert f'<!-- spaex-excluded kept="{_SPACES}/spaces:3-3"' in text
    assert f"{_TABS_RULE}\n-->" in text
    assert f"alpha\n\n{_SPACES_RULE}\n\nomega\n" in text


def test_a_duplicate_is_reported_and_not_asked(
    scene: SimpleNamespace,
    stub_check: StubCheck,
    operator: Operator,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stub_check.factory = _report(_TABS, _COPY, "duplicate")
    assert scene.add(f"{_TABS},{_COPY}") == 0
    capsys.readouterr()

    assert scene.analyze() == 0

    assert operator.asked == []
    assert "<!-- spaex-excluded" not in scene.composed()
    out = capsys.readouterr().out
    assert "duplicates (1)  not asked; decide with `spaex analyze --decide`" in out
    assert f"duplicate between {_TABS} and {_COPY}" in out
    (still_open,) = scene.decisions()["open"]
    assert still_open["kind"] == "duplicate"


def test_a_duplicate_can_be_decided_on_request_without_another_model_call(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _COPY, "duplicate")
    operator.default = Choice(kind="keep", kept=0)
    assert scene.add(f"{_TABS},{_COPY}") == 0
    assert scene.analyze() == 0
    calls = stub_check.calls

    assert scene.analyze(decide=True) == 0

    (finding,) = operator.asked
    assert finding.kind == "duplicate"
    assert stub_check.calls == calls
    text = scene.composed()
    assert f'<!-- spaex-excluded kept="{_TABS}/tabs:3-3"' in text
    assert "copy intro\n\n<!-- spaex-excluded" in text
    assert scene.decisions()["open"] == []


def test_keeping_all_comments_out_nothing_and_is_not_asked_again(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep_all")
    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert scene.analyze() == 0

    assert "<!-- spaex-excluded" not in scene.composed()
    assert scene.decisions()["decisions"]
    before = scene.snapshot()
    calls = stub_check.calls

    assert scene.install() == 0
    assert scene.analyze(analyze_all=True) == 0
    assert len(operator.asked) == 1, "the finding is not asked again, even when reported again"
    assert stub_check.calls == calls + 1
    assert scene.snapshot() == before


def test_a_decision_makes_the_output_reproducible_without_the_model(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep", kept=0)
    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert scene.analyze() == 0
    first = scene.composed()
    calls = stub_check.calls

    (scene.consumer / ".spaex/constitution.md").unlink()
    assert scene.install() == 0

    assert scene.composed() == first
    assert stub_check.calls == calls
    assert len(operator.asked) == 1


def test_an_unrelated_edit_keeps_the_decision_but_an_edited_passage_asks_again(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep", kept=0)
    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert scene.analyze() == 0
    calls = stub_check.calls
    assert len(operator.asked) == 1

    # another paragraph of the same fragment changes: it is analyzed, the finding is the same
    scene.publish("tabs", "tabs", _tabs_lines(intro="a different intro"))
    assert scene.install() == 0
    assert f'kept="{_TABS}/tabs:3-3"' in scene.composed(), "the exclusion survives the install"
    assert scene.analyze() == 0
    assert stub_check.calls == calls + 1
    assert stub_check.changed[-1] == (f"{_TABS}/tabs",)
    assert len(operator.asked) == 1, "the passage text is unchanged, so its decision holds"
    assert "a different intro" in scene.composed()

    # the passage itself changes: the decision no longer applies and the finding is asked again
    scene.publish("tabs", "tabs", _tabs_lines(rule="**MUST** use tabs wherever possible."))
    assert scene.install() == 0
    assert "<!-- spaex-excluded" not in scene.composed()
    assert scene.analyze() == 0
    assert len(operator.asked) == 2
    assert operator.asked[1].passages[0].text == "**MUST** use tabs wherever possible."
    assert len(scene.decisions()["decisions"]) == 1, "the outdated decision is dropped"


def test_removing_a_molecule_drops_its_decision_and_exclusion(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep", kept=0)
    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert scene.analyze() == 0

    assert scene.remove(_SPACES) == 0

    text = scene.composed()
    assert "<!-- spaex-excluded" not in text
    assert _SPACES_RULE not in text
    assert scene.decisions()["decisions"] == {}


def test_without_an_operator_the_install_succeeds_and_the_analysis_leaves_it_open(
    scene: SimpleNamespace,
    stub_check: StubCheck,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # not a TTY: nobody can be asked

    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert "2 fragment(s) not analyzed; run `spaex analyze`" in capsys.readouterr().out

    assert scene.analyze() == 21
    assert "contradictions (1)" in capsys.readouterr().out
    assert "<!-- spaex-excluded" not in scene.composed()
    (still_open,) = scene.decisions()["open"]
    assert still_open["kind"] == "contradiction"

    # the model is not called again for what it already analyzed
    calls = stub_check.calls
    assert scene.analyze() == 21
    assert stub_check.calls == calls


def test_an_interrupted_analysis_keeps_the_answers_given_and_asks_only_the_rest(
    scene: SimpleNamespace,
    stub_check: StubCheck,
    operator: Operator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def both(fragments):
        return [
            *_report(_TABS, _SPACES, "contradiction")(fragments),
            *_report(_COPY, _SPACES, "contradiction")(fragments),
        ]

    stub_check.factory = both
    assert scene.add(f"{_TABS},{_SPACES},{_COPY}") == 0
    operator.choices = [Choice(kind="keep_all")]

    def answers_once_then_declines(finding):
        if operator.choices:
            return operator(finding)
        raise HaexError(message="declined", diagnostic_key="behavior-clarification-required")

    with monkeypatch.context() as patched:
        patched.setattr(analyze_cli, "_operator", lambda: answers_once_then_declines)
        with pytest.raises(HaexError):
            scene.analyze()

    assert len(scene.decisions()["decisions"]) == 1
    assert len(scene.decisions()["open"]) == 1
    calls = stub_check.calls
    operator.default = Choice(kind="keep_all")
    assert scene.analyze() == 0
    assert stub_check.calls == calls, "the model call is not repeated"
    assert len(operator.asked) == 2, "one question before the interruption, one after"


def test_an_unusable_model_answer_stops_the_analysis_and_changes_nothing(
    scene: SimpleNamespace,
    stub_check: StubCheck,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert scene.add(f"{_TABS},{_SPACES}") == 0
    migrate_decisions_for_test(scene.consumer, scene.state_root, monkeypatch)
    before = scene.snapshot()

    def unusable(_fragments):
        raise_for(ComposerFailureCategory.INVALID_OUTPUT, "the model answered nonsense")

    stub_check.factory = unusable
    assert _failure(scene.analyze).exit_code == 32

    assert scene.snapshot() == before


def test_the_decision_file_records_what_was_asked_and_answered(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator
) -> None:
    stub_check.factory = _report(_TABS, _SPACES, "contradiction")
    operator.default = Choice(kind="keep", kept=0)
    assert scene.add(f"{_TABS},{_SPACES}") == 0
    assert scene.analyze() == 0

    data = scene.decisions()
    assert data["schema_version"] == 2
    assert set(data["analysis"]) == {"prompt_hash", "fragments"}
    assert set(data["analysis"]["fragments"]) == {f"{_TABS}/tabs", f"{_SPACES}/spaces"}
    assert data["open"] == []
    ((key, decision),) = data["decisions"].items()
    assert len(key) == 64
    assert decision["kind"] == "contradiction"
    assert decision["summary"] == f"contradiction between {_TABS} and {_SPACES}"
    assert [(p["scoped_id"], p["text"]) for p in decision["passages"]] == [
        (f"{_TABS}/tabs", _TABS_RULE),
        (f"{_SPACES}/spaces", _SPACES_RULE),
    ]
    assert all(len(p["text_hash"]) == 64 for p in decision["passages"])
    assert decision["choice"] == {"kind": "keep", "kept": 0}
    assert decision["asked_at"] and decision["answered_at"]



def test_a_new_consumer_starts_on_the_current_schema(
    scene: SimpleNamespace, stub_check: StubCheck, operator: Operator, monkeypatch
) -> None:
    """The store an install creates needs no migration before the first analysis."""
    assert scene.add(_TABS) == 0
    assert scene.decisions()["schema_version"] == 2

    monkeypatch.setenv("SPAEX_STATE", str(scene.state_root))
    args = SimpleNamespace(
        repo_root=str(scene.consumer), decide=False, analyze_all=False, local=False
    )
    assert analyze_cli.run(args) == 0


def test_migration_has_nothing_to_do_without_a_decisions_store(
    scene: SimpleNamespace, monkeypatch, capsys
) -> None:
    from spaex.cli import migrate as migrate_cli

    assert scene.add(_TABS) == 0
    store = scene.consumer / ".spaex/decisions.json"
    store.unlink()
    monkeypatch.setenv("SPAEX_STATE", str(scene.state_root))
    for check in (True, False):
        args = SimpleNamespace(
            repo_root=str(scene.consumer), local=False, dry_run=False, check=check
        )
        assert migrate_cli.run(args) == 0
    assert "nothing to migrate" in capsys.readouterr().out
    assert not store.exists()
    assert not store.with_name("decisions.json.migrated").exists()
