"""Typed boundary around the official Spec Kit integration installer.

spaex owns declaration validation, selection, provenance, and diagnostics. The
official ``specify`` CLI owns agent-specific files, layouts, and conflict
behavior; this module never copies a Spec Kit skill itself. Calls to the CLI
live in ``speckit_cli``, repairing lost integration output in ``speckit_drift``.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TextIO

from spaex.constitution.resolve import ResolvedMolecule
from spaex.integrations.runner import (
    CliExecutable,
    build_install_argv,
    resolve_cli_executable,
)
from spaex.integrations.speckit_cli import (
    SpeckitCliResult,
    constraint_text,
    ensure_supported,
    install_selected,
    parse_supported_integrations,
    parse_version_output,
    refresh_selected,
    run_cli,
    verify_cli,
)
from spaex.integrations.speckit_drift import clear_stale_registrations, detect_drift
from spaex.model.install_lock import InstallLock, SpeckitLockRecord
from spaex.model.molecule_manifest import SpeckitDeclaration
from spaex.util.errors import (
    SpeckitDeclarationConflictError,
    SpeckitSelectionRequiredError,
)


@dataclass(frozen=True)
class SpeckitInstallRecords(Mapping[str, SpeckitLockRecord]):
    """CLI results plus the lock records safe to publish for this run."""

    results: Mapping[str, SpeckitLockRecord]
    publication_records: Mapping[str, SpeckitLockRecord]

    def __post_init__(self) -> None:
        object.__setattr__(self, "results", MappingProxyType(dict(self.results)))
        object.__setattr__(
            self,
            "publication_records",
            MappingProxyType(dict(self.publication_records)),
        )

    def __getitem__(self, key: str) -> SpeckitLockRecord:
        return self.results[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self.results)

    def __len__(self) -> int:
        return len(self.results)


def parse_selection(raw: str, declared: set[str] | Sequence[str]) -> tuple[str, ...]:
    """Parse ``all``, ``none``, or a comma-separated declared-key selection."""
    declared_set = set(declared)
    value = raw.strip().lower()
    if value == "all":
        return tuple(sorted(declared_set))
    if value in {"", "none"}:
        return ()
    selected = tuple(sorted({part.strip() for part in value.split(",") if part.strip()}))
    unknown = sorted(set(selected) - declared_set)
    if unknown:
        raise ValueError(f"unknown Spec Kit integration(s): {', '.join(unknown)}")
    return selected


def select_integrations(
    explicit: str | None,
    declared: Sequence[str],
    *,
    persisted: Sequence[str] | None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> tuple[str, ...]:
    """Select integrations without allowing an implicit multi-agent rollout.

    Concrete explicit selections are trusted because they name the exact
    integrations to install. The special ``all`` shorthand is treated as a
    request to open the interactive selector, so an automated caller cannot
    silently expand a declaration to every supported agent.
    """
    explicit_is_all = explicit is not None and explicit.strip().lower() == "all"
    if explicit is not None and not explicit_is_all:
        try:
            return parse_selection(explicit, declared)
        except ValueError as exc:
            raise SpeckitSelectionRequiredError(message=str(exc)) from exc
    if persisted is not None and not explicit_is_all:
        try:
            return parse_selection(",".join(persisted), declared)
        except ValueError as exc:
            raise SpeckitSelectionRequiredError(message=str(exc)) from exc

    input_stream = stdin if stdin is not None else sys.stdin
    output_stream = stdout if stdout is not None else sys.stdout
    if stdin is None and not input_stream.isatty():
        raise SpeckitSelectionRequiredError(
            message=(
                "Spec Kit integrations require an interactive selection when "
                "`all` was requested; use --speckit-agents with explicit keys "
                "or --no-speckit-integrations"
                if explicit_is_all
                else "Spec Kit integrations are declared but no selection was "
                "provided; use --speckit-agents or --no-speckit-integrations"
            ),
            context={"available": ",".join(sorted(declared))},
        )
    output_stream.write("Spec Kit agents that can receive skills:\n")
    output_stream.write("  " + ", ".join(sorted(declared)) + "\n")
    output_stream.write(
        "Which agents should receive the Spec Kit skills? (all, none, or comma-separated keys): "
    )
    output_stream.flush()
    try:
        raw = input_stream.readline()
    except OSError as exc:
        raise SpeckitSelectionRequiredError(message=f"could not read selection: {exc}") from exc
    try:
        return parse_selection(raw, declared)
    except ValueError as exc:
        raise SpeckitSelectionRequiredError(message=str(exc)) from exc


def declaration_fingerprint(
    declaration: SpeckitDeclaration,
    source: str,
    revision: str,
    config: Mapping[str, object] | None = None,
) -> str:
    """Hash the declaration and immutable molecule identity canonically."""
    declaration_payload: dict[str, object] = {
        "version_constraint": constraint_text(declaration),
        "integrations": dict(sorted(declaration.integrations.items())),
    }
    # Keep fingerprints byte-compatible for existing declarations that used
    # the default false value; explicit force changes the installation policy.
    if declaration.force:
        declaration_payload["force"] = True
    # Preserve fingerprints in existing locks for declarations without provisioning.
    if declaration.cli is not None:
        declaration_payload["cli"] = {
            "package": declaration.cli.package,
            "version": constraint_text(declaration.cli.version),
        }
    payload = {
        "declaration": declaration_payload,
        "source": source,
        "revision": revision,
        "config": dict(config or {}),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def emit_results(records: Mapping[str, SpeckitLockRecord]) -> None:
    """Emit one stable JSON result object for each declared integration."""
    outcomes = [
        {
            "integration": integration,
            "status": status,
            "cli_version": record.cli_version,
            "molecule": molecule_id,
        }
        for molecule_id, record in sorted(records.items())
        for integration, status in sorted(record.outcomes.items())
    ]
    if outcomes:
        sys.stdout.write(json.dumps({"speckit": outcomes}, sort_keys=True) + "\n")


def prepare_install(
    resolved: Sequence[ResolvedMolecule],
    *,
    repo_root: Path,
    existing_lock: InstallLock | None,
    explicit_selection: str | None = None,
    disabled: bool = False,
    executable: CliExecutable | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> SpeckitInstallRecords:
    """Validate declarations, select agents, and install external integrations.

    ``resolved`` is intentionally accepted as a sequence of resolver records
    with the small public attributes used here. Keeping this adapter at the
    resolver boundary avoids coupling the external CLI to constitution files.
    """
    declarations = [
        record
        for record in resolved
        if getattr(getattr(record, "molecule_manifest", None), "speckit", None) is not None
    ]
    if not declarations:
        return SpeckitInstallRecords({}, {})

    first_manifest = declarations[0].molecule_manifest
    assert first_manifest is not None
    first = first_manifest.speckit
    assert first is not None
    for record in declarations[1:]:
        manifest = record.molecule_manifest
        assert manifest is not None
        declaration = manifest.speckit
        assert declaration is not None
        if declaration != first:
            raise SpeckitDeclarationConflictError(
                message="adopted molecules declare incompatible Spec Kit policies",
                context={"molecules": ",".join(sorted(r.molecule_id for r in declarations))},
            )

    fingerprints = {
        record.molecule_id: declaration_fingerprint(first, record.source_url, record.revision)
        for record in declarations
    }
    existing_by_id = {
        entry.id: entry.speckit
        for entry in (existing_lock.molecules if existing_lock is not None else ())
        if entry.speckit is not None
    }
    persisted: tuple[str, ...] | None = None
    for record in declarations:
        previous = existing_by_id.get(record.molecule_id)
        if (
            previous is not None
            and previous.declaration_fingerprint == fingerprints[record.molecule_id]
            and previous.selected
        ):
            # An empty selection is the persisted shape of a skipped or
            # explicitly disabled integration run, not a successful agent
            # choice. Ask again on the next interactive install so adding a
            # Spec Kit molecule cannot silently omit all agent skills.
            persisted = previous.selected
            break

    if disabled:
        skipped_records = {
            record.molecule_id: SpeckitLockRecord(
                cli_version="not-run",
                declaration_fingerprint=fingerprints[record.molecule_id],
                selected=(),
                outcomes={key: "skipped" for key in first.integrations},
            )
            for record in declarations
        }
        publication_records = {
            record.molecule_id: (
                previous
                if (previous := existing_by_id.get(record.molecule_id)) is not None
                and previous.declaration_fingerprint == fingerprints[record.molecule_id]
                else skipped_records[record.molecule_id]
            )
            for record in declarations
        }
        return SpeckitInstallRecords(skipped_records, publication_records)

    selected = select_integrations(
        explicit_selection,
        tuple(first.integrations),
        persisted=persisted,
        stdin=stdin,
        stdout=stdout,
    )
    if not selected:
        skipped_records = {
            record.molecule_id: SpeckitLockRecord(
                cli_version="not-run",
                declaration_fingerprint=fingerprints[record.molecule_id],
                selected=(),
                outcomes={key: "skipped" for key in first.integrations},
            )
            for record in declarations
        }
        return SpeckitInstallRecords(skipped_records, skipped_records)

    cli_executable = resolve_cli_executable(first, executable)
    cli_version, supported = verify_cli(
        first, repo_root=repo_root, executable=cli_executable, selected=selected
    )
    ensure_supported(selected, supported)
    existing_for_first = existing_by_id.get(declarations[0].molecule_id)
    already_selected = (
        existing_for_first is not None
        and existing_for_first.declaration_fingerprint == fingerprints[declarations[0].molecule_id]
        and existing_for_first.cli_version == cli_version
    )
    previous_selected = (
        existing_for_first.selected if already_selected and existing_for_first else ()
    )
    # Checked for every selected key, not only those the lock carries over:
    # a fresh clone has no install.lock, but a committed
    # `.specify/integration.json` can still register keys whose output is gone.
    drift = detect_drift(selected, repo_root=repo_root, executable=cli_executable)
    default_key = (
        clear_stale_registrations(repo_root, drift.reinstall) if drift.reinstall else None
    )
    new_keys = tuple(
        key
        for key in selected
        if key not in drift.refresh
        and (not already_selected or key not in previous_selected or key in drift.reinstall)
    )
    outcomes = refresh_selected(
        first, tuple(drift.refresh), repo_root=repo_root, executable=cli_executable
    )
    outcomes |= install_selected(
        first,
        new_keys,
        repo_root=repo_root,
        cli_version=cli_version,
        executable=cli_executable,
        first_key=default_key,
    )
    if existing_for_first is not None and already_selected:
        outcomes = {
            **dict(existing_for_first.outcomes),
            **outcomes,
        }
    records = {
        record.molecule_id: SpeckitLockRecord(
            cli_version=cli_version,
            declaration_fingerprint=fingerprints[record.molecule_id],
            selected=selected,
            outcomes={key: outcomes.get(key, "already_satisfied") for key in selected},
        )
        for record in declarations
    }
    return SpeckitInstallRecords(records, records)


__all__ = [
    "SpeckitCliResult",
    "SpeckitInstallRecords",
    "build_install_argv",
    "declaration_fingerprint",
    "emit_results",
    "ensure_supported",
    "install_selected",
    "parse_selection",
    "parse_supported_integrations",
    "parse_version_output",
    "refresh_selected",
    "run_cli",
    "resolve_cli_executable",
    "select_integrations",
    "verify_cli",
]
