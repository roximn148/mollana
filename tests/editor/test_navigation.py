# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The Goto grammar: the three accepted forms, and clamping to document bounds."""

# ******************************************************************************
import pytest

from mollana.editor.navigation import GotoTarget, parse_goto, resolve_goto


# ******************************************************************************
def test_parse_accepts_the_three_forms() -> None:
    """A line, a line:column pair, and a bare :column."""
    assert parse_goto("12") == GotoTarget(line=12)
    assert parse_goto("12:5") == GotoTarget(line=12, column=5)
    assert parse_goto(":5") == GotoTarget(column=5)


# ******************************************************************************
def test_parse_ignores_surrounding_whitespace() -> None:
    assert parse_goto("  12:5  ") == GotoTarget(line=12, column=5)


# ******************************************************************************
@pytest.mark.parametrize(
    "text",
    ["", ":", "12:", "abc", "12.5", "1:2:3", "12 5", "-1", "+3", "12:abc"],
)
def test_parse_rejects_everything_else(text: str) -> None:
    assert parse_goto(text) is None


# ******************************************************************************
def test_parse_keeps_zero_for_clamping() -> None:
    """Zero parses; resolve_goto clamps it to the first line."""
    assert parse_goto("0") == GotoTarget(line=0)


# ******************************************************************************
def test_resolve_line_only_lands_at_the_start_of_the_line() -> None:
    assert resolve_goto(
        GotoTarget(line=3), block_count=10, current_line=1, line_length=lambda n: 5
    ) == (3, 1)


# ******************************************************************************
def test_resolve_line_and_column_combination() -> None:
    assert resolve_goto(
        GotoTarget(line=3, column=4), block_count=10, current_line=1, line_length=lambda n: 5
    ) == (3, 4)


# ******************************************************************************
def test_resolve_bare_column_uses_the_current_line() -> None:
    assert resolve_goto(
        GotoTarget(column=4), block_count=10, current_line=7, line_length=lambda n: 5
    ) == (7, 4)


# ******************************************************************************
def test_resolve_clamps_to_the_document_bounds() -> None:
    lengths = {1: 3, 2: 8}

    def line_length(number: int) -> int:
        return lengths[number]

    # Past the end: the last line, and the column one past its last character.
    assert resolve_goto(GotoTarget(line=99, column=99), 2, 1, line_length) == (2, 9)
    # Below the start: the first line, column 1.
    assert resolve_goto(GotoTarget(line=0, column=0), 2, 1, line_length) == (1, 1)


# ******************************************************************************
def test_resolve_column_may_rest_after_the_last_character() -> None:
    """A 3-character line holds columns 1..4; the caret can rest after the last one."""
    assert resolve_goto(GotoTarget(line=1, column=4), 1, 1, lambda n: 3) == (1, 4)
    assert resolve_goto(GotoTarget(line=1, column=100), 1, 1, lambda n: 3) == (1, 4)


# ******************************************************************************
def test_resolve_an_empty_line_holds_only_column_one() -> None:
    assert resolve_goto(GotoTarget(line=1, column=5), 1, 1, lambda n: 0) == (1, 1)
