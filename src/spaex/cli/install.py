"""`spaex install` handler (Spec 008, US1 MVP).

Resolves `.spaex/manifest.json`'s adopted atoms and publishes a new generation
via the rename-swap primitive. Idempotent: a re-invocation with an
unchanged effective input set is a no-op and reports "no changes" without
allocating a new generation ID or touching disk.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

from spaex.behavior import orchestrate as behavior_orchestrate
from spaex.behavior.fragment import BehaviorFragment
from spaex.behavior.materialize import project_local_from_config
from spaex.constitution.publish import publish_constitution, stage_constitution
from spaex.constitution.resolve import (
    ResolvedConstitutionContribution,
    ResolvedMolecule,
    resolve_install_inputs,
)
from spaex.install import inflight, local_publish, local_scope
from spaex.install.generic_atoms import (
    DeliveredFile,
    collect_exclusive_atoms,
    delivered_files_on_disk,
)
from spaex.install.hook_runner import run_hooks
from spaex.install.lock import OwnerToken
from spaex.install.lock_records import (
    augment_records_with_generic_atoms,
    contributor_matches_disk,
    contributor_record,
    generic_atom_paths_for_molecule,
    has_behavior_fragments,
    hook_only_records,
    is_no_op,
    live_generation_id,
    read_live_lock,
)
from spaex.install.manifest_lock import (
    DEFAULT_LOCK_TIMEOUT_SECONDS,
    ManifestLockContext,
    active_manifest_lock_path,
)
from spaex.install.nix_packages import (
    GENERATED_PACKAGES_PATH,
    collect_package_fragments,
)
from spaex.install.nix_packages import compose as compose_nix_packages
from spaex.install.preserve import (
    preserve_generation_for_behavior,
    preserved_behavior_files,
    preserved_project_local_files,
)
from spaex.integrations.speckit import emit_results, prepare_install
from spaex.io import transaction
from spaex.io.state import default_state_root, transaction_paths
from spaex.io.writer_lock import ConstitutionWriterLock
from spaex.model.consumer_manifest import ConsumerManifest
from spaex.model.install_lock import InstallLock
from spaex.paths import MANIFEST_RELATIVE_PATH, manifest_path
from spaex.skills.installer import pending_external_skill_molecules
from spaex.util import exit_codes
from spaex.util.errors import ConstitutionAlreadyAdoptedError, HaexError


def _load_consumer_manifest(repo_root: Path) -> ConsumerManifest:
    """Load and validate the consumer's v4 harness manifest."""
    path = manifest_path(repo_root)
    if not path.exists():
        raise HaexError(
            message=f"{MANIFEST_RELATIVE_PATH} not found",
            context={"path": str(path)},
            diagnostic_key="spaex-json-missing",
            exit_code=exit_codes.INCOMPLETE_TRANSACTION,
            hint=(
                "Create `.spaex/manifest.json` and retry."
            ),
        )
    raw = path.read_bytes()
    try:
        return ConsumerManifest.from_json(raw)
    except (ValueError, KeyError) as exc:
        raise HaexError(
            message=f"{MANIFEST_RELATIVE_PATH} is not a valid v4 manifest: {exc}",
            diagnostic_key="spaex-manifest-invalid",
            exit_code=exit_codes.INCOMPLETE_TRANSACTION,
            hint=(
                "Repair `.spaex/manifest.json` and retry."
            ),
        ) from exc


def _report_pending_external_skills(resolved: Sequence[ResolvedMolecule]) -> None:
    """FR-011: report `external_skills` as pending; never install them here."""
    pending = pending_external_skill_molecules(resolved)
    if not pending:
        return
    count = 0
    for record in pending:
        assert record.molecule_manifest is not None
        count += len(record.molecule_manifest.external_skills)
    sys.stdout.write(
        f"{count} external skill reference(s) pending across {len(pending)} molecule(s); "
        "run `spaex skills install` to install them\n"
    )


def run(
    args: argparse.Namespace,
    *,
    held_manifest_lock: ManifestLockContext | None = None,
) -> int:
    """`haex install` — US1 MVP: publish resolved atoms as a new generation.

    When ``held_manifest_lock`` is passed, install reuses the caller's
    acquired manifest lock via reference counting (Spec 013 T071). Standalone
    invocations acquire the manifest lock themselves before reading
    ``.spaex/manifest.json``; the install mutex is acquired second per FR-026.
    """
    repo_root = Path(args.repo_root).resolve()
    state_root = default_state_root()
    timeout_seconds = getattr(args, "lock_timeout", DEFAULT_LOCK_TIMEOUT_SECONDS)
    if timeout_seconds is None:
        timeout_seconds = DEFAULT_LOCK_TIMEOUT_SECONDS
    manifest_lock = (
        held_manifest_lock
        if held_manifest_lock is not None
        else ManifestLockContext(
            active_manifest_lock_path(repo_root),
            timeout_seconds=timeout_seconds,
        )
    )

    try:
        paths = transaction_paths(repo_root, state_root)
        with manifest_lock, ConstitutionWriterLock(paths.mutex, OwnerToken.emit()):
            _install(args, repo_root=repo_root, state_root=state_root)
            return exit_codes.SUCCESS
    except HaexError:
        raise
    except (OSError, ValueError) as exc:
        raise HaexError(
            message=f"install failed: {exc}",
            diagnostic_key="install-failed",
            exit_code=exit_codes.INPUT_REFUSE,
        ) from exc


def _install(args: argparse.Namespace, *, repo_root: Path, state_root: Path) -> None:
    """Resolve, run hooks, publish if anything changed, then compose behavior.

    Runs under the manifest lock and the constitution writer lock. A manifest
    without an `atoms.constitution` contributor (a valid post-`spaex remove`
    state, or only hook-only and behavior molecules) publishes an empty
    classic constitution; its hooks still run and land a per-molecule
    hook_status record in install.lock (Spec 016 FR-007, FR-021).
    """
    skip_hooks = bool(getattr(args, "skip_hooks", False))
    live_root = repo_root / transaction.SPAEX_DIR
    # A missing live tree with a retained previous generation is the
    # one recovery step that must precede resolution: a failed retry
    # must not leave the repository without its last good generation.
    inflight.restore_previous_generation(live_root)
    inflight.clean_stale_siblings(live_root)

    manifest = _load_consumer_manifest(repo_root)
    local_entries = getattr(manifest, "local_fragments", ())
    project_local = project_local_from_config(local_entries, repo_root=repo_root)
    preserved_local_files = preserved_project_local_files(repo_root, local_entries)
    contributions, resolved = resolve_install_inputs(manifest, state_root)
    _report_pending_external_skills(resolved)
    delivered_files = collect_exclusive_atoms(resolved, repo_root=repo_root)
    composed_packages = compose_nix_packages(collect_package_fragments(resolved))
    extra_spaex_files = (
        (transaction.StagedFile(
            GENERATED_PACKAGES_PATH.removeprefix(f"{transaction.SPAEX_DIR}/"),
            composed_packages.to_json_bytes(),
        ),)
        if composed_packages is not None
        else ()
    )
    behavior_active = bool(project_local) or has_behavior_fragments(resolved)
    preserved_files = (
        *preserved_local_files,
        *(preserved_behavior_files(repo_root) if behavior_active else ()),
        *local_publish.preserved_files(repo_root),
    )
    contributing_ids = {contribution.source.id for contribution in contributions}
    existing_lock = read_live_lock(repo_root)

    contribution = _single_contribution(contributions)
    assembled_body = (
        b"\n".join(contribution.body for contribution in contributions)
        if contribution is not None
        else None
    )
    # Hooks MUST run on every invocation per FR-024. The full no-op
    # decision (FR-025) is made AFTER hooks run, based on the complete
    # hook_status map.
    with _stage_for_hooks(
        contributions,
        contribution,
        assembled_body,
        resolved=resolved,
        repo_root=repo_root,
        state_root=state_root,
        preserved_files=preserved_files,
        skip_hooks=skip_hooks,
    ):
        hook_status = run_hooks(
            resolved,
            repo_root=repo_root,
            state_root=state_root,
            skip_hooks=skip_hooks,
        )

    speckit_records = prepare_install(
        resolved,
        repo_root=repo_root,
        existing_lock=existing_lock,
        explicit_selection=getattr(args, "speckit_agents", None),
        disabled=bool(getattr(args, "no_speckit_integrations", False)),
    )
    emit_results(speckit_records)
    local_plan = _prepare_local_scope(
        args,
        repo_root=repo_root,
        state_root=state_root,
        manifest=manifest,
        resolved=resolved,
        delivered_files=delivered_files,
        existing_lock=existing_lock,
        skip_hooks=skip_hooks,
    )

    other_records = augment_records_with_generic_atoms(
        hook_only_records(
            resolved,
            contributing_ids=contributing_ids,
            hook_status=hook_status,
            speckit_records=speckit_records,
        ),
        resolved=resolved,
        delivered_files=delivered_files,
        composed_packages=composed_packages,
        exclude_ids=frozenset(contributing_ids),
    )
    # FR-025: publish only when the complete post-hook state (atom bytes
    # AND every molecule's hook_status, contributor + hook-only) differs
    # from disk. A hook_status delta with unchanged atom bytes still
    # publishes a new generation carrying only that delta.
    contributor_extra_paths: tuple[str, ...] = ()
    if contribution is None:
        project_no_op = is_no_op(
            repo_root,
            None,
            other_records,
            allow_existing_behavior_artifact=behavior_active,
        )
    else:
        # The contributor's own record is built separately (here and inside
        # `publish_constitution`), which is why it is excluded above: fold in
        # any generic-atom paths *this same* molecule also owns, so a molecule
        # declaring both `atoms.constitution` and a Spec 027 category gets
        # every path it contributed recorded against its one entry.
        contributor_extra_paths = generic_atom_paths_for_molecule(
            contribution.source.id,
            delivered_files=delivered_files,
            composed_packages=composed_packages,
        )
        expected_records = [
            contributor_record(
                contribution,
                extra_paths=contributor_extra_paths,
                hook_status=hook_status,
                speckit_records=speckit_records,
            ),
            *other_records,
        ]
        project_no_op = is_no_op(repo_root, assembled_body, expected_records)
    # The lock can be current while a generated file is missing or edited.
    project_no_op = (
        project_no_op
        and delivered_files_on_disk(delivered_files, repo_root=repo_root)
        and all(
            (live_root / staged.relative_path).is_file()
            and (live_root / staged.relative_path).read_bytes() == staged.data
            for staged in extra_spaex_files
        )
    )

    def compose_behavior() -> None:
        _run_behavior_pipeline(
            repo_root=repo_root,
            state_root=state_root,
            resolved=resolved,
            project_local=project_local,
            local_plan=local_plan,
        )

    def generation_context() -> AbstractContextManager[None]:
        return preserve_generation_for_behavior(
            repo_root, resolved, project_local, local_active=local_plan.active
        )

    if project_no_op and local_plan.is_no_op:
        inflight.clean_stale_siblings(live_root, remove_prev=True)
        sys.stdout.write("no changes\n")
        with generation_context():
            compose_behavior()
        local_scope.reconcile_exclusions(repo_root)
        return

    with generation_context():
        if not project_no_op:
            publish_constitution(
                contributions,
                repo_root,
                state_root=state_root,
                hook_status=(
                    hook_status.get(contribution.source.id)
                    if contribution is not None
                    else None
                ),
                hook_only_records=tuple(other_records),
                speckit_records=(
                    speckit_records.publication_records if speckit_records else None
                ),
                preserved_files=preserved_files,
                extra_spaex_files=extra_spaex_files,
                delivered_files=delivered_files,
                contributor_extra_paths=contributor_extra_paths,
            )
            empty = "" if contribution is not None or other_records else "empty "
            sys.stdout.write(
                f"installed {empty}generation {live_generation_id(repo_root)}\n"
            )
        _publish_local_scope(repo_root, local_plan, state_root=state_root)
        compose_behavior()
    local_scope.reconcile_exclusions(repo_root)


def _single_contribution(
    contributions: Sequence[ResolvedConstitutionContribution],
) -> ResolvedConstitutionContribution | None:
    """The one `atoms.constitution` contributor, `None` when there is none.

    Several files from one molecule are one contribution; several molecules
    are refused.
    """
    if not contributions:
        return None
    molecule_ids = sorted({contribution.source.id for contribution in contributions})
    if len(molecule_ids) != 1:
        raise ConstitutionAlreadyAdoptedError(
            message=(
                "multiple constitution contributions are not supported; "
                f"currently resolved molecules: {', '.join(molecule_ids)}"
            ),
            context={"molecules": ",".join(molecule_ids)},
        )
    return contributions[0]


def _stage_for_hooks(
    contributions: Sequence[ResolvedConstitutionContribution],
    contribution: ResolvedConstitutionContribution | None,
    assembled_body: bytes | None,
    *,
    resolved: Sequence[ResolvedMolecule],
    repo_root: Path,
    state_root: Path,
    preserved_files: Sequence[transaction.StagedFile],
    skip_hooks: bool,
) -> AbstractContextManager[object]:
    """Stage the incoming constitution while hooks run, when they would miss it.

    Only when a hook will run and the published body or contributor differs
    from the incoming one; otherwise the hook already sees the correct
    constitution on disk.
    """
    if contribution is None or skip_hooks:
        return nullcontext()
    if not any(record.install_hook is not None for record in resolved):
        return nullcontext()
    constitution_path = repo_root / transaction.SPAEX_DIR / transaction.CONSTITUTION_NAME
    body_matches_disk = (
        constitution_path.exists() and constitution_path.read_bytes() == assembled_body
    )
    if body_matches_disk and contributor_matches_disk(repo_root, contribution):
        return nullcontext()
    return stage_constitution(
        contributions,
        repo_root,
        state_root=state_root,
        preserved_files=preserved_files,
    )


def _prepare_local_scope(
    args: argparse.Namespace,
    *,
    repo_root: Path,
    state_root: Path,
    manifest: ConsumerManifest,
    resolved: Sequence[ResolvedMolecule],
    delivered_files: Sequence[DeliveredFile],
    existing_lock: InstallLock | None,
    skip_hooks: bool,
) -> local_scope.LocalPlan:
    """Spec 029: validate local scope and run its hooks before any publication."""
    return local_scope.prepare(
        repo_root,
        manifest=manifest,
        state_root=state_root,
        project_resolved=resolved,
        project_delivered=delivered_files,
        project_lock=existing_lock,
        run_hooks=run_hooks,
        skip_hooks=skip_hooks,
        speckit_selection=getattr(args, "speckit_agents", None),
        speckit_disabled=bool(getattr(args, "no_speckit_integrations", False)),
    )


def _publish_local_scope(
    repo_root: Path, plan: local_scope.LocalPlan, *, state_root: Path
) -> None:
    """Spec 029: publish local scope after the project generation, if it changed.

    ponytail: runs inside the caller's `.spaex` rollback context, which does
    not cover repo-root files this local publication already wrote should a
    later behavior pass fail; the next install rewrites them. Upgrade path:
    one combined root-file snapshot for both scopes.
    """
    if plan.is_no_op:
        return
    local_publish.publish(repo_root, plan, state_root=state_root)
    if plan.overlay_bytes is not None:
        sys.stdout.write(f"local: {len(plan.records)} molecule(s) installed\n")
    else:
        sys.stdout.write("local: no molecules adopted; local scope removed\n")


def _run_behavior_pipeline(
    *,
    repo_root: Path,
    state_root: Path,
    resolved: list[ResolvedMolecule],
    project_local: Sequence[BehaviorFragment] = (),
    local_plan: local_scope.LocalPlan | None = None,
) -> behavior_orchestrate.BehaviorOutcome:
    """Behavior-harness pass (Spec 023, reworked by Spec 030).

    Runs after the Spec 008 `.spaex/` rename-swap so behavior-authored
    files (`.spaex/constitution.d/`, `.spaex/constitution.md`,
    `.spaex/decisions.json`) survive the swap. Fast-path exits when no
    molecule declares behavior fragments and no project-local fragment is
    configured. No model is called and nothing is asked (Spec 032); pre-check
    and render failures surface as typed HaexError with exit codes 20-22.
    """
    outcome = behavior_orchestrate.run(
        repo_root=repo_root,
        state_root=state_root,
        resolved=resolved,
        project_local=project_local,
    )
    sys.stdout.write(behavior_orchestrate.outcome_report(outcome))
    if outcome.published:
        # T036: nudge the operator to run `spaex install --global` when no
        # runtime has the bootstrap block yet, so `.spaex/constitution.md` gets picked up.
        from spaex.cli import behavior_commands  # local import to avoid cycles

        behavior_commands.maybe_emit_no_bootstrap_hint()
    if local_plan is not None and local_plan.overlay_bytes is not None:
        local_publish.compose_local_behavior(
            repo_root=repo_root,
            state_root=state_root,
            local_plan=local_plan,
        )
    return outcome
