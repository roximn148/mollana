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

The 62 script glyphs share one viewBox - the union of their bounds in font
units - so each key renders its glyph at its true size against the others
and the font's proportional rhythm survives. Each glyph's ink is then
shifted onto the frame's horizontal centre - a glyph's natural x position
inside the union is arbitrary - while the vertical placement (the baseline,
the tatweel composition) is untouched. The decorative numeral signs
(general category Cf, U+0600-U+0604) are the exception: they run far wider
than the script (U+0604 is 2.2 em), so each keeps its own tight viewBox and
is scaled by its width when drawn.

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
    entries = []
    for cp in codepoints:
        category = unicodedata.category(chr(cp))
        name = cmap[cp]
        markBounds = _bounds(glyphSet, name)
        parts = [(_pathD(glyphSet, name), 0.0, 0.0)]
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
                (_pathD(glyphSet, baseName), 0.0, 0.0),
                (_pathD(glyphSet, name), dx, dy),
            ]
            bounds = _union(moved, line)
            mode = "tatweel"
        entries.append((cp, category, parts, bounds, mode))

    # The shared frame: the union of every script glyph (everything that is
    # not a decorative Cf sign). The letters and marks render against this
    # one box so their true relative sizes survive on the keys.
    frame = next(b for _, cat, _, b, _ in entries if cat != "Cf")
    for _, cat, _, bounds, _ in entries:
        if cat != "Cf":
            frame = _union(frame, bounds)
    fx0, fy0, fx1, fy1 = frame
    print(f"shared frame: {fx1 - fx0:.0f} x {fy1 - fy0:.0f} units")

    args.out.mkdir(parents=True, exist_ok=True)
    written: set[str] = set()
    frameCx = (fx0 + fx1) / 2.0
    for cp, category, parts, bounds, mode in entries:
        if category == "Cf":
            xMin, yMin, xMax, yMax = bounds
            fit = "tight"
        else:
            xMin, yMin, xMax, yMax = frame
            fit = "shared"
            # Centre the ink horizontally: the glyph's natural x position
            # inside the frame is arbitrary, so shift it onto the frame's
            # centre. Vertical placement is untouched - the baseline and
            # the tatweel composition carry the above/below reading.
            shift = frameCx - (bounds[0] + bounds[2]) / 2.0
            parts = [(d, tx + shift, ty) for d, tx, ty in parts]
        width, height = xMax - xMin, yMax - yMin
        viewBox = f"{xMin:.1f} {-yMax:.1f} {width:.1f} {height:.1f}"
        drawn = "\n".join(
            f'<path d="{d}"'
            + (f' transform="translate({tx:.1f},{ty:.1f})"' if (tx, ty) != (0.0, 0.0) else "")
            + "/>"
            for d, tx, ty in parts
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewBox}">\n'
            f'<g transform="scale(1,-1)">\n{drawn}\n</g>\n</svg>\n'
        )
        stem = f"glyph-{cp:04x}"
        (args.out / f"{stem}.svg").write_text(svg, encoding="utf-8")
        written.add(stem)
        gw, gh = bounds[2] - bounds[0], bounds[3] - bounds[1]
        print(f"{stem}  {category}  {mode:7}  {fit:6}  {gw:7.1f} x {gh:5.1f}")

    for leftover in sorted(args.out.glob("glyph-*.svg")):
        if leftover.stem not in written:
            print(f"warning: leftover {leftover.name} is not in the codepoint list")
    print(f"wrote {len(written)} glyphs to {args.out}")
    return 0


# ******************************************************************************
if __name__ == "__main__":
    sys.exit(main())
