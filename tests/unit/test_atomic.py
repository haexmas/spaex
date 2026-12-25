"""Permission bits of atomically replaced files."""

from __future__ import annotations

import stat
import sys
from pathlib import Path

import pytest

from spaex.io import atomic

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")


def test_new_file_follows_the_umask(tmp_path: Path) -> None:
    ordinary = tmp_path / "ordinary"
    ordinary.touch()

    atomic.write_replace(tmp_path / "new", b"data")

    assert (tmp_path / "new").stat().st_mode == ordinary.stat().st_mode


def test_replaced_file_keeps_its_permissions(tmp_path: Path) -> None:
    target = tmp_path / "script"
    target.write_bytes(b"old")
    target.chmod(0o750)

    atomic.write_replace(target, b"new")

    assert target.read_bytes() == b"new"
    assert stat.S_IMODE(target.stat().st_mode) == 0o750
