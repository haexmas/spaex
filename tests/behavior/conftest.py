"""Shared fixtures for the behavior tests (Spec 030, analysis moved by Spec 032).

Integration tests drive the commands through their `run` functions, which
cannot take `InvokeOptions`, so the model and the operator are replaced where
the analysis looks them up:

- `stub_check` replaces `check_fragments` (the one model call) in
  `behavior.analysis`. It counts calls and returns the findings the test queued.
- `operator` replaces the interactive prompt of `spaex analyze`. It records
  every finding it is asked about and answers from a queue (or a default).
  A test that calls `analysis.analyze` directly passes it as `operator_decision`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path

import pytest

from spaex.behavior import analysis as behavior_analysis
from spaex.behavior.composer.check import Finding
from spaex.behavior.composer.invoke import InvokeOptions
from spaex.behavior.decisions import Choice
from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.passages import validate_range


@dataclass
class StubCheck:
    """Stands in for `check_fragments`; counts calls and returns queued findings."""

    findings: list[Finding] = field(default_factory=list)
    #: Alternative to `findings`: build findings from the fragments the check
    #: actually receives (use `make_finding(fragments, ...)` inside).
    factory: Callable[[Sequence[BehaviorFragment]], Sequence[Finding]] | None = None
    calls: int = 0
    seen: list[tuple[str, ...]] = field(default_factory=list)
    #: What each call was told is new or changed.
    changed: list[tuple[str, ...]] = field(default_factory=list)

    def __call__(
        self,
        fragments: Sequence[BehaviorFragment],
        *,
        repo_root: Path,
        options: InvokeOptions | None = None,
        changed: frozenset[str] | None = None,
        **_ignored: object,
    ) -> tuple[Finding, ...]:
        self.calls += 1
        self.seen.append(tuple(sorted(f.scoped_id for f in fragments)))
        self.changed.append(tuple(sorted(changed or ())))
        if self.factory is not None:
            return tuple(self.factory(fragments))
        return tuple(self.findings)

    def queue(self, *findings: Finding) -> None:
        self.findings = list(findings)


@dataclass
class Operator:
    """Stands in for the interactive prompt; answers from `choices`, then `default`."""

    choices: list[Choice] = field(default_factory=list)
    default: Choice | None = None
    asked: list[Finding] = field(default_factory=list)

    def __call__(self, finding: Finding) -> Choice:
        self.asked.append(finding)
        if self.choices:
            return self.choices.pop(0)
        if self.default is not None:
            return self.default
        raise AssertionError(f"unexpected question: {finding.kind} {finding.summary}")


@pytest.fixture
def stub_check(monkeypatch: pytest.MonkeyPatch) -> StubCheck:
    stub = StubCheck()
    monkeypatch.setattr(behavior_analysis, "check_fragments", stub)
    return stub


@pytest.fixture
def operator(monkeypatch: pytest.MonkeyPatch) -> Operator:
    from spaex.cli import analyze as analyze_cli

    stub = Operator()
    monkeypatch.setattr(analyze_cli, "_operator", lambda: stub)
    return stub


def run_analyze(
    consumer: Path,
    state_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    decide: bool = False,
    analyze_all: bool = False,
    local: bool = False,
) -> int:
    """Drive `spaex analyze` the way the CLI does."""
    from types import SimpleNamespace

    from spaex.cli import analyze as analyze_cli

    monkeypatch.setenv("SPAEX_STATE", str(state_root))
    migrate_decisions_for_test(consumer, state_root, monkeypatch, local=local)
    return analyze_cli.run(
        SimpleNamespace(
            repo_root=str(consumer), decide=decide, analyze_all=analyze_all, local=local
        )
    )


def migrate_decisions_for_test(
    consumer: Path,
    state_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    local: bool = False,
) -> None:
    """Treat a generated migration sidecar as reviewed test-fixture input."""
    from types import SimpleNamespace

    from spaex.behavior.decisions import DECISIONS_FILENAME, SCHEMA_VERSION, load
    from spaex.cli import migrate as migrate_cli
    from spaex.paths import local_dir

    monkeypatch.setenv("SPAEX_STATE", str(state_root))
    decisions_dir = local_dir(consumer) if local else consumer / ".spaex"
    decisions_path = decisions_dir / DECISIONS_FILENAME
    if load(decisions_path).schema_version != SCHEMA_VERSION:
        migrate_args = SimpleNamespace(
            repo_root=str(consumer), local=local, dry_run=False, check=False
        )
        with redirect_stdout(StringIO()):
            assert migrate_cli.run(migrate_args) == 0
        decisions_path.with_suffix(decisions_path.suffix + ".migrated").replace(
            decisions_path
        )


def make_finding(
    fragments: Iterable[BehaviorFragment],
    kind: str,
    *spans: tuple[str, int, int],
    summary: str = "they disagree",
) -> Finding:
    """A verified finding over `spans` = (scoped id, start line, end line)."""
    index = {fragment.scoped_id: fragment for fragment in fragments}
    return Finding(
        kind=kind,
        summary=summary,
        passages=tuple(validate_range(index[sid], start, end) for sid, start, end in spans),
    )


FindingFactory = Callable[..., Finding]
