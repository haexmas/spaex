"""Local-only constitution freshness recomputation (research.md R4, Spec 028)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from spaex.behavior.decisions import DecisionsStoreError
from spaex.behavior.fragment import BehaviorFragment, FragmentValidationError
from spaex.behavior.orchestrate import CONSTITUTION_D_DIRNAME
from spaex.behavior.render import RenderError, is_composed
from spaex.behavior.state import assess, diagnose
from spaex.install.lock_records import read_live_lock
from spaex.paths import (
    COMPOSED_CONSTITUTION_RELATIVE_PATH,
    SPAEX_DIRNAME,
    composed_constitution_path,
)


@dataclass(frozen=True)
class ConstitutionState:
    """Whether the composed file is stale, and what the analysis still owes (Spec 032)."""

    stale: bool = False
    unanalyzed_fragments: tuple[str, ...] = ()
    open_contradiction_count: int = 0
    open_duplicate_count: int = 0


def check_constitution_staleness(repo_root: Path) -> bool:
    """Whether `.spaex/constitution.md` is stale against its own fragments."""
    return constitution_state(repo_root).stale


def constitution_state(repo_root: Path) -> ConstitutionState:
    """Staleness of `.spaex/constitution.md` and the state of its analysis.

    Spec 030: renders the expected text purely from the already-materialized,
    git-tracked fragments and decisions (research R4, R12) - the same
    comparison `spaex constitution build --check` makes, without its
    resolve/materialize step, so this never touches the network or the local
    molecule cache. Stale means: the file is missing, is format version 1, or
    differs from a fresh render. Fragments that are not analyzed and findings
    that are open do not make the file stale; they are reported next to it.
    Without fragments a file is stale unless it looks like one that
    `atoms.constitution` published: not composed, and owned in `install.lock`.
    Whether its text is the published one only `--check` can tell.
    """
    constitution_d = repo_root / SPAEX_DIRNAME / CONSTITUTION_D_DIRNAME
    fragments: list[BehaviorFragment] = []
    invalid_fragment = False
    if constitution_d.is_dir():
        for scope_dir in sorted(p for p in constitution_d.iterdir() if p.is_dir()):
            for fragment_path in sorted(scope_dir.glob("*.md")):
                try:
                    fragments.append(
                        BehaviorFragment.from_file(fragment_path, molecule_id=scope_dir.name)
                    )
                except (OSError, UnicodeError, FragmentValidationError):
                    invalid_fragment = True

    if invalid_fragment:
        return ConstitutionState(stale=True)

    path = composed_constitution_path(repo_root)
    if not fragments:
        return ConstitutionState(
            stale=path.exists()
            and (
                is_composed(path.read_text(encoding="utf-8"))
                or not _owned_by_a_molecule(repo_root)
            )
        )

    try:
        assessment = assess(
            fragments, repo_root=repo_root, spaex_dir=repo_root / SPAEX_DIRNAME
        )
        existing = path.read_text(encoding="utf-8") if path.exists() else None
        return ConstitutionState(
            stale=diagnose(assessment, existing) in ("missing", "version", "out-of-date"),
            unanalyzed_fragments=assessment.unanalyzed,
            open_contradiction_count=len(assessment.open_contradictions),
            open_duplicate_count=sum(
                finding.kind == "duplicate" for finding in assessment.open_findings
            ),
        )
    except (DecisionsStoreError, RenderError):
        return ConstitutionState(stale=True)


def _owned_by_a_molecule(repo_root: Path) -> bool:
    lock = read_live_lock(repo_root)
    return lock is not None and any(
        COMPOSED_CONSTITUTION_RELATIVE_PATH in molecule.paths for molecule in lock.molecules
    )
