"""Spec 023 behavior CLI subcommands.

Exposes the `spaex install --global` handler and `spaex constitution build`
(T055, contracts/cli-surface.md). `spaex constitution trace` lives in
`cli/constitution_trace.py`.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from spaex.behavior import bootstrap
from spaex.behavior import orchestrate as behavior_orchestrate
from spaex.behavior import render as behavior_render
from spaex.behavior import state as behavior_state
from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.materialize import project_local_from_config
from spaex.cli.install import _load_consumer_manifest
from spaex.constitution.resolve import ResolvedMolecule, resolve_install_inputs
from spaex.install.lock import OwnerToken
from spaex.install.manifest_lock import (
    DEFAULT_LOCK_TIMEOUT_SECONDS,
    ManifestLockContext,
    active_manifest_lock_path,
)
from spaex.io.state import default_state_root, transaction_paths
from spaex.io.writer_lock import ConstitutionWriterLock
from spaex.paths import composed_constitution_path
from spaex.util import exit_codes
from spaex.util.errors import HaexError


def run_install_global(args: argparse.Namespace) -> int:
    """Install / upgrade / check the global bootstrap block per runtime."""
    runtimes_arg = getattr(args, "global_runtimes", None)
    runtimes = _parse_runtimes(runtimes_arg)
    dry_run = bool(getattr(args, "dry_run", False))
    check_only = bool(getattr(args, "check_only", False))

    if check_only:
        ok = bootstrap.check(runtimes)
        if ok:
            sys.stdout.write(
                "spaex bootstrap: every target is at the current version\n"
            )
            return exit_codes.SUCCESS
        sys.stdout.write(
            "spaex bootstrap: at least one target is missing or older\n"
        )
        return 1

    try:
        outcomes = bootstrap.install(runtimes, dry_run=dry_run)
    except bootstrap.BootstrapError:
        raise
    for outcome in outcomes:
        sys.stdout.write(
            f"{outcome.runtime.value:<8} {outcome.action:<10} {outcome.target}\n"
        )
    return exit_codes.SUCCESS


def run_constitution_build(args: argparse.Namespace) -> int:
    """`spaex constitution build` (T055, reworked by Spec 030).

    Renders `.spaex/constitution.md` from the current fragments and the
    persisted decisions, standing in for the behavior-harness slice of a full
    `spaex install` (no Spec 008 `constitution.md`/hooks/`install.lock`
    publish here). No model is called (Spec 032): `--check` compares the file
    with a fresh render and reports fragments that are not analyzed and
    contradictions that are open; `spaex analyze` is what analyzes.
    """
    repo_root = Path(args.repo_root).resolve()
    state_root = default_state_root()
    check_only = bool(getattr(args, "check_only", False))

    if check_only:
        resolved, project_local, published = _build_inputs(repo_root, state_root)
        return _check_build(
            repo_root=repo_root,
            state_root=state_root,
            resolved=resolved,
            project_local=project_local,
            published=published,
        )

    # The same locks as install and analyze, which write the same files.
    timeout = getattr(args, "lock_timeout", DEFAULT_LOCK_TIMEOUT_SECONDS)
    paths = transaction_paths(repo_root, state_root)
    with ManifestLockContext(
        active_manifest_lock_path(repo_root), timeout_seconds=timeout
    ), ConstitutionWriterLock(paths.mutex, OwnerToken.emit()):
        resolved, project_local, _published = _build_inputs(repo_root, state_root)
        outcome = behavior_orchestrate.run(
            repo_root=repo_root,
            state_root=state_root,
            resolved=resolved,
            project_local=project_local,
        )
    _report_constitution_build(outcome)
    return exit_codes.SUCCESS


def _build_inputs(
    repo_root: Path, state_root: Path
) -> tuple[list[ResolvedMolecule], Sequence[BehaviorFragment], bytes | None]:
    """Molecules, project-local fragments and the `atoms.constitution` bytes, if any."""
    manifest = _load_consumer_manifest(repo_root)
    project_local = project_local_from_config(
        getattr(manifest, "local_fragments", ()), repo_root=repo_root
    )
    contributions, resolved = resolve_install_inputs(manifest, state_root)
    published = b"\n".join(c.body for c in contributions) if contributions else None
    return resolved, project_local, published


_CHECK_MESSAGES = {
    "missing": "is missing",
    "version": "is format version 1 (out of date)",
    "out-of-date": "differs from a fresh render of the fragments and decisions",
}


def _check_build(
    *,
    repo_root: Path,
    state_root: Path,
    resolved: Sequence[ResolvedMolecule],
    project_local: Sequence[BehaviorFragment],
    published: bytes | None,
) -> int:
    """`--check`: compare the file with a fresh render and the analysis state.

    Never invokes the model (contracts/cli-surface-delta.md): the expected
    text is a pure function of the fragments and the valid decisions, and what
    is analyzed and what is open is read from `decisions.json`.
    """
    assessment = behavior_orchestrate.current_assessment(
        repo_root=repo_root,
        state_root=state_root,
        resolved=resolved,
        project_local=project_local,
    )
    path = composed_constitution_path(repo_root)
    if assessment is None:
        if not path.exists():
            if published is not None:
                sys.stdout.write(
                    "spaex constitution build --check: .spaex/constitution.md is missing; "
                    "run `spaex install` to fix it\n"
                )
                return 1
            sys.stdout.write(
                "spaex constitution build --check: no active fragments, "
                ".spaex/constitution.md is absent as expected\n"
            )
            return exit_codes.SUCCESS
        if path.read_bytes() == published:
            sys.stdout.write(
                "spaex constitution build --check: no active fragments, "
                ".spaex/constitution.md is current\n"
            )
            return exit_codes.SUCCESS
        sys.stdout.write(
            "spaex constitution build --check: .spaex/constitution.md exists but "
            "no fragment is active and no molecule publishes this text; "
            "run `spaex install` to fix it\n"
        )
        return 1
    existing = path.read_text(encoding="utf-8") if path.exists() else None
    try:
        diagnosis = behavior_state.diagnose(assessment, existing)
    except behavior_render.RenderError as exc:
        sys.stdout.write(
            "spaex constitution build --check: saved decisions conflict; "
            f"{exc}\n"
        )
        return 1
    if diagnosis == "current":
        sys.stdout.write(
            "spaex constitution build --check: .spaex/constitution.md is current\n"
        )
        return exit_codes.SUCCESS
    if diagnosis == "unanalyzed":
        sys.stdout.write(
            "spaex constitution build --check: .spaex/constitution.md is current, but "
            f"{len(assessment.unanalyzed)} fragment(s) are not analyzed "
            f"({', '.join(assessment.unanalyzed)}); run `spaex analyze`\n"
        )
        return 1
    if diagnosis == "open-contradiction":
        sys.stdout.write(
            "spaex constitution build --check: .spaex/constitution.md is current, but "
            f"{len(assessment.open_contradictions)} contradiction(s) are open:\n"
        )
        for finding in assessment.open_contradictions:
            sys.stdout.write(
                f"  {finding.summary} "
                f"({', '.join(ref.scoped_id for ref in finding.passages)})\n"
            )
        sys.stdout.write("run `spaex analyze` in a terminal to decide them\n")
        return 1
    sys.stdout.write(
        f"spaex constitution build --check: .spaex/constitution.md "
        f"{_CHECK_MESSAGES[diagnosis]}; run `spaex install` or "
        "`spaex constitution build` to fix it\n"
    )
    return 1


def _report_constitution_build(outcome: behavior_orchestrate.BehaviorOutcome) -> None:
    sys.stdout.write(
        behavior_orchestrate.outcome_report(outcome)
        or "spaex constitution build: nothing to do (no fragments)\n"
    )


def maybe_emit_no_bootstrap_hint() -> None:
    """T036: point the operator at `spaex install --global` when none present.

    Called at the end of a per-project install. Runs `bootstrap.check` for
    every default runtime; if none carry the block, emits one stderr hint.
    Safe to call unconditionally; a broken resolver (e.g. malformed Gemini
    settings) is silently ignored so a bad user config never breaks the
    per-project install.
    """
    if _any_runtime_bootstrapped():
        return
    sys.stderr.write(
        "hint: no runtime global bootstrap detected on this machine; "
        "run `spaex install --global` so agent runtimes discover "
        ".spaex/constitution.md "
        "(FR-023, contracts/cli-surface.md)\n"
    )


def maybe_emit_local_bootstrap_hint() -> None:
    """Spec 029: a local behavior document needs bootstrap block version 3 or newer.

    Emits one stderr hint when no runtime carries the current block, so the
    operator's agents would not read `.spaex/local/constitution.md`.
    """
    if _any_runtime_bootstrapped():
        return
    sys.stderr.write(
        "hint: run `spaex install --global` so agent runtimes also read "
        ".spaex/local/constitution.md (bootstrap block version "
        f"{bootstrap.BLOCK_VERSION})\n"
    )


def _any_runtime_bootstrapped() -> bool:
    """Whether any runtime carries the current block; a broken config counts as no."""
    for runtime in bootstrap.ALL_RUNTIMES:
        try:
            if bootstrap.check([runtime]):
                return True
        except (HaexError, OSError, ValueError):
            continue
    return False


def _parse_runtimes(raw: str | None) -> list[bootstrap.Runtime]:
    if not raw:
        return list(bootstrap.ALL_RUNTIMES)
    names = [name.strip() for name in raw.split(",") if name.strip()]
    parsed: list[bootstrap.Runtime] = []
    for name in names:
        try:
            parsed.append(bootstrap.Runtime(name))
        except ValueError as exc:
            raise HaexError(
                message=(
                    f"unknown runtime {name!r}; expected one of "
                    f"{[r.value for r in bootstrap.ALL_RUNTIMES]}"
                ),
                diagnostic_key="behavior-bootstrap-unknown-runtime",
                exit_code=exit_codes.USAGE,
                hint="Pass a comma-separated list of claude, codex, gemini.",
            ) from exc
    return parsed


__all__ = [
    "maybe_emit_no_bootstrap_hint",
    "run_constitution_build",
    "run_install_global",
]
