# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The Goto grammar: parse a position request and clamp it to a document.

Pure logic with no Qt, so the dialog, the status label, and the headless tests
all speak one grammar. The accepted forms are ``line``, ``line:column``, and
``:column`` (the caret's own line); anything else is unparseable, and the
caller treats that as a no-op.
"""

# ******************************************************************************
import re
from collections.abc import Callable
from dataclasses import dataclass

# One optional line number, then an optional ":column" group. Both numbers are
# digit runs, so a bare ":", "12:", or an empty string parse to nothing.
GOTO_PATTERN = re.compile(r"^(\d+)?(?::(\d+))?$")


# ******************************************************************************
@dataclass(frozen=True)
class GotoTarget:
    """A parsed Goto request; ``None`` means "keep the current value"."""

    line: int | None = None
    column: int | None = None


# ******************************************************************************
def parse_goto(text: str) -> GotoTarget | None:
    """Parse ``text`` into a :class:`GotoTarget`, or ``None`` if unparseable.

    Args:
        text: The raw field text; surrounding whitespace is ignored.

    Returns:
        The target, or ``None`` when the text is not one of the three forms.
    """
    match = GOTO_PATTERN.match(text.strip())
    if match is None:
        return None
    line_text, column_text = match.groups()
    if line_text is None and column_text is None:
        return None
    return GotoTarget(
        line=int(line_text) if line_text is not None else None,
        column=int(column_text) if column_text is not None else None,
    )


# ******************************************************************************
def resolve_goto(
    target: GotoTarget,
    block_count: int,
    current_line: int,
    line_length: Callable[[int], int],
) -> tuple[int, int]:
    """Resolve ``target`` to a clamped 1-based ``(line, column)``.

    A missing line falls back to ``current_line``; a missing column resolves
    to 1, the start of the line. Lines clamp to ``[1, block_count]``; columns
    clamp to ``[1, line_length(line) + 1]`` — the ``+ 1`` lets the caret rest
    after the line's last character.

    Args:
        target: The parsed request.
        block_count: The document's block count; always at least 1.
        current_line: The caret's 1-based line, used when the target omits one.
        line_length: Called with a 1-based line; returns its length in
            characters (excluding the newline).

    Returns:
        The clamped ``(line, column)``, both 1-based.
    """
    line = target.line if target.line is not None else current_line
    line = max(1, min(line, max(1, block_count)))
    if target.column is None:
        return line, 1
    return line, max(1, min(target.column, line_length(line) + 1))
