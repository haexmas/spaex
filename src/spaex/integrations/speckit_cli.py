"""Calls to the official Spec Kit CLI (`specify`).

Runs the CLI, verifies its version and supported integrations, and installs
or refreshes the selected integrations. The CLI owns every file it writes.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from spaex.install.git_env import git_environment
from spaex.integrations.runner import (
    CliExecutable,
    build_init_argv,
    build_install_argv,
    build_upgrade_argv,
    resolve_cli_executable,
)
from spaex.model.install_lock import SpeckitOutcomeStatus
from spaex.model.molecule_manifest import SpeckitDeclaration
from spaex.model.version_constraint import VersionConstraint
from spaex.util.errors import (
    SpeckitCliFailedError,
    SpeckitCliMissingError,
    SpeckitCliVersionIncompatibleError,
    SpeckitIntegrationUnsupportedError,
)

_VERSION_RE = re.compile(r"(?<!\d)(\d+)\.(\d+)\.(\d+)(?!\d)")
_KEY_RE = re.compile(r"^│\s*([a-z0-9][a-z0-9-]*)\s+│")


@dataclass(frozen=True)
class SpeckitCliResult:
    """Captured result from one official CLI command."""

    argv: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


def parse_version_output(output: str) -> tuple[int, int, int]:
    """Extract the first semantic version from official CLI output."""
    match = _VERSION_RE.search(output)
    if match is None:
        raise ValueError("specify output did not contain a semantic version")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def parse_supported_integrations(output: str) -> tuple[str, ...]:
    """Parse integration keys from the official table output."""
    keys = sorted(
        {match.group(1) for line in output.splitlines() if (match := _KEY_RE.search(line))}
    )
    return tuple(keys)


def run_cli(
    argv: Sequence[str],
    *,
    repo_root: Path,
    capture_output: bool = True,
) -> SpeckitCliResult:
    """Run one official CLI command with inherited visible output semantics."""
    try:
        if capture_output:
            completed = subprocess.run(
                list(argv),
                cwd=repo_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                env=git_environment(),
            )
        else:
            completed = subprocess.run(
                list(argv),
                cwd=repo_root,
                text=True,
                encoding="utf-8",
                check=False,
                env=git_environment(),
            )
    except FileNotFoundError as exc:
        raise SpeckitCliMissingError(
            message="the official `specify` executable was not found on PATH",
            context={"executable": argv[0]},
        ) from exc
    except OSError as exc:
        raise SpeckitCliFailedError(
            message=f"could not launch official Spec Kit CLI: {exc}",
            context={"command": " ".join(argv)},
        ) from exc
    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    if capture_output and stdout:
        sys.stdout.write(stdout)
    if capture_output and stderr:
        sys.stderr.write(stderr)
    return SpeckitCliResult(
        argv=tuple(argv),
        returncode=completed.returncode,
        stdout=stdout,
        stderr=stderr,
    )


def verify_cli(
    declaration: SpeckitDeclaration,
    *,
    repo_root: Path,
    executable: CliExecutable | None = None,
    selected: Sequence[str] = (),
) -> tuple[str, tuple[str, ...]]:
    """Verify CLI version and supported keys before any install invocation.

    The official CLI only answers ``integration list`` inside a Spec Kit
    project, so a repo without ``.specify/`` is bootstrapped first with the
    first selected integration (see ``_ensure_project_initialized``).
    """
    executable_argv = resolve_cli_executable(declaration, executable)
    version_result = run_cli([*executable_argv, "version"], repo_root=repo_root)
    if version_result.returncode != 0:
        raise SpeckitCliFailedError(
            message="official `specify version` failed",
            context={"exit_code": str(version_result.returncode)},
        )
    try:
        version = parse_version_output(version_result.stdout + "\n" + version_result.stderr)
    except ValueError as exc:
        raise SpeckitCliVersionIncompatibleError(message=str(exc)) from exc
    required = declaration.version_constraint
    if declaration.cli is not None and not declaration.cli.version.satisfied_by(version):
        required = declaration.cli.version
    if not required.satisfied_by(version):
        version_text = ".".join(str(part) for part in version)
        raise SpeckitCliVersionIncompatibleError(
            message=(f"specify CLI {version_text} does not satisfy {constraint_text(required)!r}"),
            context={"installed": version_text, "required": constraint_text(required)},
        )

    _ensure_project_initialized(
        declaration, selected, repo_root=repo_root, executable=executable_argv
    )
    list_result = run_cli(
        [*executable_argv, "integration", "list"],
        repo_root=repo_root,
    )
    if list_result.returncode != 0:
        raise SpeckitCliFailedError(
            message="official `specify integration list` failed",
            context={"exit_code": str(list_result.returncode)},
        )
    return ".".join(str(part) for part in version), parse_supported_integrations(list_result.stdout)


def _ensure_project_initialized(
    declaration: SpeckitDeclaration,
    selected: Sequence[str],
    *,
    repo_root: Path,
    executable: Sequence[str],
) -> None:
    """Run ``specify init`` once in a repo that is not yet a Spec Kit project.

    ``init`` requires an integration, so the first selected key is used; its
    follow-up ``integration install`` in ``install_selected`` is then a no-op
    the official CLI reports as already installed.
    """
    if not selected or (repo_root / ".specify").is_dir():
        return
    key = sorted(selected)[0]
    result = run_cli(
        build_init_argv(executable, key, declaration.integrations[key]),
        repo_root=repo_root,
        capture_output=False,
    )
    if result.returncode != 0:
        raise SpeckitCliFailedError(
            message="official `specify init` failed",
            context={"integration": key, "exit_code": str(result.returncode)},
        )


def install_selected(
    declaration: SpeckitDeclaration,
    selected: Sequence[str],
    *,
    repo_root: Path,
    cli_version: str,
    executable: CliExecutable | None = None,
    first_key: str | None = None,
) -> dict[str, SpeckitOutcomeStatus]:
    """Install selected integrations serially through the official CLI.

    ``first_key`` is installed before the others; the official CLI makes the
    first integration installed into an empty record the default.
    """
    outcomes: dict[str, SpeckitOutcomeStatus] = {}
    cli_executable = resolve_cli_executable(declaration, executable)
    for key in sorted(selected, key=lambda key: (key != first_key, key)):
        result = run_cli(
            build_install_argv(
                cli_executable,
                key,
                declaration.integrations[key],
                force=declaration.force,
            ),
            repo_root=repo_root,
            capture_output=False,
        )
        if result.returncode != 0:
            raise SpeckitCliFailedError(
                message=f"official Spec Kit installation failed for {key!r}",
                context={"integration": key, "exit_code": str(result.returncode)},
            )
        outcomes[key] = "installed"
    return outcomes


def refresh_selected(
    declaration: SpeckitDeclaration,
    keys: Sequence[str],
    *,
    repo_root: Path,
    executable: CliExecutable | None = None,
) -> dict[str, SpeckitOutcomeStatus]:
    """Restore missing managed files of installed integrations through the official CLI."""
    outcomes: dict[str, SpeckitOutcomeStatus] = {}
    cli_executable = resolve_cli_executable(declaration, executable)
    for key in sorted(keys):
        result = run_cli(
            build_upgrade_argv(cli_executable, key, declaration.integrations[key]),
            repo_root=repo_root,
            capture_output=False,
        )
        if result.returncode != 0:
            raise SpeckitCliFailedError(
                message=f"official Spec Kit refresh failed for {key!r}",
                context={"integration": key, "exit_code": str(result.returncode)},
            )
        outcomes[key] = "installed"
    return outcomes


def ensure_supported(selected: Sequence[str], supported: Sequence[str]) -> None:
    """Refuse unsupported keys before any integration install command."""
    unsupported = sorted(set(selected) - set(supported))
    if unsupported:
        raise SpeckitIntegrationUnsupportedError(
            message=(
                f"Spec Kit integration(s) not supported by this CLI: {', '.join(unsupported)}"
            ),
            context={"unsupported": ",".join(unsupported), "available": ",".join(supported)},
        )


def constraint_text(declaration: SpeckitDeclaration | VersionConstraint) -> str:
    """The constraint as written in a declaration, e.g. `>=1.0.11` or `1.0.11`."""
    constraint = (
        declaration.version_constraint
        if isinstance(declaration, SpeckitDeclaration)
        else declaration
    )
    operator = constraint.operator
    major, minor, patch = constraint.version
    return f"{operator if operator == '>=' else ''}{major}.{minor}.{patch}"
