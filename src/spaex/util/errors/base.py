"""The base of every spaex diagnostic."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class HaexError(Exception):
    """Base for every diagnostic emitted by the CLI.

    Subclasses set `diagnostic_key` and `exit_code` as class attributes.
    Instances may attach a machine-parseable `context` dict with fields such
    as `entry`, `atom_id`, or `field_path`; the values are formatted by
    `emit_refuse` without leaking secret payload contents.
    """

    message: str = ""
    context: dict[str, str] = field(default_factory=dict)

    diagnostic_key: str = ""
    exit_code: int = 1
    hint: str = ""

    def __post_init__(self) -> None:
        Exception.__init__(self, self.message or self.diagnostic_key)
