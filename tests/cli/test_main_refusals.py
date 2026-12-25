"""The CLI renders invalid input as a refusal, never as a traceback."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spaex.behavior import bootstrap
from spaex.cli import behavior_commands
from spaex.cli.main import main
from spaex.install.lock import OwnerToken
from spaex.io.state import default_state_root, transaction_paths
from spaex.io.writer_lock import ConstitutionWriterLock

_FRAGMENT = {"id": "local-rule", "modality": "MUST", "body": "Do it."}


def _repo(tmp_path: Path, **extra: object) -> Path:
    repo_root = tmp_path / "repo"
    (repo_root / ".spaex").mkdir(parents=True)
    manifest = {
        "spaex_version": "4",
        "identity": "com.example.project",
        "compounds": [],
        **extra,
    }
    (repo_root / ".spaex/manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return repo_root


@pytest.fixture(autouse=True)
def _state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPAEX_STATE", str(tmp_path / "state"))


def test_add_refuses_a_malformed_source_url(tmp_path: Path, capsys) -> None:
    repo_root = _repo(tmp_path)

    assert main(["--repo-root", str(repo_root), "add", "https://", "com.a.b"]) != 0

    assert "error: exit=" in capsys.readouterr().err


@pytest.mark.parametrize(
    "command", [["constitution", "build"], ["analyze"], ["migrate", "decisions"]]
)
def test_unreadable_decisions_are_refused(tmp_path: Path, capsys, command: list[str]) -> None:
    repo_root = _repo(tmp_path, constitution={"local_fragments": [_FRAGMENT]})
    (repo_root / ".spaex/decisions.json").write_text("{", encoding="utf-8")

    assert main(["--repo-root", str(repo_root), *command]) != 0

    assert "error: exit=" in capsys.readouterr().err


def test_add_refuses_an_invalid_consumer_manifest(
    tmp_path: Path, capsys, haex_add_helpers
) -> None:
    canonical, head, _state_root = haex_add_helpers["make_publisher"](
        tmp_path,
        {
            "com.example.publisher.a": {
                "path": "a",
                "version": "1.0.0",
                "atoms": {"instructions": ["a.md"]},
            }
        },
    )
    repo_root = _repo(tmp_path, unknown_field=True)

    code = main(
        ["--repo-root", str(repo_root), "add", canonical, "--revision", head, "--all"]
    )

    assert code != 0
    assert "key=spaex-manifest-invalid" in capsys.readouterr().err


def test_unreadable_user_instructions_do_not_fail_the_bootstrap_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude/CLAUDE.md").write_bytes(b"\xff\xfe not utf-8")
    monkeypatch.setattr(bootstrap.Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)

    behavior_commands.maybe_emit_no_bootstrap_hint()

    assert "spaex install --global" in capsys.readouterr().err


def test_constitution_build_waits_for_a_running_install(tmp_path: Path, capsys) -> None:
    repo_root = _repo(tmp_path, constitution={"local_fragments": [_FRAGMENT]})
    mutex = transaction_paths(repo_root, default_state_root()).mutex

    with ConstitutionWriterLock(mutex, OwnerToken.emit()):
        code = main(["--repo-root", str(repo_root), "constitution", "build"])

    assert code != 0
    assert "key=constitution-writer-busy" in capsys.readouterr().err
    assert not (repo_root / ".spaex/constitution.md").exists()
