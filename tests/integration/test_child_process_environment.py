"""Programs spaex starts must not inherit the repository git exports to its hooks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from spaex.integrations.speckit_cli import run_cli

_HOOK_ID = "com.example.publisher.hook"
_PRINT_GIT_DIR = "import os; print(os.environ.get('GIT_DIR', 'unset'))"


def test_install_hook_does_not_inherit_git_dir(
    tmp_path: Path, haex_add_helpers, monkeypatch: pytest.MonkeyPatch
) -> None:
    canonical, head, state_root = haex_add_helpers["make_publisher"](
        tmp_path,
        {
            _HOOK_ID: {
                "path": "hook",
                "version": "1.0.0",
                "atoms": {},
                "files": {
                    "install.py": "import json, os\n"
                    "json.dump(sorted(os.environ), open('environment.json', 'w'))\n"
                },
                "manifest_extra": {
                    "install_hook": {"interpreter": sys.executable, "script": "install.py"}
                },
            }
        },
    )
    consumer = haex_add_helpers["make_consumer"](tmp_path)
    haex_add_helpers["git"](consumer, "init", "-q")
    monkeypatch.setenv("GIT_DIR", str(consumer / ".git"))

    haex_add_helpers["run_add"](
        consumer, state_root, monkeypatch,
        source_url=canonical, molecule_ids=_HOOK_ID, revision=head,
    )

    names = json.loads((consumer / "environment.json").read_text(encoding="utf-8"))
    assert "SPAEX_SCOPE" in names
    assert "GIT_DIR" not in names


def test_speckit_cli_does_not_inherit_git_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_DIR", str(tmp_path))

    result = run_cli([sys.executable, "-c", _PRINT_GIT_DIR], repo_root=tmp_path)

    assert result.stdout.strip() == "unset"
