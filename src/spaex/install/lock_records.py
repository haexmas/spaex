"""The `install.lock` molecule records an install publishes, and its no-op test.

`spaex install` publishes a new generation only when the constitution body
or a molecule record differs from the live `install.lock` (Spec 016 FR-025).
This module reads the live lock and builds the records to compare against
it: the classic `atoms.constitution` contributor, hook-only and behavior
molecules, and the Spec 027 generic-atom paths each molecule owns.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from spaex.constitution.publish import CONSTITUTION_PATH
from spaex.constitution.resolve import (
    ResolvedConstitutionContribution,
    ResolvedMolecule,
)
from spaex.install.generic_atoms import DeliveredFile
from spaex.install.nix_packages import GENERATED_PACKAGES_PATH, ComposedFile
from spaex.io import transaction
from spaex.model.install_lock import (
    HookStatus,
    InstallLock,
    MoleculeEntry,
    SpeckitLockRecord,
)
from spaex.paths import composed_constitution_path
from spaex.util.errors import HaexError


def read_live_lock(repo_root: Path) -> InstallLock | None:
    """Read the published lock; `None` when it is missing or unreadable."""
    path = repo_root / transaction.SPAEX_DIR / transaction.INSTALL_LOCK_NAME
    if not path.exists():
        return None
    try:
        return InstallLock.from_json(path.read_bytes())
    except (OSError, ValueError, HaexError):
        return None


def live_generation_id(repo_root: Path) -> str | None:
    """Return the currently published generation ID, if one is available."""
    lock = read_live_lock(repo_root)
    return lock.generation_id if lock is not None else None


def is_no_op(
    repo_root: Path,
    expected_body: bytes | None,
    expected_records: Sequence[MoleculeEntry],
    *,
    allow_existing_behavior_artifact: bool = False,
) -> bool:
    """True when the published state already matches the desired body + molecule map.

    Compares the constitution body byte-for-byte AND the complete molecule
    list (contributor plus hook-only records with their ``hook_status``)
    against what is currently on disk. Fields under transaction metadata
    (generation_id, written_at) are ignored: they change on every
    publication and are the whole reason for having a no-op path.

    Body semantics:

    * ``expected_body`` is ``bytes``: ``constitution.md`` must exist with
      matching bytes.
    * ``expected_body`` is ``None``: no classic constitution contribution;
      ``constitution.md`` must not exist unless
      ``allow_existing_behavior_artifact`` is enabled for active behavior or
      project-local fragments.

    Molecule map: ``expected_records`` is sorted with the same key that
    ``publish_constitution`` uses, so equality is a direct tuple compare
    against the on-disk lock's already-sorted ``molecules`` field. This
    covers FR-025's "atom bytes unchanged, hook_status map unchanged"
    clean no-op case for arbitrary molecule counts (contributor +
    hook-only), not just the single-source MVP shape.
    """
    constitution_path = composed_constitution_path(repo_root)
    lock = read_live_lock(repo_root)
    if lock is None:
        return False
    if expected_body is None:
        # Behavior-only manifests also use `.spaex/constitution.md`. Their
        # molecule records now identify that shared output, so an existing
        # behavior artifact is valid even though there is no classic
        # atoms.constitution body in this install generation.
        if constitution_path.exists() and not allow_existing_behavior_artifact:
            return False
    else:
        if not constitution_path.exists():
            return False
        if constitution_path.read_bytes() != expected_body:
            return False
    expected_sorted = tuple(
        sorted(
            expected_records,
            key=lambda m: (m.id, m.source, m.revision, m.paths),
        )
    )
    return lock.molecules == expected_sorted


def contributor_matches_disk(
    repo_root: Path,
    contribution: ResolvedConstitutionContribution,
) -> bool:
    """Return whether disk records the current constitution contributor."""
    lock = read_live_lock(repo_root)
    if lock is None:
        return False
    source = contribution.source
    return any(
        record.id == source.id
        and record.source == source.source
        and record.revision == source.revision
        and record.paths == (CONSTITUTION_PATH,)
        for record in lock.molecules
    )


def has_behavior_fragments(resolved: Sequence[ResolvedMolecule]) -> bool:
    """Return whether the resolved set can trigger behavior orchestration."""
    return any(
        record.molecule_manifest is not None
        and (
            bool(record.molecule_manifest.atoms.get("behavior"))
            or bool(record.molecule_manifest.constitution_fragments)
        )
        for record in resolved
    )


def contributor_record(
    contribution: ResolvedConstitutionContribution,
    *,
    extra_paths: Sequence[str],
    hook_status: Mapping[str, HookStatus],
    speckit_records: Mapping[str, SpeckitLockRecord],
) -> MoleculeEntry:
    """The record of the classic `atoms.constitution` contributor.

    Matches what ``publish_constitution`` writes for it, so the no-op test
    can compare it with the live lock.
    """
    source = contribution.source
    return MoleculeEntry(
        id=source.id,
        source=source.source,
        revision=source.revision,
        paths=tuple(sorted({CONSTITUTION_PATH, *extra_paths})),
        hook_status=hook_status.get(source.id),
        speckit=speckit_records.get(source.id),
    )


def hook_only_records(
    resolved: list[ResolvedMolecule],
    *,
    contributing_ids: set[str],
    hook_status: dict[str, HookStatus],
    speckit_records: Mapping[str, SpeckitLockRecord] | None = None,
) -> list[MoleculeEntry]:
    """Build install.lock records without a classic constitution contribution.

    Behavior molecules use the shared composed constitution as their
    publication path, so they are recorded alongside hook-only molecules
    during every successful install. A rejected or deferred Composer result
    is rolled back by the surrounding generation transaction, so it cannot
    replace the last valid published behavior generation. This keeps
    install.lock's molecule list useful for both the legacy
    ``atoms.constitution`` path and the canonical ``atoms.behavior`` path.
    Hook-only records still use ``paths=()``. Records only appear here for
    molecules whose hook reached a status, whose Spec Kit integration was
    selected, or which contributed behavior fragments.
    """
    speckit_records = speckit_records or {}
    records: list[MoleculeEntry] = []
    for record in resolved:
        if record.molecule_id in contributing_ids:
            continue
        has_behavior = has_behavior_fragments((record,))
        has_hook_or_speckit = (
            record.install_hook is not None or record.molecule_id in speckit_records
        )
        has_recorded_hook_or_speckit = (
            record.molecule_id in hook_status or record.molecule_id in speckit_records
        )
        if not has_behavior and (
            not has_hook_or_speckit or not has_recorded_hook_or_speckit
        ):
            continue
        records.append(
            MoleculeEntry(
                id=record.molecule_id,
                source=record.source_url,
                revision=record.revision,
                paths=(CONSTITUTION_PATH,) if has_behavior else (),
                hook_status=hook_status.get(record.molecule_id),
                speckit=speckit_records.get(record.molecule_id),
            )
        )
    return records


def generic_atom_paths_for_molecule(
    molecule_id: str,
    *,
    delivered_files: Sequence[DeliveredFile],
    composed_packages: ComposedFile | None,
) -> tuple[str, ...]:
    """Every Spec 027 generic-atom path `molecule_id` owns this generation.

    Used to fold the classic constitution contributor's own generic-atom
    paths into its dedicated `install.lock` entry (built separately by
    `publish_constitution`, not by `augment_records_with_generic_atoms`).
    """
    paths = {file.path for file in delivered_files if file.owning_molecule_id == molecule_id}
    if composed_packages is not None and molecule_id in composed_packages.contributing_molecule_ids:
        paths.add(GENERATED_PACKAGES_PATH)
    return tuple(sorted(paths))


def augment_records_with_generic_atoms(
    records: Sequence[MoleculeEntry],
    *,
    resolved: Sequence[ResolvedMolecule],
    delivered_files: Sequence[DeliveredFile],
    composed_packages: ComposedFile | None,
    exclude_ids: frozenset[str] = frozenset(),
) -> list[MoleculeEntry]:
    """Fold Spec 027 exclusive/composable generic-atom paths into install.lock.

    Extends whatever record ``hook_only_records`` already built for each
    molecule with its exclusive-category paths, plus the shared
    composed-packages path for every one of its contributing molecules.
    Creates a fresh record for a molecule that contributes *only* generic
    atoms and therefore has no existing entry (no behavior fragments, no
    install_hook, no Spec Kit selection) — without this, such a molecule's
    delivered files would have nowhere to be recorded.

    ``exclude_ids`` (the legacy ``atoms.constitution`` contributor, built
    and appended separately by the caller) is never folded in nor given a
    fresh entry here, even if it also happens to declare a generic atom —
    avoiding a duplicate ``molecules[]`` entry for the same id. The caller
    instead folds that molecule's generic-atom paths into its own dedicated
    entry via ``generic_atom_paths_for_molecule`` and
    ``publish_constitution``'s ``contributor_extra_paths``.
    """
    paths_by_molecule: dict[str, list[str]] = {}
    for file in delivered_files:
        if file.owning_molecule_id in exclude_ids:
            continue
        paths_by_molecule.setdefault(file.owning_molecule_id, []).append(file.path)
    composed_owner_ids = (
        set(composed_packages.contributing_molecule_ids) - exclude_ids
        if composed_packages is not None
        else set()
    )

    result: list[MoleculeEntry] = []
    seen: set[str] = set()
    for record in records:
        extra = tuple(paths_by_molecule.get(record.id, ()))
        if record.id in composed_owner_ids:
            extra = (*extra, GENERATED_PACKAGES_PATH)
        if extra:
            record = MoleculeEntry(
                id=record.id,
                source=record.source,
                revision=record.revision,
                paths=tuple(sorted(set(record.paths) | set(extra))),
                hook_status=record.hook_status,
                speckit=record.speckit,
            )
        result.append(record)
        seen.add(record.id)

    remaining_ids = (set(paths_by_molecule) | composed_owner_ids) - seen
    resolved_by_id = {rm.molecule_id: rm for rm in resolved}
    for molecule_id in sorted(remaining_ids):
        extra = tuple(paths_by_molecule.get(molecule_id, ()))
        if molecule_id in composed_owner_ids:
            extra = (*extra, GENERATED_PACKAGES_PATH)
        rm = resolved_by_id[molecule_id]
        result.append(
            MoleculeEntry(
                id=molecule_id,
                source=rm.source_url,
                revision=rm.revision,
                paths=tuple(sorted(extra)),
            )
        )
    return result
