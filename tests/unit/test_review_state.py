from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).parents[2] / ".review-state" / "review_state.py"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, text=True)
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.invalid")
    (repo / ".review-state").mkdir()
    for module in SCRIPT.parent.glob("*.py"):
        (repo / ".review-state" / module.name).write_bytes(module.read_bytes())
    (repo / "sample.py").write_text("value = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "test: create clean repository")
    return repo


def _run(repo: Path, *args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(repo / ".review-state" / "review_state.py"), *args],
        cwd=repo,
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
    )


def _finding(
    *, anchor: str = "value = 1", title: str = "Incorrect value", details: str = "A defect."
) -> dict[str, Any]:
    return {
        "file": "sample.py",
        "key": title.lower().replace(" ", "-"),
        "anchor": anchor,
        "title": title,
        "details": details,
        "tag": "bug",
        "severity": 2,
        "confidence": 9,
        "start_line": 1,
    }


def _record(repo: Path, findings: list[dict[str, Any]]) -> dict[str, Any]:
    head = _git(repo, "rev-parse", "HEAD")
    result = _run(
        repo,
        "record",
        "--scope",
        "pr-test",
        "--reviewed",
        head,
        input_text=json.dumps(findings),
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _commit(repo: Path, path: str) -> None:
    _git(repo, "add", path)
    _git(repo, "commit", "-m", "test: update reviewed source")


def test_record_rejects_untracked_anchor_files(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "untracked.py").write_text("value = 1\n", encoding="utf-8")

    result = _run(
        repo,
        "record",
        "--scope",
        "pr-test",
        "--allow-dirty",
        "--reviewed",
        _git(repo, "rev-parse", "HEAD"),
        input_text=json.dumps([_finding() | {"file": "untracked.py"}]),
    )

    assert result.returncode == 2
    assert "finding anchors must refer to a tracked file" in result.stderr


def test_record_rejects_ignored_anchor_files(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
    _commit(repo, ".gitignore")
    (repo / "ignored.py").write_text("value = 1\n", encoding="utf-8")

    result = _run(
        repo,
        "record",
        "--scope",
        "pr-test",
        "--reviewed",
        _git(repo, "rev-parse", "HEAD"),
        input_text=json.dumps([_finding() | {"file": "ignored.py"}]),
    )

    assert result.returncode == 2
    assert "finding anchors must refer to a tracked file" in result.stderr


def test_reconcile_keeps_deleted_anchor_open_for_inspection(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "sample.py").unlink()
    _commit(repo, "sample.py")
    _record(repo, [_finding() | {"removed_code": True}])

    result = _run(repo, "reconcile", "--scope", "pr-test")

    assert json.loads(result.stdout)["needs_review"][0]["id"] == "RV-1"
    prior = json.loads(_run(repo, "prior", "--scope", "pr-test").stdout)
    assert [entry["id"] for entry in prior["open"]] == ["RV-1"]
    assert prior["fixed"] == []


def test_reconcile_keeps_changed_anchor_open_for_inspection(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _record(repo, [_finding()])
    (repo / "sample.py").write_text("value = 2\n", encoding="utf-8")
    _commit(repo, "sample.py")

    result = _run(repo, "reconcile", "--scope", "pr-test")

    assert json.loads(result.stdout)["needs_review"][0]["id"] == "RV-1"
    prior = json.loads(_run(repo, "prior", "--scope", "pr-test").stdout)
    assert [entry["id"] for entry in prior["open"]] == ["RV-1"]


def test_same_anchor_keeps_distinct_findings_and_deduplicates_repeats(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    first = _finding()
    second = _finding(title="Missing validation", details="A separate defect.")

    result = _record(repo, [first, second, first])

    assert [entry["title"] for entry in result["new"]] == [
        "Incorrect value",
        "Missing validation",
    ]


def test_record_rejects_one_key_for_distinct_findings(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "sample.py").write_text("value = 1\nvalue = 2\n", encoding="utf-8")
    _commit(repo, "sample.py")
    first = _finding()
    second = _finding(anchor="value = 2", title="Missing validation") | {
        "key": first["key"]
    }

    result = _run(
        repo,
        "record",
        "--scope",
        "pr-test",
        "--reviewed",
        _git(repo, "rev-parse", "HEAD"),
        input_text=json.dumps([first, second]),
    )

    assert result.returncode == 2
    assert "finding key 'incorrect-value' is used for multiple problems" in result.stderr


def test_record_migrates_v1_rejection_and_preserves_its_identity(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    finding = _finding()
    legacy_fingerprint = hashlib.sha256(
        json.dumps(
            [finding["file"], [finding["anchor"]], finding["title"], finding["details"]],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()[:16]
    scope_hash = hashlib.sha256(b"pr-test").hexdigest()[:6]
    ledger_path = repo / ".git" / "review-state" / f"pr-test-{scope_hash}.json"
    ledger_path.parent.mkdir(parents=True)
    ledger_path.write_text(
        json.dumps(
            {
                "version": 1,
                "scope": f"pr-test-{scope_hash}",
                "round": 1,
                "findings": [
                    {
                        "id": "RV-1",
                        "file": finding["file"],
                        "anchor": [finding["anchor"]],
                        "fingerprint": legacy_fingerprint,
                        "title": finding["title"],
                        "details": finding["details"],
                        "tag": finding["tag"],
                        "severity": finding["severity"],
                        "confidence": finding["confidence"],
                        "start_line": 1,
                        "end_line": 1,
                        "status": "rejected",
                        "first_round": 1,
                        "last_round": 1,
                        "reopened": 0,
                        "seen": 1,
                        "proposal": None,
                        "thread": None,
                        "aliases": [],
                        "resolution": {
                            "by": "operator",
                            "reason": "not a defect",
                            "round": 1,
                            "at": "2026-01-01T00:00:00+00:00",
                        },
                    }
                ],
                "rounds": [{"round": 1, "head": "legacy-head"}],
            }
        ),
        encoding="utf-8",
    )

    result = _run(
        repo,
        "record",
        "--scope",
        "pr-test",
        "--reviewed",
        _git(repo, "rev-parse", "HEAD"),
        input_text=json.dumps([finding | {"matches": "RV-1"}]),
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["suppressed"][0]["id"] == "RV-1"
    migrated = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert migrated["version"] == 2
    assert migrated["findings"][0]["problem_key"] == finding["key"]


def test_record_keeps_both_shared_lock_filenames(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _record(repo, [_finding()])
    scope_hash = hashlib.sha256(b"pr-test").hexdigest()[:6]
    lock_dir = repo / ".git" / "review-state"

    assert (lock_dir / f"pr-test-{scope_hash}.lock").is_file()
    assert (lock_dir / f"pr-test-{scope_hash}.json.lock").is_file()


def test_record_does_not_dirty_a_checkout_without_pycache_ignore(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _record(repo, [_finding()])

    assert _git(repo, "status", "--porcelain", "--untracked-files=normal") == ""


def test_reopened_finding_clears_resolution_and_old_thread(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    finding = _finding()
    _record(repo, [finding])
    assert _run(repo, "link", "RV-1", "--scope", "pr-test", "--thread", "thread-1").returncode == 0
    assert _run(repo, "fix", "RV-1", "--scope", "pr-test").returncode == 0

    reopened = _record(repo, [finding])["reopened"][0]
    assert reopened["resolution"] is None
    assert reopened["thread"] is None

    threads = _run(
        repo,
        "threads",
        "--scope",
        "pr-test",
        input_text=json.dumps([{"thread": "thread-1", "resolved": True}]),
    )
    assert json.loads(threads.stdout)["unknown"] == ["thread-1"]
    prior = json.loads(_run(repo, "prior", "--scope", "pr-test").stdout)
    assert [entry["id"] for entry in prior["open"]] == ["RV-1"]


def test_rejected_finding_keeps_prior_anchor_identity_after_match(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    finding = _finding()
    _record(repo, [finding])
    result = _run(
        repo, "reject", "RV-1", "--scope", "pr-test", "--reason", "not a defect"
    )
    assert result.returncode == 0

    (repo / "sample.py").write_text("value = 2\n", encoding="utf-8")
    _commit(repo, "sample.py")
    moved = _finding(anchor="value = 2") | {"matches": "RV-1"}
    assert _record(repo, [moved])["suppressed"][0]["id"] == "RV-1"

    (repo / "sample.py").write_text("value = 1\n", encoding="utf-8")
    _commit(repo, "sample.py")
    assert _record(repo, [finding])["suppressed"][0]["id"] == "RV-1"
