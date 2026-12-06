"""`spaex analyze`: find contradictions and duplicates between fragments (Spec 032).

The one command that calls a model for findings. It analyzes the fragments
that are new or changed, reports duplicates, and asks about contradictions
when someone is at the terminal. Contract:
specs/032-constitution-analyze/contracts/analyze-command.md.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from spaex.behavior.analysis import AnalysisOutcome, analyze
from spaex.behavior.ask import (
    OperatorDecision,
    default_operator_decision,
    escape_terminal_controls,
)
from spaex.behavior.decisions import (
    DECISIONS_FILENAME,
    SCHEMA_VERSION,
    OpenFinding,
)
from spaex.behavior.decisions import (
    load as load_decisions,
)
from spaex.behavior.materialize import project_local_from_config
from spaex.cli.install import _load_consumer_manifest
from spaex.constitution.resolve import resolve_install_inputs
from spaex.install import local_scope
from spaex.install.lock import OwnerToken
from spaex.install.manifest_lock import (
    DEFAULT_LOCK_TIMEOUT_SECONDS,
    ManifestLockContext,
    active_manifest_lock_path,
)
from spaex.io.state import default_state_root, transaction_paths
from spaex.io.writer_lock import ConstitutionWriterLock
from spaex.paths import local_dir
from spaex.util import exit_codes
from spaex.util.errors import HaexError


def add_parser(subparsers: Any) -> None:
    parser = subparsers.add_parser(
        "analyze",
        help=(
            "analyze new or changed constitution fragments for contradictions and "
            "duplicates; asks about contradictions (Spec 032)"
        ),
    )
    parser.add_argument(
        "--decide",
        action="store_true",
        help="also ask about open duplicates, not only about contradictions",
    )
    parser.add_argument(
        "--all",
        dest="analyze_all",
        action="store_true",
        help="analyze every fragment again, not only new or changed ones",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="analyze the local constitution of this checkout (Spec 029) instead",
    )


def run(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    state_root = default_state_root()
    timeout = getattr(args, "lock_timeout", DEFAULT_LOCK_TIMEOUT_SECONDS)
    paths = transaction_paths(repo_root, state_root)
    with ManifestLockContext(
        active_manifest_lock_path(repo_root), timeout_seconds=timeout
    ), ConstitutionWriterLock(paths.mutex, OwnerToken.emit()):
        manifest = _load_consumer_manifest(repo_root)
        decision_dir = local_dir(repo_root) if args.local else repo_root / ".spaex"
        store = load_decisions(decision_dir / DECISIONS_FILENAME)
        if store.schema_version != SCHEMA_VERSION:
            scope = " --local" if args.local else ""
            raise HaexError(
                message="the decisions store must be migrated to schema 2 before analysis",
                diagnostic_key="behavior-schema-migration-required",
                exit_code=exit_codes.USAGE,
                hint=(
                    f"Run `spaex migrate decisions{scope}`, review the generated "
                    "`.migrated` diff, replace `decisions.json` with the reviewed "
                    "sidecar, then retry `spaex analyze`."
                ),
            )
        operator = _operator()

        if args.local:
            resolution = local_scope.resolve(
                manifest, local_scope.load_overlay(repo_root), state_root
            )
            outcome = analyze(
                repo_root=repo_root,
                state_root=state_root,
                resolved=list(resolution.resolved),
                spaex_dir=local_dir(repo_root),
                preamble=local_scope.LOCAL_PREAMBLE,
                operator_decision=operator,
                decide_duplicates=args.decide,
                analyze_all=args.analyze_all,
            )
        else:
            _contributions, resolved = resolve_install_inputs(manifest, state_root)
            outcome = analyze(
                repo_root=repo_root,
                state_root=state_root,
                resolved=resolved,
                project_local=project_local_from_config(
                    getattr(manifest, "local_fragments", ()), repo_root=repo_root
                ),
                operator_decision=operator,
                decide_duplicates=args.decide,
                analyze_all=args.analyze_all,
            )

    sys.stdout.write(format_report(outcome, local=args.local))
    if outcome.contradictions:
        return exit_codes.BEHAVIOR_SEMANTIC_REFUSE
    return exit_codes.SUCCESS


def _operator() -> OperatorDecision | None:
    """Who answers questions: the prompt in a terminal, nobody otherwise."""
    return default_operator_decision if sys.stdin.isatty() else None


def format_report(outcome: AnalysisOutcome, *, local: bool = False) -> str:
    """The text `spaex analyze` prints: what was analyzed and what is open."""
    if not outcome.fragment_count:
        return "spaex analyze: no fragments, nothing to analyze\n"
    lines = [
        f"analyzed {len(outcome.analyzed)} fragment(s) against {outcome.fragment_count}"
        if outcome.analyzed
        else "everything is analyzed"
    ]
    if not outcome.contradictions and not outcome.duplicates:
        lines[0] += ": no findings" if outcome.analyzed else ""
        return "\n".join(lines) + "\n"
    if outcome.contradictions:
        lines += ["", f"contradictions ({len(outcome.contradictions)})"]
        lines += _findings(outcome.contradictions)
    if outcome.duplicates:
        command = "spaex analyze --local --decide" if local else "spaex analyze --decide"
        lines += [
            "",
            f"duplicates ({len(outcome.duplicates)})  "
            f"not asked; decide with `{command}`",
        ]
        lines += _findings(outcome.duplicates)
    return "\n".join(lines) + "\n"


def _findings(findings: tuple[OpenFinding, ...]) -> list[str]:
    lines: list[str] = []
    for number, finding in enumerate(findings, start=1):
        lines.append(f"  {number}. {escape_terminal_controls(finding.summary)}")
        for ref in finding.passages:
            first_line = escape_terminal_controls(ref.text.split("\n", 1)[0]).strip()
            excerpt = first_line if len(first_line) <= 72 else first_line[:69] + "..."
            lines.append(f"     {ref.scoped_id}: {excerpt}")
    return lines


__all__ = ["add_parser", "format_report", "run"]
