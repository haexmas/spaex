"""`spaex` CLI root: argparse dispatch + version gate."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
from collections.abc import Sequence
from pathlib import Path

from spaex.cli.diagnostics import emit_refuse
from spaex.install.manifest_lock import (
    DEFAULT_LOCK_TIMEOUT_SECONDS,
    parse_lock_timeout,
)
from spaex.model.version_constraint import VersionConstraint
from spaex.paths import MANIFEST_RELATIVE_PATH, manifest_path
from spaex.util import exit_codes
from spaex.util.errors import HaexError, VersionBelowMinError

_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)")


def _installed_version() -> tuple[int, int, int]:
    """Return the installed package version as a numeric tuple."""
    try:
        version = importlib.metadata.version("spaex")
    except importlib.metadata.PackageNotFoundError:
        return (2, 0, 0)
    match = _VERSION_RE.match(version)
    if not match:
        return (2, 0, 0)
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


INSTALLED_VERSION = _installed_version()
INSTALLED_VERSION_STRING = ".".join(str(n) for n in INSTALLED_VERSION)


def _check_min_version(repo_root: Path) -> None:
    """Refuse execution when the repository requires a newer spaex version."""
    path = manifest_path(repo_root)
    if not path.exists():
        return
    try:
        raw = path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    min_version_raw = data.get("spaex_min_version")
    if not min_version_raw:
        return
    try:
        constraint = VersionConstraint.parse(min_version_raw)
    except ValueError as exc:
        raise VersionBelowMinError(
            message=f"invalid spaex_min_version: {exc}",
        ) from None
    if not constraint.satisfied_by(INSTALLED_VERSION):
        installed = ".".join(str(n) for n in INSTALLED_VERSION)
        raise VersionBelowMinError(
            message=f"installed spaex {installed} does not satisfy {min_version_raw!r}",
            context={"installed": installed, "required": min_version_raw},
        )


def _build_parser() -> argparse.ArgumentParser:
    """Build the top-level command-line parser."""
    parser = argparse.ArgumentParser(prog="spaex")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    subparsers = parser.add_subparsers(dest="command", required=True)

    constitution = subparsers.add_parser("constitution", help="constitution commands")
    constitution_sub = constitution.add_subparsers(dest="constitution_command", required=True)

    show = constitution_sub.add_parser("show", help="print effective constitution")
    show.add_argument("--no-preface", action="store_true")

    build = constitution_sub.add_parser(
        "build",
        help=(
            "build .spaex/constitution.md from the fragments and the stored decisions; "
            "never calls a model (analysis is `spaex analyze`)"
        ),
    )
    build.add_argument(
        "--check",
        dest="check_only",
        action="store_true",
        help=(
            "exit 0 if .spaex/constitution.md matches a fresh render, every fragment "
            "is analyzed and no contradiction is open; never calls a model"
        ),
    )

    from spaex.cli import analyze as analyze_cli

    analyze_cli.add_parser(subparsers)

    from spaex.cli import migrate as migrate_cli

    migrate_cli.add_parser(subparsers)

    trace = constitution_sub.add_parser(
        "trace",
        help="print provenance for a composed .spaex/constitution.md clause (Spec 023)",
    )
    trace.add_argument(
        "query",
        help=(
            "exact scoped fragment id <molecule-id>/<fragment-id>, or a "
            "substring of a clause's text"
        ),
    )
    trace.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="output format (default: text)",
    )

    install = subparsers.add_parser(
        "install",
        help=(
            f"resolve `{MANIFEST_RELATIVE_PATH}` molecules and publish "
            "a new generation (Spec 008)"
        ),
    )
    install.add_argument(
        "--lock-timeout",
        dest="lock_timeout",
        type=parse_lock_timeout,
        default=DEFAULT_LOCK_TIMEOUT_SECONDS,
        help="Manifest-lock timeout in seconds (default 30; 0 = fail-fast)",
    )
    install.add_argument(
        "--no-install-hooks",
        dest="skip_hooks",
        action="store_true",
        help=(
            "Skip per-molecule install_hook execution for this invocation. "
            "Every molecule declaring install_hook records hook_status='skipped' "
            "in install.lock; atoms still materialize. Per-invocation only; "
            "the next `spaex install` without this flag runs the hooks again. "
            "Use for sandboxed / CI runs or when auditing a molecule before "
            "letting its hook touch the repo (Spec 016 FR-026, FR-028)."
        ),
    )
    install.add_argument(
        "--speckit-agents",
        dest="speckit_agents",
        default=None,
        help=(
            "Select declared Spec Kit integrations (`none`, `all`, or a "
            "comma-separated list) for this invocation."
        ),
    )
    install.add_argument(
        "--no-speckit-integrations",
        dest="no_speckit_integrations",
        action="store_true",
        help="Skip declared Spec Kit integrations for this invocation.",
    )
    # Spec 023: --global switches install into bootstrap-block mode; the
    # optional positional accepts a comma-separated runtime list.
    install.add_argument(
        "--global",
        dest="global_mode",
        action="store_true",
        help=(
            "Install/upgrade the global bootstrap block into every configured "
            "runtime's user-global instruction file (contracts/cli-surface.md)."
        ),
    )
    install.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="With --global: print target updates but do not write.",
    )
    install.add_argument(
        "--check",
        dest="check_only",
        action="store_true",
        help=(
            "With --global: exit 0 if every runtime target carries the current "
            "block version, non-zero otherwise (CI provisioning check)."
        ),
    )
    install.add_argument(
        "global_runtimes",
        nargs="?",
        default=None,
        help=(
            "With --global: comma-separated runtime names (claude, codex, "
            "gemini); default is all three."
        ),
    )

    status = subparsers.add_parser(
        "status",
        help="summarize the repository's active spaex composition (Spec 028)",
    )
    status.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="output format (default: text)",
    )

    trace_path = subparsers.add_parser(
        "trace",
        help="print which molecule(s) wrote a file or directory (Spec 028)",
    )
    trace_path.add_argument(
        "path",
        help="a repo-relative or absolute file/directory path",
    )
    trace_path.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="output format (default: text)",
    )

    from spaex.cli import add as add_cli

    add_parser = subparsers.add_parser(
        "add",
        help="adopt one or more molecules from a source repository (Spec 013)",
    )
    add_cli.add_arguments(add_parser)

    from spaex.cli import remove as remove_cli

    remove_parser = subparsers.add_parser(
        "remove",
        help=f"retract one or more molecules from {MANIFEST_RELATIVE_PATH} (Spec 013)",
    )
    remove_cli.add_arguments(remove_parser)

    skills = subparsers.add_parser(
        "skills",
        help="consumer-controlled external skill installation (Spec 018)",
    )
    skills_sub = skills.add_subparsers(dest="skills_command", required=True)
    skills_sub.add_parser(
        "install",
        help=(
            "activate the persisted skill_installation policy, prompting once "
            "if none is persisted; never invoked by normal `spaex install`"
        ),
    )
    skills_sub.add_parser(
        "configure",
        help="change the persisted skill_installation policy without installing",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, dispatch a command, and render typed refusals."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        _check_min_version(args.repo_root)
    except HaexError as exc:
        emit_refuse(exc)
        return exc.exit_code

    try:
        if args.command == "install":
            global_mode = bool(getattr(args, "global_mode", False))
            dry_run = bool(getattr(args, "dry_run", False))
            check_only = bool(getattr(args, "check_only", False))
            runtimes = getattr(args, "global_runtimes", None)
            if (dry_run or check_only or runtimes is not None) and not global_mode:
                raise HaexError(
                    message="--dry-run, --check, and runtime names require --global",
                    diagnostic_key="install-global-option-without-global",
                    exit_code=exit_codes.USAGE,
                    hint="Use `spaex install --global [--dry-run|--check] [runtimes]`.",
                )
            if dry_run and check_only:
                raise HaexError(
                    message="--dry-run and --check cannot be used together",
                    diagnostic_key="install-global-options-conflict",
                    exit_code=exit_codes.USAGE,
                    hint="Choose either --dry-run or --check.",
                )
        if args.command == "constitution":
            from spaex.cli import constitution as constitution_cli

            if args.constitution_command == "show":
                return constitution_cli.run_show(args)
            if args.constitution_command == "build":
                from spaex.cli import behavior_commands

                return behavior_commands.run_constitution_build(args)
            if args.constitution_command == "trace":
                from spaex.cli import constitution_trace

                return constitution_trace.run_constitution_trace(args)
        if args.command == "install":
            if getattr(args, "global_mode", False):
                from spaex.cli import behavior_commands

                return behavior_commands.run_install_global(args)
            from spaex.cli import install as install_cli

            return install_cli.run(args)
        if args.command == "analyze":
            from spaex.cli import analyze as analyze_cli

            return analyze_cli.run(args)
        if args.command == "migrate":
            from spaex.cli import migrate as migrate_cli

            return migrate_cli.run(args)
        if args.command == "status":
            from spaex.cli import status as status_cli

            return status_cli.run_status(args)
        if args.command == "trace":
            from spaex.cli import status as status_cli

            return status_cli.run_trace(args)
        if args.command == "add":
            from spaex.cli import add as add_cli

            return add_cli.run(args)
        if args.command == "remove":
            from spaex.cli import remove as remove_cli

            return remove_cli.run(args)
        if args.command == "skills":
            from spaex.cli import skills as skills_cli

            if args.skills_command == "install":
                return skills_cli.run_install(args)
            if args.skills_command == "configure":
                return skills_cli.run_configure(args)
    except HaexError as exc:
        emit_refuse(exc)
        return exc.exit_code
    except (OSError, ValueError) as exc:
        # Unreadable or malformed input a command did not map to its own refusal.
        failure = HaexError(
            message=f"{args.command} failed: {exc}",
            diagnostic_key="command-failed",
            exit_code=exit_codes.INPUT_REFUSE,
        )
        emit_refuse(failure)
        return failure.exit_code

    parser.error(f"unknown command: {args.command}")
    return exit_codes.USAGE
