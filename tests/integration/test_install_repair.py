"""`spaex install` repairs what the lock claims but the checkout no longer holds."""

from __future__ import annotations

import json
import stat
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from spaex.cli import install as install_cli
from spaex.constitution import publish
from spaex.install import preserve

_TOOL_ID = "com.example.publisher.tool"


@pytest.fixture
def adopted(tmp_path: Path, haex_add_helpers, monkeypatch) -> Path:
    canonical, head, state_root = haex_add_helpers["make_publisher"](
        tmp_path,
        {
            _TOOL_ID: {
                "path": "tool",
                "version": "1.0.0",
                "atoms": {"tooling": [".tool/run.sh"], "nix_packages": ["packages.json"]},
                "files": {
                    ".tool/run.sh": "echo published\n",
                    "packages.json": json.dumps(["ripgrep"]),
                },
            }
        },
    )
    consumer = haex_add_helpers["make_consumer"](tmp_path)
    haex_add_helpers["run_add"](
        consumer,
        state_root,
        monkeypatch,
        source_url=canonical,
        molecule_ids=_TOOL_ID,
        revision=head,
    )
    return consumer


def _install(repo_root: Path) -> int:
    return install_cli.run(Namespace(repo_root=str(repo_root)))


@pytest.mark.parametrize("relative", [".tool/run.sh", ".spaex/generated/nix-packages.json"])
def test_install_restores_a_deleted_generated_file(adopted: Path, relative: str) -> None:
    expected = (adopted / relative).read_bytes()
    lock = (adopted / ".spaex/install.lock").read_bytes()
    (adopted / relative).unlink()

    assert _install(adopted) == 0

    assert (adopted / relative).read_bytes() == expected
    # The lock is versioned: a repair on a fresh clone must not change it.
    assert (adopted / ".spaex/install.lock").read_bytes() == lock


@pytest.mark.parametrize("relative", [".tool/run.sh", ".spaex/generated/nix-packages.json"])
def test_install_restores_a_changed_generated_file(adopted: Path, relative: str) -> None:
    expected = (adopted / relative).read_bytes()
    (adopted / relative).write_text("changed\n", encoding="utf-8")

    assert _install(adopted) == 0

    assert (adopted / relative).read_bytes() == expected


def test_an_interrupt_while_publishing_restores_delivered_files(
    adopted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (adopted / ".tool/run.sh").write_text("before\n", encoding="utf-8")

    def interrupted(*_args: object, **_kwargs: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(publish, "delete_orphaned_paths", interrupted)

    with pytest.raises(KeyboardInterrupt):
        _install(adopted)

    assert (adopted / ".tool/run.sh").read_text(encoding="utf-8") == "before\n"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_delivered_file_has_ordinary_permissions(adopted: Path) -> None:
    ordinary = adopted / "ordinary"
    ordinary.touch()

    assert stat.S_IMODE((adopted / ".tool/run.sh").stat().st_mode) == stat.S_IMODE(
        ordinary.stat().st_mode
    )


def test_generation_backup_stays_on_the_filesystem_of_the_repository(
    tmp_path: Path, monkeypatch
) -> None:
    """A repository that is its own mount point has a parent on another device.

    Restoring by rename across devices fails after the live tree is gone.
    """
    repo_root = tmp_path / "repo"
    live = repo_root / ".spaex"
    live.mkdir(parents=True)
    (live / "manifest.json").write_text("before", encoding="utf-8")
    real_rename = Path.rename

    def rename(self: Path, target: Path) -> Path:
        if not self.resolve().is_relative_to(repo_root.resolve()):
            raise OSError(18, "Invalid cross-device link")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", rename)
    with (
        pytest.raises(RuntimeError, match="behavior pass failed"),
        preserve.preserve_generation_for_behavior(repo_root, (), local_active=True),
    ):
        (live / "manifest.json").write_text("after", encoding="utf-8")
        raise RuntimeError("behavior pass failed")

    assert (live / "manifest.json").read_text(encoding="utf-8") == "before"
    assert [path.name for path in repo_root.iterdir()] == [".spaex"]


def test_a_failed_restore_keeps_the_generation_backup(tmp_path: Path, monkeypatch) -> None:
    live = tmp_path / ".spaex"
    live.mkdir()
    (live / "manifest.json").write_text("before", encoding="utf-8")

    def rename(_self: Path, _target: Path) -> Path:
        raise OSError("rename failed")

    monkeypatch.setattr(Path, "rename", rename)

    with (
        pytest.raises(OSError, match="rename failed"),
        preserve.preserve_generation_for_behavior(tmp_path, (), local_active=True),
    ):
        raise RuntimeError("behavior pass failed")

    (backup,) = tmp_path.glob(".spaex.rollback-*/.spaex/manifest.json")
    assert backup.read_text(encoding="utf-8") == "before"


def test_a_failed_copy_leaves_nothing_behind(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / ".spaex").mkdir()

    def copytree(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(preserve.shutil, "copytree", copytree)

    with pytest.raises(OSError, match="disk full"):
        preserve.preserve_generation_for_behavior(tmp_path, (), local_active=True)

    assert [path.name for path in tmp_path.iterdir()] == [".spaex"]


def test_a_later_install_does_not_delete_a_kept_copy(tmp_path: Path) -> None:
    (tmp_path / ".spaex").mkdir()
    (tmp_path / ".spaex.rollback-kept").mkdir()

    with preserve.preserve_generation_for_behavior(tmp_path, (), local_active=True):
        pass

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        ".spaex",
        ".spaex.rollback-kept",
    ]
