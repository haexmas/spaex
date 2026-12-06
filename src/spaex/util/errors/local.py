"""Diagnostics: local, per-developer scope (Spec 029)."""

from __future__ import annotations

from dataclasses import dataclass

from spaex.util import exit_codes
from spaex.util.errors.base import HaexError


@dataclass
class LocalManifestInvalidError(HaexError):
    diagnostic_key: str = "local-manifest-invalid"
    exit_code: int = exit_codes.INCOMPLETE_TRANSACTION
    hint: str = (
        "Repair `.spaex/local/manifest.json`, or delete it to drop every local adoption."
    )


@dataclass
class LocalAdoptionShadowedError(HaexError):
    diagnostic_key: str = "local-adoption-shadowed"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "The molecule is already adopted in project scope; project adoptions apply to "
        "everyone, so a local adoption would never take effect."
    )


@dataclass
class LocalPathConflictError(HaexError):
    diagnostic_key: str = "local-path-conflict"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "Local scope never writes project-owned or git-tracked paths; "
        "run `spaex remove --local <id>` for the conflicting molecule."
    )


@dataclass
class LocalExcludeMalformedError(HaexError):
    diagnostic_key: str = "local-exclude-malformed"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "Repair or delete the `# spaex-local:start` / `# spaex-local:end` block in "
        "git's info/exclude file and retry."
    )


@dataclass
class LocalHookSideEffectError(HaexError):
    diagnostic_key: str = "local-hook-side-effect"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "A local-scope install hook changed a git-tracked or project-owned file; "
        "the change was reverted. Run `spaex remove --local <id>` for that molecule."
    )


@dataclass
class LocalHookRestorationError(HaexError):
    diagnostic_key: str = "local-hook-restoration-failed"
    exit_code: int = exit_codes.INCOMPLETE_TRANSACTION
    hint: str = (
        "A local-scope install hook changed team-owned state and automatic restoration "
        "failed; restore the listed paths manually before retrying."
    )
