"""Units: the fixed passages of a fragment body (Spec 032, research R4)."""

from __future__ import annotations

import pytest

from spaex.behavior.passages import PassageError, canonical_lines, units, widen_to_units

from ._fragments import make_fragment

BODY = (
    "# Title\n"  # 1
    "\n"  # 2
    "Intro line one\n"  # 3
    "intro line two.\n"  # 4
    "\n"  # 5
    "- first item\n"  # 6
    "  continues here\n"  # 7
    "- second item\n"  # 8
    "  - nested item\n"  # 9
    "    nested continues\n"  # 10
    "1. numbered item\n"  # 11
    "\n"  # 12
    "```sh\n"  # 13
    "run one\n"  # 14
    "\n"  # 15
    "run two\n"  # 16
    "```\n"  # 17
    "Closing paragraph.\n"  # 18
)


def test_units_are_headings_paragraphs_list_items_and_whole_code_blocks() -> None:
    fragment = make_fragment("m", "f", BODY)

    assert units(fragment) == (
        (1, 1),  # heading
        (3, 4),  # paragraph
        (6, 7),  # list item with its continuation line
        (8, 8),  # list item; its nested item is a unit of its own
        (9, 10),  # nested item with its continuation line
        (11, 11),  # numbered item
        (13, 17),  # fenced block, blank line inside included
        (18, 18),  # paragraph directly after the fence
    )


def test_units_do_not_overlap_and_cover_every_non_blank_line() -> None:
    fragment = make_fragment("m", "f", BODY)
    lines = canonical_lines(fragment.body)

    covered = [n for start, end in units(fragment) for n in range(start, end + 1)]

    assert len(covered) == len(set(covered))
    assert {n for n, line in enumerate(lines, start=1) if line.strip()} <= set(covered)


def test_an_unclosed_fence_runs_to_the_end_of_the_body() -> None:
    fragment = make_fragment("m", "f", "Text\n\n```\ncode\nmore\n")

    assert units(fragment) == ((1, 1), (3, 5))


@pytest.mark.parametrize(
    ("cited", "widened"),
    [
        ((7, 7), (6, 7)),  # one line of a two-line item is the whole item
        ((6, 8), (6, 8)),  # two items stay two items
        ((10, 11), (9, 11)),  # from inside the nested item into the next item
        ((14, 14), (13, 17)),  # a line inside a fence is the whole block
        ((4, 6), (3, 7)),  # across a blank line: both units, the blank line between them
        ((1, 1), (1, 1)),
    ],
)
def test_a_cited_range_is_widened_to_the_units_it_touches(
    cited: tuple[int, int], widened: tuple[int, int]
) -> None:
    fragment = make_fragment("m", "f", BODY)

    assert widen_to_units(fragment, *cited) == widened


def test_a_range_of_blank_lines_only_cannot_be_widened() -> None:
    fragment = make_fragment("m", "f", BODY)

    with pytest.raises(PassageError):
        widen_to_units(fragment, 2, 2)
