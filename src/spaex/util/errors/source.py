"""Diagnostics: source repositories, manifests, and the constitution they contribute."""

from __future__ import annotations

from dataclasses import dataclass

from spaex.util import exit_codes
from spaex.util.errors.base import HaexError


@dataclass
class CredentialInUrlError(HaexError):
    diagnostic_key: str = "credential-in-source-url"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Remove credentials from the URL. Configure git to use a credential helper instead."


@dataclass
class UnsupportedSchemeError(HaexError):
    diagnostic_key: str = "unsupported-source-scheme"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Use https:// or ssh:// for the atom source."


@dataclass
class PermissionOnlyEntryError(HaexError):
    diagnostic_key: str = "permission-only-entry"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Permission-only entries cannot be widened into v2 atom grants."


@dataclass
class IdentityMismatchError(HaexError):
    diagnostic_key: str = "identity-not-github-nor-reverse-dns"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Provide a reverse-DNS identity or a GitHub org/user identity."


@dataclass
class MissingRemoteOriginError(HaexError):
    diagnostic_key: str = "missing-remote-origin"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = "Configure `git remote add origin` before running spaex."


@dataclass
class MissingPublisherManifestError(HaexError):
    diagnostic_key: str = "publisher-manifest-not-found"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Verify the publisher declares manifest.json at the pinned revision."


@dataclass
class MissingAtomManifestError(HaexError):
    diagnostic_key: str = "atom-manifest-not-found"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Verify the atom declares its manifest.json at the pinned revision."


@dataclass
class AtomIdCollisionError(HaexError):
    diagnostic_key: str = "atom-id-collision"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Two different (source, revision) pairs map to the same atom-id."


@dataclass
class MoleculeAtomsCategoryOverlapError(HaexError):
    diagnostic_key: str = "atoms-category-overlap"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = "A delivered path may appear in only one atoms.<category>."


@dataclass
class ExclusiveAtomPathCollisionError(HaexError):
    """Spec 027 FR-003: two adopted molecules claim the same exclusive-category path.

    New cross-molecule enforcement, distinct from `atoms-category-overlap`
    (which only ever caught one molecule's own manifest declaring a path
    twice — `behavior` atoms never had their own destination path to
    collide on before this feature).
    """

    diagnostic_key: str = "exclusive-atom-path-collision"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "Only one adopted molecule may declare a given path under an exclusive atom category."
    )


@dataclass
class ExclusiveAtomPathEscapesRepoError(HaexError):
    """Spec 027 FR-010: an exclusive-category destination resolves outside the repo root."""

    diagnostic_key: str = "exclusive-atom-path-escapes-repo"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "Remove the symlinked ancestor directory redirecting this path outside the repository."
    )


@dataclass
class ExclusiveAtomPathUnsupportedShapeError(HaexError):
    """An exclusive-category path cannot round-trip through install.lock's schema.

    `install-lock.v4.schema.json`'s `paths` items only accept a bare
    single-segment filename or a path whose first segment starts with a
    literal dot; a molecule manifest's own `RepoRelativePath` validation is
    looser (it merely forbids absolute paths, backslashes, and `.`/`..`
    segments), so a nested path without a leading dot-segment (e.g.
    `config/tool.toml`) would pass manifest parsing yet fail the very next
    `install.lock` read.
    """

    diagnostic_key: str = "exclusive-atom-path-unsupported-shape"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "Declare the exclusive atom's path as a bare root-level filename "
        "(e.g. flake.nix) or nested under a leading dot-segment (e.g. "
        ".codex/foo.md)."
    )


@dataclass
class NixPackagesFragmentInvalidError(HaexError):
    """Spec 027 FR-009: a `nix_packages` fragment is not a non-empty array of non-empty strings."""

    diagnostic_key: str = "nix-packages-fragment-invalid"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = (
        "Declare nix_packages as a non-empty JSON array of non-empty "
        "package-identifier strings."
    )


@dataclass
class VersionBelowMinError(HaexError):
    diagnostic_key: str = "spaex-version-below-min"
    exit_code: int = exit_codes.SYSTEM_REFUSE
    hint: str = "Upgrade the installed spaex to satisfy `spaex_min_version`."


@dataclass
class SpaexVersionUnsupportedError(HaexError):
    diagnostic_key: str = "spaex-version-unsupported"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Use the current `.spaex/manifest.json` schema."


@dataclass
class NoSourcesDeclaredError(HaexError):
    diagnostic_key: str = "no-sources-declared"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Add at least one atom that contributes a constitution."


@dataclass
class ConstitutionAlreadyAdoptedError(HaexError):
    diagnostic_key: str = "constitution-already-adopted"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = (
        "Adopt only one constitution-contributing molecule, or combine the "
        "constitutions externally."
    )


@dataclass
class ConstitutionNotAssembledError(HaexError):
    diagnostic_key: str = "constitution-not-assembled"
    exit_code: int = exit_codes.INPUT_REFUSE
    hint: str = "Run `spaex install` first."
