"""`spaex constitution trace` (Spec 023 T056, reworked by Spec 030).

Finds a fragment, or a line of one, in `.spaex/constitution.md` and reports
where it came from: the atom, the pinned molecule, and whether the line is
inside an excluded passage.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from spaex.behavior import render as behavior_render
from spaex.behavior.fragment import (
    PROJECT_SCOPE,
    BehaviorFragment,
    FragmentValidationError,
)
from spaex.behavior.orchestrate import CONSTITUTION_D_DIRNAME
from spaex.behavior.passages import canonical_lines
from spaex.model.consumer_manifest import ConsumerManifest, flatten_compound_pins
from spaex.paths import composed_constitution_path, manifest_path
from spaex.util import exit_codes


def run_constitution_trace(args: argparse.Namespace) -> int:
    """`spaex constitution trace <query>` (T056, reworked by Spec 030 research R11).

    `query` is an exact scoped fragment id (`<molecule-id>/<fragment-id>`), a
    molecule id, or a phrase from a fragment. A bare `<fragment-id>` (no
    molecule scope) that matches a known fragment id is rejected as ambiguous
    rather than silently treated as a phrase.
    """
    repo_root = Path(args.repo_root).resolve()
    query = str(args.query)
    fmt = getattr(args, "format", None) or "text"

    spaex_md_path = composed_constitution_path(repo_root)
    if not spaex_md_path.exists():
        return _emit_trace_result(
            fmt,
            matches=(),
            error=(
                "no .spaex/constitution.md found; run `spaex install` or "
                "`spaex constitution build` first"
            ),
        )

    text = spaex_md_path.read_text(encoding="utf-8")
    try:
        document = behavior_render.parse(text)
    except behavior_render.RenderError as exc:
        return _emit_trace_result(
            fmt,
            matches=(),
            error=(
                f".spaex/constitution.md is not a format version 2 constitution ({exc}); "
                "run `spaex install` or `spaex constitution build`"
            ),
        )
    if document.version != behavior_render.FORMAT_VERSION or not document.blocks:
        return _emit_trace_result(
            fmt,
            matches=(),
            error=(
                f".spaex/constitution.md is format version {document.version}, not "
                f"{behavior_render.FORMAT_VERSION}; run `spaex install` or "
                "`spaex constitution build`"
            ),
        )
    blocks = document.blocks
    scoped_ids = {block.scoped_id for block in blocks}
    molecule_ids = {scoped_id.split("/", 1)[0] for scoped_id in scoped_ids}
    fragment_ids = {scoped_id.split("/", 1)[1] for scoped_id in scoped_ids if "/" in scoped_id}

    matches: list[_TraceMatch]
    if "/" in query and query in scoped_ids:
        matches = [_TraceMatch(block) for block in blocks if block.scoped_id == query]
    elif "/" not in query and query in molecule_ids:
        matches = [
            _TraceMatch(block)
            for block in blocks
            if block.scoped_id.split("/", 1)[0] == query
        ]
    elif "/" not in query and query in fragment_ids:
        return _emit_trace_result(
            fmt,
            matches=(),
            error=(
                f"{query!r} is a bare fragment id, which is ambiguous across "
                "molecules; provide <molecule-id>/<fragment-id> instead"
            ),
        )
    else:
        matches = _phrase_matches(blocks, query, repo_root=repo_root)

    if not matches:
        return _emit_trace_result(fmt, matches=(), error=f"no fragment matches {query!r}")

    molecule_pins = _load_molecule_pins(repo_root)
    return _emit_trace_result(
        fmt, matches=tuple(matches), molecule_pins=molecule_pins, repo_root=repo_root
    )


@dataclass(frozen=True)
class _TraceMatch:
    """A traced fragment block, or one line of it when found by phrase."""

    block: behavior_render.ParsedBlock
    line: int | None = None
    line_text: str | None = None
    excluded_kept: tuple[str, ...] | None = None


def _phrase_matches(
    blocks: Sequence[behavior_render.ParsedBlock],
    phrase: str,
    *,
    repo_root: Path,
) -> list[_TraceMatch]:
    found: list[_TraceMatch] = []
    for block in blocks:
        molecule_id, _, fragment_id = block.scoped_id.partition("/")
        fragment_path = (
            repo_root
            / ".spaex"
            / CONSTITUTION_D_DIRNAME
            / molecule_id
            / f"{fragment_id}.md"
        )
        try:
            fragment = BehaviorFragment.from_file(
                fragment_path, molecule_id=molecule_id
            )
            lines = canonical_lines(fragment.body)
        except (OSError, UnicodeError, FragmentValidationError):
            lines = block.body.split("\n")
            if lines and lines[-1] == "":
                lines.pop()
        excluded_offsets: list[tuple[int, int, tuple[str, ...]]] = []
        for prior_markers, exclusion in enumerate(block.exclusions):
            start = exclusion.file_start - block.start_line + 1 - prior_markers * 2
            end = start + len(exclusion.text_lines) - 1
            excluded_offsets.append((start, end, exclusion.kept))
        for source_number, line in enumerate(lines, start=1):
            if phrase not in line:
                continue
            inside = next(
                (
                    (start, end, kept)
                    for start, end, kept in excluded_offsets
                    if start <= source_number <= end
                ),
                None,
            )
            extra_markers = sum(
                1 if start <= source_number <= end else 2 if end < source_number else 0
                for start, end, _kept in excluded_offsets
            )
            number = block.start_line + source_number - 1 + extra_markers
            found.append(
                _TraceMatch(
                    block,
                    line=number,
                    line_text=line,
                    excluded_kept=inside[2] if inside is not None else None,
                )
            )
    return found


def _emit_trace_result(
    fmt: str,
    *,
    matches: tuple[_TraceMatch, ...],
    error: str | None = None,
    molecule_pins: dict[str, tuple[str, str]] | None = None,
    repo_root: Path | None = None,
) -> int:
    """Write matching fragments in the requested format and return the trace exit code."""
    if not matches:
        if fmt == "json":
            sys.stdout.write(
                json.dumps({"matches": [], "error": error}, indent=2) + "\n"
            )
        else:
            sys.stdout.write(f"{error}\n")
        return 1

    assert molecule_pins is not None
    assert repo_root is not None
    records = [
        _render_match(match, repo_root=repo_root, molecule_pins=molecule_pins)
        for match in matches
    ]
    if fmt == "json":
        sys.stdout.write(
            json.dumps({"matches": records}, indent=2, sort_keys=True) + "\n"
        )
    else:
        blocks = [_render_match_text(record, repo_root=repo_root) for record in records]
        sys.stdout.write("\n\n".join(blocks) + "\n")
    return exit_codes.SUCCESS


def _render_match(
    match: _TraceMatch,
    *,
    repo_root: Path,
    molecule_pins: dict[str, tuple[str, str]],
) -> dict[str, object]:
    """Build a provenance record for a fragment block or a line inside it."""
    scoped_id = match.block.scoped_id
    molecule_id, _, fragment_id = scoped_id.partition("/")
    source: dict[str, object] = {
        "scoped_id": scoped_id,
        "atom_source": _lookup_atom_source(repo_root, molecule_id, fragment_id),
    }
    if molecule_id == PROJECT_SCOPE:
        source["project_local"] = True
    else:
        pin = molecule_pins.get(molecule_id)
        if pin is not None:
            source["molecule_source"] = pin[0]
            source["molecule_revision"] = pin[1]
            source["pinned_in"] = _manifest_display_path(repo_root)
    record: dict[str, object] = {
        "source": source,
        "modality": match.block.modality,
        "lines": [match.block.start_line, match.block.end_line],
        "exclusions": [
            {"lines": [e.file_start, e.file_end], "kept": list(e.kept)}
            for e in match.block.exclusions
        ],
    }
    if match.line is not None:
        record["line"] = match.line
        record["text"] = match.line_text
        record["excluded"] = match.excluded_kept is not None
        if match.excluded_kept is not None:
            record["kept"] = list(match.excluded_kept)
    return record


def _render_match_text(record: dict[str, object], *, repo_root: Path) -> str:
    source = record["source"]
    assert isinstance(source, dict)
    lines_range = record["lines"]
    assert isinstance(lines_range, list)
    lines = [f"Fragment: {source['scoped_id']}"]
    if "line" in record:
        lines.append(f"Line:     {record['line']}: {record['text']}")
        if record.get("excluded"):
            lines.append(f"Excluded: yes, kept {', '.join(record['kept'])}")  # type: ignore[arg-type]
    lines.append(
        f"Lines:    {lines_range[0]}-{lines_range[1]} of .spaex/constitution.md"
    )
    if record.get("modality"):
        lines.append(f"Modality: {record['modality']}")
    lines.append(f"Atom:     {source.get('atom_source') or '(unavailable)'}")
    if source.get("project_local"):
        lines.append(
            "Molecule: (project-local fragment; declared in "
            f"{_manifest_display_path(repo_root)}'s constitution.local_fragments)"
        )
    elif "molecule_source" in source:
        lines.append(
            f"Molecule: {source['molecule_source']}@"
            f"{source['molecule_revision']} (pinned in {source['pinned_in']})"
        )
    else:
        lines.append(
            "Molecule: (unknown; not found in "
            f"{_manifest_display_path(repo_root)})"
        )
    exclusions = record["exclusions"]
    assert isinstance(exclusions, list)
    for exclusion in exclusions:
        lines.append(
            f"Excluded passage: lines {exclusion['lines'][0]}-{exclusion['lines'][1]}, "
            f"kept {', '.join(exclusion['kept'])}"
        )
    return "\n".join(lines)


def _lookup_atom_source(
    repo_root: Path, molecule_id: str, fragment_id: str
) -> str | None:
    """Read `atom_source` from the materialized fragment file.

    Not carried by `.spaex/constitution.md` itself, so this reads
    `.spaex/constitution.d/<molecule-id>/<fragment-id>.md` back, per
    fragment-format.md's header schema. Returns `None` when the fragment
    file is missing or unparseable (e.g. a stale composed Constitution after the
    fragment was removed) rather than failing the whole trace.
    """
    path = (
        repo_root
        / ".spaex"
        / CONSTITUTION_D_DIRNAME
        / molecule_id
        / f"{fragment_id}.md"
    )
    if not path.exists():
        return None
    try:
        fragment = BehaviorFragment.from_file(path, molecule_id=molecule_id)
    except (OSError, FragmentValidationError):
        return None
    return fragment.atom_source


def _load_molecule_pins(repo_root: Path) -> dict[str, tuple[str, str]]:
    """Best-effort `molecule_id -> (source, revision)` map from the manifest.

    Returns an empty map when the manifest is missing or invalid:
    `constitution trace`'s own exit codes are only 0/1
    (contracts/cli-surface.md §"spaex constitution trace"), so an unrelated
    manifest problem must not fail the whole command.
    """
    path = manifest_path(repo_root)
    if not path.exists():
        return {}
    try:
        manifest = ConsumerManifest.from_json(path.read_bytes())
    except (OSError, ValueError, KeyError):
        return {}
    return flatten_compound_pins(manifest)


def _manifest_display_path(repo_root: Path) -> str:
    """Return the active manifest path for human-readable provenance output."""
    return manifest_path(repo_root).relative_to(repo_root).as_posix()


__all__ = ["run_constitution_trace"]
