# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""Generate the keyboard glyph SVGs in ``resources/kbd`` from any OpenType font.

Usage::

    uv run --with fonttools python scripts/generate-kbd-glyphs.py --font path/to/font.ttf

Every codepoint the on-screen keyboard shows (ALPHABET plus MARKS, imported
from ``mollana.ui.keyboard`` so the list never drifts) becomes
``glyph-<hex>.svg``: the glyph's outline, extracted font-agnostically and
carrying no fill attribute, so the theme's tinting engine supplies the ink
like every catalogue icon. Combining marks (Unicode general category Mn/Mc)
are composed on the tatweel (U+0640) so the mark reads above or below the
line: centred on it at a fixed gap, keeping the side the mark belongs to,
because a true-height composition (a superscript alef rides almost a full
em above the line) would shrink to a speck at key size. Every other
codepoint is the raw outline.

The font is a build-time choice. Regenerating with another font overwrites
the same stems; the About credit must name whichever font the shipped SVGs
came from. The script never writes a timestamp, so the output is
deterministic.
"""

# ******************************************************************************
import argparse
import sys
import unicodedata
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

from mollana.ui.keyboard import ALPHABET, MARKS

TATWEEL = "\u0640"
"""The elongation stroke: the marks' base, never a key of its own."""

TATWEEL_GAP = 60.0
"""The vertical gap between the tatweel line and a composed mark."""

OUT_DIR = Path(__file__).resolve().parent.parent / "src" / "mollana" / "ui" / "resources" / "kbd"


# ******************************************************************************
def _pathD(glyphSet, name: str) -> str:
    """The SVG path data of one glyph, in font units (y up)."""
    pen = SVGPathPen(glyphSet)
    glyphSet[name].draw(pen)
    return pen.getCommands()


# ******************************************************************************
def _bounds(glyphSet, name: str) -> tuple[float, float, float, float]:
    """The outline bounds of one glyph, in font units (y up)."""
    pen = BoundsPen(glyphSet)
    glyphSet[name].draw(pen)
    assert pen.bounds is not None, f"glyph {name} has no outline"
    return pen.bounds


# ******************************************************************************
def _union(a, b) -> tuple[float, float, float, float]:
    """The bounds covering both rectangles."""
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


# ******************************************************************************
def _placeOnLine(mark, line, gap: float) -> tuple[float, float]:
    """The translation that centres ``mark`` on the tatweel ``line``.

    The mark keeps its shape and its side: above the line when its centre
    sits above the line's centre, below it otherwise.
    """
    mx0, my0, mx1, my1 = mark
    tx0, ty0, tx1, ty1 = line
    dx = (tx0 + tx1) / 2 - (mx0 + mx1) / 2
    above = (my0 + my1) / 2 >= (ty0 + ty1) / 2
    dy = (ty1 + gap) - my0 if above else (ty0 - gap) - my1
    return dx, dy


# ******************************************************************************
def main() -> int:
    parser = argparse.ArgumentParser(description="Generate the keyboard glyph SVGs.")
    parser.add_argument(
        "--font", required=True, type=Path, help="the OpenType font (.ttf/.otf) to extract from"
    )
    parser.add_argument("--out", default=OUT_DIR, type=Path, help="the output folder")
    args = parser.parse_args()

    font = TTFont(str(args.font))
    cmap = font.getBestCmap()
    codepoints = [ord(ch) for ch in ALPHABET] + [ord(mark.char) for mark in MARKS]
    missing = [cp for cp in [*codepoints, ord(TATWEEL)] if cp not in cmap]
    if missing:
        listed = ", ".join(f"U+{cp:04X}" for cp in missing)
        print(f"error: {args.font} is missing: {listed}")
        return 1
    print(f"source: {font['name'].getDebugName(4)} ({args.font})")

    glyphSet = font.getGlyphSet()
    args.out.mkdir(parents=True, exist_ok=True)
    written: set[str] = set()
    for cp in codepoints:
        category = unicodedata.category(chr(cp))
        name = cmap[cp]
        markBounds = _bounds(glyphSet, name)
        parts = [(_pathD(glyphSet, name), "")]
        bounds = markBounds
        mode = "raw"
        if category in ("Mn", "Mc"):
            baseName = cmap[ord(TATWEEL)]
            line = _bounds(glyphSet, baseName)
            dx, dy = _placeOnLine(markBounds, line, TATWEEL_GAP)
            moved = (
                markBounds[0] + dx,
                markBounds[1] + dy,
                markBounds[2] + dx,
                markBounds[3] + dy,
            )
            parts = [
                (_pathD(glyphSet, baseName), ""),
                (_pathD(glyphSet, name), f' transform="translate({dx:.1f},{dy:.1f})"'),
            ]
            bounds = _union(moved, line)
            mode = "tatweel"
        xMin, yMin, xMax, yMax = bounds
        width, height = xMax - xMin, yMax - yMin
        viewBox = f"{xMin:.1f} {-yMax:.1f} {width:.1f} {height:.1f}"
        drawn = "\n".join(f'<path d="{d}"{t}/>' for d, t in parts)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewBox}">\n'
            f'<g transform="scale(1,-1)">\n{drawn}\n</g>\n</svg>\n'
        )
        stem = f"glyph-{cp:04x}"
        (args.out / f"{stem}.svg").write_text(svg, encoding="utf-8")
        written.add(stem)
        aspect = width / height if height else float("inf")
        wide = "  <-- wide" if aspect > 2.5 else ""
        print(f"{stem}  {category}  {mode:7}  {width:7.1f} x {height:5.1f}  {aspect:.2f}{wide}")

    for leftover in sorted(args.out.glob("glyph-*.svg")):
        if leftover.stem not in written:
            print(f"warning: leftover {leftover.name} is not in the codepoint list")
    print(f"wrote {len(written)} glyphs to {args.out}")
    return 0


# ******************************************************************************
if __name__ == "__main__":
    sys.exit(main())
