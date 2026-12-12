from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_reconcile_refuses_untracked_files(tmp_path: Path) -> None:
    script = Path(__file__).parents[2] / ".review-state" / "review_state.py"
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test"], check=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.invalid"], check=True
    )
    (repo / ".review-state").mkdir()
    (repo / ".review-state" / "review_state.py").write_bytes(script.read_bytes())
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "test: create clean repository"],
        check=True,
        capture_output=True,
        text=True,
    )
    (repo / "untracked.py").write_text("value = 1\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(repo / ".review-state" / "review_state.py"), "reconcile"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert "working tree has uncommitted changes" in result.stderr
