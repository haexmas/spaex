"""Execute one molecule's install_hook and report its outcome (Spec 016).

The hook runner is invoked by `cli/install.py::run` in effective-priority
order after every atom has been staged into the Spec-008 generation and
before publication (FR-009 through FR-011). `run_hooks` runs every
declared hook in that order and applies each molecule's on_failure policy;
transaction rollback and install.lock hook_status recording live in the
caller. `run_install_hook` owns the per-hook invocation contract:

* interpreter probing (`shutil.which`), no store call on miss (FR-013 aux);
* on-demand molecule-tree materialization via Spec 017's
  `molecule_store.get_or_extract()`;
* execution-time script-path containment against the returned molecule
  directory on EVERY invocation, including cache hits (FR-014, FR-015);
* subprocess launch with cwd = consumer repo root, complete stdio + env
  inheritance (FR-012, FR-013). Any project-repository side effects from
  that subprocess belong to the explicitly adopted molecule hook; spaex core
  does not author project instruction files.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from spaex.constitution.resolve import ResolvedMolecule
from spaex.git import molecule_store
from spaex.install.git_env import git_environment
from spaex.model.install_lock import HookStatus
from spaex.util import exit_codes
from spaex.util.errors import (
    HaexError,
    MoleculeTreeExtractionError,
    MoleculeTreePathNotFoundError,
)
from spaex.util.path_containment import PathEscapeError, canonicalise_within


class HookOutcomeKind(Enum):
    OK = auto()
    NONZERO_EXIT = auto()
    LAUNCH_FAILURE = auto()
    INTERRUPTED = auto()


@dataclass(frozen=True)
class HookOutcome:
    kind: HookOutcomeKind
    reason: str | None = None
    exit_code: int | None = None


def _launch_failure(reason: str) -> HookOutcome:
    """Build a launch-failure outcome with the supplied machine-readable reason."""
    return HookOutcome(kind=HookOutcomeKind.LAUNCH_FAILURE, reason=reason)


def run_install_hook(
    resolved: ResolvedMolecule,
    consumer_repo_root: Path,
    state_root: Path,
    scope: str = "project",
) -> HookOutcome:
    """Run one molecule's install_hook. Never raises for hook-domain failures.

    The molecule's `install_hook` MUST be non-None; a caller for a
    hook-less molecule should record the skip itself rather than dispatch
    here. Every failure mode below returns a HookOutcome the orchestrator
    translates into hook_status and (per on_failure policy) transaction
    rollback.

    ``scope`` (Spec 029) is exported to the hook as ``SPAEX_SCOPE``
    (``project`` or ``local``) so a hook can place its outputs accordingly.
    """
    hook = resolved.install_hook
    assert hook is not None, "run_install_hook requires a molecule with install_hook"

    if shutil.which(hook.interpreter) is None:
        return _launch_failure("interpreter_not_on_path")

    try:
        molecule_dir = molecule_store.get_or_extract(
            resolved.repo_dir,
            resolved.source_url,
            resolved.revision,
            resolved.molecule_path,
            state_root,
        )
    except (MoleculeTreePathNotFoundError, MoleculeTreeExtractionError, OSError):
        return _launch_failure("molecule_tree_unavailable")

    try:
        canonical_target = canonicalise_within(molecule_dir, molecule_dir / hook.script)
    except PathEscapeError:
        return _launch_failure("path_containment_failure")

    argv = [hook.interpreter, str(canonical_target), *hook.args]
    try:
        completed = subprocess.run(
            argv,
            cwd=consumer_repo_root,
            check=False,
            env={**git_environment(), "SPAEX_SCOPE": scope},
        )
    except KeyboardInterrupt:
        return HookOutcome(kind=HookOutcomeKind.INTERRUPTED, reason="interrupted")
    except OSError:
        return _launch_failure("process_launch_oserror")

    if completed.returncode == 0:
        return HookOutcome(kind=HookOutcomeKind.OK)
    return HookOutcome(
        kind=HookOutcomeKind.NONZERO_EXIT,
        exit_code=completed.returncode,
    )


def run_hooks(
    resolved: list[ResolvedMolecule],
    *,
    repo_root: Path,
    state_root: Path,
    skip_hooks: bool = False,
    scope: str = "project",
    observe: Callable[[ResolvedMolecule], AbstractContextManager[object]] | None = None,
) -> dict[str, HookStatus]:
    """Hook orchestration with per-molecule on_failure policy.

    Iterates ``resolved`` in the resolver's canonical order (the sort
    key ``(effective_priority, molecule_id.encode("utf-8"))`` applied
    ascending in `resolve_install_inputs`), satisfying FR-010. Every
    declared install_hook is invoked, whether the molecule contributes
    to the constitution or is hook-only (FR-007).

    A non-OK outcome under ``on_failure="abort"`` raises ``install-failed``
    with ``molecule_id`` + ``hook_failure`` context (FR-016, FR-017),
    which trips the Spec-008 stage-generation rollback via the enclosing
    ``stage_constitution`` context and, upstream, ``write_and_reinstall``'s
    ``.spaex/manifest.json`` restore. A non-OK outcome under ``on_failure="warn"``
    records ``hook_status="failed"``, emits ONE ``WARN:`` line on stderr
    naming the molecule id and failure reason (after the hook subprocess
    has exited so its inherited stderr is never prefixed, FR-019), and
    continues with the next molecule (FR-018, FR-022).

    When ``skip_hooks`` is true (Spec 016 FR-026), no hook subprocess is
    launched; every resolved molecule declaring ``install_hook`` is
    recorded as ``hook_status="skipped"`` (FR-023, FR-028).

    Spec 029: ``scope`` is exported to each hook as ``SPAEX_SCOPE``, and
    ``observe`` (local scope only) wraps each hook run in a repository
    side-effect guard.
    """
    statuses: dict[str, HookStatus] = {}
    for record in resolved:
        if record.install_hook is None:
            continue
        if skip_hooks:
            statuses[record.molecule_id] = "skipped"
            continue
        with observe(record) if observe is not None else nullcontext():
            outcome = run_install_hook(
                record,
                consumer_repo_root=repo_root,
                state_root=state_root,
                scope=scope,
            )
        if outcome.kind is HookOutcomeKind.OK:
            statuses[record.molecule_id] = "ok"
            continue
        reason = outcome.reason or (
            f"exit_{outcome.exit_code}"
            if outcome.exit_code is not None
            else outcome.kind.name.lower()
        )
        if record.install_hook.on_failure == "warn":
            statuses[record.molecule_id] = "failed"
            sys.stderr.write(
                f"WARN: molecule {record.molecule_id} install_hook failed "
                f"({reason})\n"
            )
            sys.stderr.flush()
            continue
        raise HaexError(
            message=(
                f"install_hook for molecule {record.molecule_id!r} failed: {reason}"
            ),
            context={
                "molecule_id": record.molecule_id,
                "hook_failure": reason,
            },
            diagnostic_key="install-failed",
            exit_code=exit_codes.INPUT_REFUSE,
        )
    return statuses
