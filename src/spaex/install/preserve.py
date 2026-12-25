"""What an install carries through the `.spaex/` swap, and its rollback.

An install publication replaces the whole `.spaex/` directory. Files that
other steps own (the manifest, configured local fragment sources, the
behavior pipeline's inputs and outputs) are carried into every new
generation, and the live generation is kept until the behavior pass after
the swap has succeeded.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from types import TracebackType
from typing import Literal

from spaex.behavior.composer.invoke import COMPOSER_LOG_ENV, DEFAULT_COMPOSER_LOG
from spaex.behavior.fragment import BehaviorFragment
from spaex.constitution.resolve import ResolvedMolecule
from spaex.install.lock_records import has_behavior_fragments
from spaex.io import transaction
from spaex.paths import manifest_path


def preserve_generation_for_behavior(
    repo_root: Path,
    resolved: Sequence[ResolvedMolecule],
    project_local: Sequence[BehaviorFragment] = (),
    *,
    local_active: bool = False,
) -> AbstractContextManager[None]:
    """Keep a copy of the live generation until behavior orchestration passes.

    Spec 029: also active whenever local scope exists, so a failing local
    publication after a successful project publication restores both.
    """
    live = repo_root / transaction.SPAEX_DIR
    if not project_local and not has_behavior_fragments(resolved) and not local_active:
        return nullcontext()

    # Inside the repository, never beside it: the restore is a rename, which
    # fails across filesystems when the repository is its own mount point.
    backup_root = Path(tempfile.mkdtemp(prefix=".spaex.rollback-", dir=repo_root))
    backup_live = backup_root / transaction.SPAEX_DIR
    had_live = live.exists()
    try:
        # A killed install leaves the copy behind; git must not pick it up.
        (backup_root / ".gitignore").write_text("*\n", encoding="utf-8")
        if had_live:
            shutil.copytree(live, backup_live, symlinks=True)
    except BaseException:
        shutil.rmtree(backup_root, ignore_errors=True)
        raise

    class _GenerationRollback(AbstractContextManager[None]):
        _rollback_requested = False

        def __enter__(self) -> None:
            return None

        def rollback(self) -> None:
            """Request restoration while allowing the caller to finish cleanly."""
            self._rollback_requested = True

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> Literal[False]:
            if exc_type is not None or self._rollback_requested:
                raw_log_path = os.environ.get(COMPOSER_LOG_ENV)
                composer_log = (
                    Path(raw_log_path)
                    if raw_log_path
                    else repo_root / DEFAULT_COMPOSER_LOG
                )
                if raw_log_path and not composer_log.is_absolute():
                    composer_log = Path.cwd() / composer_log
                try:
                    preserved_log = (
                        composer_log.read_bytes() if composer_log.is_file() else None
                    )
                except OSError:
                    preserved_log = None
                if live.exists():
                    shutil.rmtree(live)
                if had_live:
                    backup_live.rename(live)
                if preserved_log is not None:
                    # The failure that triggered this rollback is what wrote
                    # the log (it postdates the backup snapshot), and the
                    # invalid-output hint sends the operator here to inspect
                    # it. Restoring the old generation must not erase it.
                    try:
                        composer_log.parent.mkdir(parents=True, exist_ok=True)
                        composer_log.write_bytes(preserved_log)
                    except OSError:
                        pass
            # Reached only after a successful restore: a failed one keeps the copy.
            # Copies of earlier installs stay: one may be the last of its generation.
            shutil.rmtree(backup_root, ignore_errors=True)
            return False

    return _GenerationRollback()


def preserved_project_local_files(
    repo_root: Path,
    entries: Sequence[Mapping[str, object]],
) -> tuple[transaction.StagedFile, ...]:
    """Snapshot the manifest and configured local files inside `.spaex`.

    The manifest is now part of the repository-local `.spaex/` tree. Since
    install publication swaps that directory as a whole, it must be carried
    into every generation alongside configured local fragment sources.
    """
    root = repo_root.resolve()
    preserved: dict[str, transaction.StagedFile] = {}
    manifest = manifest_path(root)
    if manifest.is_file():
        preserved["manifest.json"] = transaction.StagedFile(
            "manifest.json", manifest.read_bytes()
        )
    manifest_lock = manifest.parent / "manifest.json.lock"
    if manifest_lock.is_file():
        preserved["manifest.json.lock"] = transaction.StagedFile(
            "manifest.json.lock", manifest_lock.read_bytes()
        )
    for entry in entries:
        if "file" not in entry:
            continue
        configured = Path(os.path.normpath(str(root / str(entry["file"]))))
        try:
            relative = configured.relative_to(root)
            spaex_relative = relative.relative_to(transaction.SPAEX_DIR)
        except ValueError:
            continue
        relative_name = spaex_relative.as_posix()
        preserved[relative_name] = transaction.StagedFile(
            relative_name, configured.read_bytes()
        )
    return tuple(preserved.values())


def preserved_behavior_files(repo_root: Path) -> tuple[transaction.StagedFile, ...]:
    """Carry behavior inputs and outputs through the install directory swap.

    The behavior pipeline owns these files, but the install transaction also
    swaps the complete ``.spaex/`` directory while updating ``install.lock``.
    Preserve the current behavior tree so a lock-only update cannot erase the
    composed artifact, prompt overrides, or decisions before
    orchestration gets a chance to reconcile them.
    """
    live_root = repo_root / transaction.SPAEX_DIR
    if not live_root.exists():
        return ()

    preserved_names = {
        transaction.CONSTITUTION_NAME,
        "decisions.json",
        "composer-prompt.md",
        "check-prompt.md",
    }
    preserved: list[transaction.StagedFile] = []
    for path in live_root.rglob("*"):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(live_root)
        if (
            relative.parts[0] != "constitution.d"
            and relative.as_posix() not in preserved_names
        ):
            continue
        preserved.append(
            transaction.StagedFile(relative.as_posix(), path.read_bytes())
        )
    return tuple(preserved)
