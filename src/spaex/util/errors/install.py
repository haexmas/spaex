"""Diagnostics: install publication: install.lock, the publisher clone, writing and its checks."""

from __future__ import annotations

from dataclasses import dataclass

from spaex.util import exit_codes
from spaex.util.errors.base import HaexError


@dataclass
class InstallLockMissingError(HaexError):
    diagnostic_key: str = "install-lock-missing"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = "Run `spaex install` to (re)generate install.lock."


@dataclass
class InstallLockSchemaInvalidError(HaexError):
    diagnostic_key: str = "install-lock-schema-invalid"
    exit_code: int = exit_codes.VALIDATION_REFUSE
    hint: str = "Regenerate install.lock via `spaex install`."


@dataclass
class InstallLockGenerationInconsistentError(HaexError):
    """A read bracketed by `install.lock`'s `generation_id` still disagreed
    after one retry (research.md R9, FR-015): a concurrent `spaex install`
    kept publishing new generations faster than the read could complete."""

    diagnostic_key: str = "install-lock-generation-inconsistent"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = "Re-run the command; this is caused by a concurrent `spaex install`."


@dataclass
class PublisherCloneUnavailableError(HaexError):
    diagnostic_key: str = "publisher-clone-unavailable"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = "Ensure the publisher clone exists under $SPAEX_STATE/repos/."


@dataclass
class PinnedRevisionNotFoundError(HaexError):
    diagnostic_key: str = "pinned-revision-not-found"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = "Fetch the missing revision into the publisher clone."


@dataclass
class ContributionFileNotFoundError(HaexError):
    diagnostic_key: str = "contribution-file-not-found"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = "Verify the declared contribution path exists at the pinned revision."


@dataclass
class MoleculeTreePathNotFoundError(HaexError):
    diagnostic_key: str = "molecule-tree-path-not-found"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = (
        "Verify the molecule path exists in the publisher repository at the pinned revision."
    )


@dataclass
class MoleculeTreeExtractionError(HaexError):
    diagnostic_key: str = "molecule-tree-extraction-failed"
    exit_code: int = exit_codes.IO_REFUSE
    hint: str = (
        "Check the publisher repository is reachable and the local cache is writable; "
        "if the failure persists, the source content may be malformed."
    )


@dataclass
class PostWriteValidationError(HaexError):
    diagnostic_key: str = "post-write-validation-failed"
    exit_code: int = exit_codes.POST_WRITE_VALIDATION
    hint: str = "Investigate storage-layer corruption; both output files were rolled back."


@dataclass
class ConstitutionWriterBusyError(HaexError):
    diagnostic_key: str = "constitution-writer-busy"
    exit_code: int = exit_codes.WRITER_BUSY
    hint: str = "Another `spaex install` is running; retry after it releases the lock."


@dataclass
class PlaintextSecretDetectedError(HaexError):
    diagnostic_key: str = "plaintext-secret-detected"
    exit_code: int = exit_codes.PLAINTEXT_SECRET
    hint: str = "Remove the secret; commit no plaintext credentials."


@dataclass
class TerminalUnsafeContributionError(HaexError):
    diagnostic_key: str = "terminal-unsafe-contribution"
    exit_code: int = exit_codes.TERMINAL_UNSAFE_CONTRIBUTION
    hint: str = "Reject terminal control characters other than LF and TAB."


@dataclass
class ConstitutionConcealmentInstructionError(HaexError):
    diagnostic_key: str = "constitution-concealment-instruction"
    exit_code: int = exit_codes.CONSTITUTION_CONCEALMENT
    hint: str = "Reject candidates instructing agents to conceal or withhold information."


@dataclass
class UsageError(HaexError):
    diagnostic_key: str = "usage"
    exit_code: int = exit_codes.USAGE
    hint: str = ""
