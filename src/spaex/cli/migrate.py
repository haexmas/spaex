"""Review-gated migrations for versioned spaex state files."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from spaex.behavior.decisions import (
    DECISIONS_FILENAME,
    LEGACY_SCHEMA_VERSION,
    SCHEMA_VERSION,
    load,
)
from spaex.behavior.orchestrate import SPAEX_DIR
from spaex.install.lock import OwnerToken
from spaex.install.manifest_lock import (
    DEFAULT_LOCK_TIMEOUT_SECONDS,
    ManifestLockContext,
    active_manifest_lock_path,
)
from spaex.io.state import default_state_root, transaction_paths
from spaex.io.writer_lock import ConstitutionWriterLock
from spaex.paths import local_dir


def add_parser(subparsers: Any) -> None:
    parser = subparsers.add_parser("migrate", help="prepare reviewable schema migrations")
    commands = parser.add_subparsers(dest="migration", required=True)
    decisions = commands.add_parser(
        "decisions",
        help="prepare decisions.json schema 2 as a reviewed sidecar",
    )
    decisions.add_argument(
        "--local", action="store_true", help="migrate local-scope decisions"
    )
    modes = decisions.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="print the diff without writing")
    modes.add_argument("--check", action="store_true", help="fail when migration is needed")


def run(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    state_root = default_state_root()
    paths = transaction_paths(repo_root, state_root)
    with ManifestLockContext(
        active_manifest_lock_path(repo_root),
        timeout_seconds=DEFAULT_LOCK_TIMEOUT_SECONDS,
    ), ConstitutionWriterLock(paths.mutex, OwnerToken.emit()):
        directory = local_dir(repo_root) if args.local else repo_root / SPAEX_DIR
        path = directory / DECISIONS_FILENAME
        if not path.exists():
            sys.stdout.write("no decisions.json; nothing to migrate\n")
            return 0
        store = load(path)
        if store.schema_version == SCHEMA_VERSION:
            sys.stdout.write("decisions.json is already schema 2\n")
            return 0
        if store.schema_version != LEGACY_SCHEMA_VERSION:
            raise ValueError(f"unsupported decisions schema: {store.schema_version}")

        candidate = replace(store, schema_version=SCHEMA_VERSION)
        before = (
            path.read_text(encoding="utf-8")
            if path.exists()
            else json.dumps(store.as_json(), indent=2) + "\n"
        )
        after = json.dumps(candidate.as_json(), indent=2) + "\n"
        diff = "".join(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"a/{path.relative_to(repo_root)}",
                tofile=f"b/{path.relative_to(repo_root)}.migrated",
            )
        )
        if args.check:
            sys.stdout.write("decisions.json needs schema migration\n")
            return 1
        sys.stdout.write(diff)
        if args.dry_run:
            return 0
        sidecar = path.with_suffix(path.suffix + ".migrated")
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        temporary = sidecar.with_suffix(sidecar.suffix + ".tmp")
        temporary.write_text(after, encoding="utf-8")
        os.replace(temporary, sidecar)
        sys.stdout.write(
            f"wrote {sidecar.relative_to(repo_root)}; review the diff, "
            "then replace decisions.json with the sidecar to accept it\n"
        )
        return 0


__all__ = ["add_parser", "run"]
