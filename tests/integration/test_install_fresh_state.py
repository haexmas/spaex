"""`spaex install` on a checkout whose publisher clones are absent or outdated."""

from __future__ import annotations

import subprocess
from argparse import Namespace
from pathlib import Path

import pytest

from spaex.cli import install as install_cli
from spaex.util.errors import WorkflowMoleculeAlreadyAdoptedError

_TOOL_ID = "com.example.publisher.tool"


def _tool(category: str = "tooling") -> dict[str, object]:
    return {"path": "tool", "version": "1.0.0", "atoms": {category: [".tool/run.sh"]}}


def _forget(directory: Path) -> None:
    """Move a cache away; Windows refuses to delete git's read-only objects."""
    directory.rename(directory.with_name(directory.name + "-gone"))


def _redirect(monkeypatch: pytest.MonkeyPatch, targets: dict[str, Path]) -> None:
    """Let git reach each canonical https URL in a local repository."""
    monkeypatch.setenv("GIT_CONFIG_COUNT", str(len(targets)))
    for index, (canonical, repository) in enumerate(targets.items()):
        monkeypatch.setenv(f"GIT_CONFIG_KEY_{index}", f"url.{repository.as_uri()}.insteadOf")
        monkeypatch.setenv(f"GIT_CONFIG_VALUE_{index}", canonical)


@pytest.mark.parametrize("cached", ["nothing", "an older revision"])
def test_install_fetches_the_pinned_revision(
    tmp_path: Path, haex_add_helpers, monkeypatch, cached: str
) -> None:
    canonical, head, state_root = haex_add_helpers["make_publisher"](
        tmp_path, {_TOOL_ID: _tool()}
    )
    consumer = haex_add_helpers["make_consumer"](tmp_path)
    haex_add_helpers["run_add"](
        consumer, state_root, monkeypatch,
        source_url=canonical, molecule_ids=_TOOL_ID, revision=head,
    )
    delivered = (consumer / ".tool/run.sh").read_bytes()
    lock = (consumer / ".spaex/install.lock").read_bytes()
    _redirect(monkeypatch, {canonical: tmp_path / "publisher-working"})

    _forget(state_root)
    if cached == "an older revision":
        clone = haex_add_helpers["clone_dir"](state_root, canonical)
        clone.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "--bare", str(clone)], check=True)
    (consumer / ".tool/run.sh").unlink()

    assert install_cli.run(Namespace(repo_root=str(consumer))) == 0

    assert (consumer / ".tool/run.sh").read_bytes() == delivered
    assert (consumer / ".spaex/install.lock").read_bytes() == lock


@pytest.mark.parametrize("cached", ["nothing", "an older revision"])
def test_a_git_hook_environment_does_not_redirect_the_fetch(
    tmp_path: Path, haex_add_helpers, monkeypatch, cached: str
) -> None:
    """Git exports GIT_DIR to hooks; the fetch must not write into the consumer."""
    canonical, head, state_root = haex_add_helpers["make_publisher"](
        tmp_path, {_TOOL_ID: _tool()}
    )
    consumer = haex_add_helpers["make_consumer"](tmp_path)
    haex_add_helpers["git"](consumer, "init", "-q")
    haex_add_helpers["run_add"](
        consumer, state_root, monkeypatch,
        source_url=canonical, molecule_ids=_TOOL_ID, revision=head,
    )
    _redirect(monkeypatch, {canonical: tmp_path / "publisher-working"})
    _forget(state_root)
    if cached == "an older revision":
        clone = haex_add_helpers["clone_dir"](state_root, canonical)
        clone.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "--bare", str(clone)], check=True)
    git_dir = consumer / ".git"
    before = {p.relative_to(git_dir): p.read_bytes() for p in git_dir.rglob("*") if p.is_file()}
    monkeypatch.setenv("GIT_DIR", str(git_dir))
    monkeypatch.setenv("GIT_OBJECT_DIRECTORY", str(git_dir / "objects"))

    assert install_cli.run(Namespace(repo_root=str(consumer))) == 0

    after = {p.relative_to(git_dir): p.read_bytes() for p in git_dir.rglob("*") if p.is_file()}
    assert after == before


def test_add_sees_an_adopted_workflow_whose_clone_is_absent(
    tmp_path: Path, haex_add_helpers, monkeypatch
) -> None:
    """The singleton check must not pass because nobody cloned the publisher here."""
    first, first_head, state_root = haex_add_helpers["make_publisher"](
        tmp_path, {_TOOL_ID: _tool("workflow")}, name="first"
    )
    other_id = "com.example.publisher.other"
    second, second_head, _ = haex_add_helpers["make_publisher"](
        tmp_path, {other_id: _tool("workflow") | {"path": "other"}}, name="second"
    )
    consumer = haex_add_helpers["make_consumer"](tmp_path)
    haex_add_helpers["run_add"](
        consumer, state_root, monkeypatch,
        source_url=first, molecule_ids=_TOOL_ID, revision=first_head,
    )
    _forget(haex_add_helpers["clone_dir"](state_root, first))
    _redirect(monkeypatch, {first: tmp_path / "first-working"})

    with pytest.raises(WorkflowMoleculeAlreadyAdoptedError):
        haex_add_helpers["run_add"](
            consumer, state_root, monkeypatch,
            source_url=second, molecule_ids=other_id, revision=second_head,
        )
