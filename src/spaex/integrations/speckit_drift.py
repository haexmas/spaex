"""Repairing Spec Kit integrations whose managed files have gone.

`install.lock` only records that an integration was selected. These helpers
ask the official CLI which integrations lost their output and prepare the
CLI's own record so the next install restores them.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from spaex.integrations.speckit_cli import run_cli


@dataclass(frozen=True)
class Drift:
    """Previously-installed integrations whose managed output needs repair.

    ``refresh`` keys still have a readable official manifest and only miss
    managed files, so ``integration upgrade`` restores them in place.
    ``reinstall`` keys have no usable manifest and need a fresh install.
    """

    refresh: frozenset[str] = frozenset()
    reinstall: frozenset[str] = frozenset()


def detect_drift(
    keys: Sequence[str],
    *,
    repo_root: Path,
    executable: Sequence[str],
) -> Drift:
    """Flag previously-installed integrations whose managed files are gone.

    ``install.lock`` only remembers that an integration was *selected*; it
    never checks whether the official CLI's own output tree (``.claude/``,
    ``.agents/``, ...) still exists on disk. That tree is typically
    per-checkout and gitignored, so a fresh clone, a ``git clean``, or a
    manual deletion all silently desync it from the lock without spaex
    noticing — the next install would otherwise skip these keys forever.
    This asks the official CLI's own health check instead of trusting the
    record.

    The exit code is not consulted: specify-cli 1.0.11 exits 1 exactly when
    it reports missing managed files, alongside a well-formed JSON payload.
    Only output that is not a status payload counts as a failed check.
    """
    result = run_cli([*executable, "integration", "status", "--json"], repo_root=repo_root)
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return Drift()
    if not isinstance(payload, dict):
        return Drift()
    manifests = payload.get("manifests")
    if not isinstance(manifests, dict):
        return Drift()
    reinstall = frozenset(
        key
        for key in keys
        if not isinstance(manifests.get(key), dict) or not manifests[key].get("readable", False)
    )
    refresh = frozenset(
        key for key in keys if key not in reinstall and manifests[key].get("missing_files")
    )
    return Drift(refresh=refresh, reinstall=reinstall)


def clear_stale_registrations(repo_root: Path, keys: frozenset[str]) -> str | None:
    """Drop drifted keys from the official CLI's own installation record.

    As of specify-cli 1.0.6, ``specify integration install <key>`` refuses
    to touch a key it already considers installed — even with ``--force``,
    it just reports "no files changed" and exits 0, and the default
    integration counts as installed on its own. This path only serves keys
    without a usable manifest (``Drift.reinstall``), for example in a fresh
    clone that commits ``.specify/integration.json`` but ignores the
    per-integration manifests; keys that merely miss files are refreshed
    through ``integration upgrade`` instead. Clearing only the drifted keys'
    own entries in ``.specify/integration.json`` (never touching sibling
    keys), including the default when it is one of them, is what makes the
    official CLI treat the follow-up ``install`` call in
    ``install_selected`` as a genuine fresh install instead of a no-op.

    Returns the cleared default key, which must be reinstalled first so the
    official CLI records it as the default again.
    """
    path = repo_root / ".specify" / "integration.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    installed = data.get("installed_integrations")
    if not isinstance(installed, list):
        return None
    default = data.get("default_integration", data.get("integration"))
    cleared_default = default if isinstance(default, str) and default in keys else None
    remaining = [key for key in installed if key not in keys]
    if remaining == installed and cleared_default is None:
        return None
    data["installed_integrations"] = remaining
    settings = data.get("integration_settings")
    if isinstance(settings, dict):
        for key in keys:
            settings.pop(key, None)
    if cleared_default is not None:
        for field in ("integration", "default_integration"):
            if data.get(field) == cleared_default:
                del data[field]
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return cleared_default
