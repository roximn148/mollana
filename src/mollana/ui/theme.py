# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""Application themes: the colour scheme and the icon catalogue.

Presentation only, which is why this lives in :mod:`mollana.ui` rather than in
:mod:`mollana.infra`. The icon catalogue maps kebab-case references to SVG
stems; :class:`TintedIconEngine` tints each SVG with the active theme's ink
at render time, so a theme switch recolours icons already installed on actions.
The generated keyboard glyphs (:func:`kbdIcon`) live beside the catalogue in
their own folder and share the same engine.
"""

# ******************************************************************************
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from PySide6 import QtSvg
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QIcon,
    QIconEngine,
    QImage,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QStyleFactory

from mollana.infra.logging import getLogger
from mollana.infra.settings import Themes

# The brand image is theme-independent and never tinted; it keeps its own
# accessor rather than passing through the icon catalogue.
BRAND_IMAGE: str = "mollana64.png"

# The close glyph's muted red: fixed across themes, not drawn from the ink.
CLOSE_INK: QColor = QColor(0xC0, 0x39, 0x2B)

# The keyboard's tab swatches: semantic names resolved to palette roles at
# render time. ``primary`` is the theme's accent (the selection colour,
# spent on ``Highlight``); ``secondary`` is the red family (``BrightText``).
# The two are distinguishable in every theme, so the tabs keep their
# identity across a theme switch.
SWATCH_ROLES: dict[str, QPalette.ColorRole] = {
    "primary": QPalette.ColorRole.Highlight,
    "secondary": QPalette.ColorRole.BrightText,
}

# Kebab-case reference name -> SVG stem, in ``imagesDir()``. The sets are
# Phosphor, Energy Icons, and Fluent UI System Icons (MIT), and Material
# Design Icons (Apache 2.0); all are credited in the About box.
ICON_CATALOGUE: dict[str, str] = {
    "new-file": "file-plus",
    "open-file": "folder-open",
    "open-folder": "folder-simple",
    "close-folder": "stack",
    "save-file": "floppy-disk",
    "save-file-as": "floppy-disk-back",
    "close-tab": "x",
    "quit": "sign-out",
    "undo": "arrow-counter-clockwise",
    "redo": "arrow-clockwise",
    "cut": "scissors",
    "copy": "copy",
    "paste": "clipboard",
    "select-all": "selection-all",
    "word-wrap": "wrap-text",
    "spell-check": "text-aa",
    "assist": "globe",
    "line-numbers": "list-numbers",
    "whitespace": "format-pilcrow",
    "region-highlight": "highlight-24-regular",
    "enveloping": "quotes",
    "about": "info",
    "file-tree": "tree-view",
    "keyboard": "keyboard",
    "recent-files": "clock",
    "document": "file-text",
    "clear-recent": "trash",
    "find": "magnifying-glass",
    "replace": "magnifying-glass-plus",
    "goto": "crosshair",
    "next-error": "arrow-down",
    "previous-error": "arrow-up",
    "find-prev": "caret-up",
    "find-next": "caret-down",
    "preferences": "gear",
    "proofread": "text-grammar-wand-24-filled",
}

# Primitives that Phosphor leaves without a fill attribute: the regular weight
# relies on stroke, and the fill weight and duotone backdrop carry no fill at
# all. Tinting inserts the ink as their fill so every weight takes the theme.
_NO_FILL = re.compile(r"<(path|rect|circle|ellipse|polygon|polyline|line)(?![^>]*\sfill=)")


# ******************************************************************************
def imagesDir() -> Path:
    """Return the icon folder, in a checkout or a frozen PyInstaller build."""
    bundle = getattr(sys, "_MEIPASS", None)
    if isinstance(bundle, str):
        return Path(bundle) / "mollana" / "ui" / "resources" / "images"
    return Path(__file__).resolve().parent / "resources" / "images"


# ******************************************************************************
def kbdDir() -> Path:
    """Return the keyboard glyph folder, in a checkout or a frozen build."""
    bundle = getattr(sys, "_MEIPASS", None)
    if isinstance(bundle, str):
        return Path(bundle) / "mollana" / "ui" / "resources" / "kbd"
    return Path(__file__).resolve().parent / "resources" / "kbd"


# ******************************************************************************
def _tint(svg: bytes, ink: QColor) -> bytes:
    """Tint the painted primitives of ``svg`` with ``ink``.

    Phosphor leaves strokes on ``currentColor`` and some primitives without any
    fill. Setting a ``color`` on the ``<svg>`` root resolves the strokes, and
    inserting the ink as a fill covers the fill weight and duotone backdrop.
    """
    text = svg.decode("utf-8")
    text = text.replace("<svg ", f'<svg color="{ink.name()}" ', 1)
    text = _NO_FILL.sub(lambda match: f'<{match.group(1)} fill="{ink.name()}"', text)
    return text.encode("utf-8")


# ******************************************************************************
def _fitRect(viewBox: QRectF, target: QSize) -> QRectF:
    """The centred rectangle the viewBox fits into, proportions kept.

    QtSvg stretches the viewBox to whatever rectangle it is given and does
    not honour ``preserveAspectRatio``, so the SVG ``meet`` fit is computed
    here: a glyph keeps its true proportions, centred in the box. A square
    viewBox in a square target is untouched by it.
    """
    if viewBox.width() <= 0.0 or viewBox.height() <= 0.0:
        return QRectF(0.0, 0.0, float(target.width()), float(target.height()))
    factor = min(target.width() / viewBox.width(), target.height() / viewBox.height())
    width = viewBox.width() * factor
    height = viewBox.height() * factor
    return QRectF(
        (target.width() - width) / 2.0,
        (target.height() - height) / 2.0,
        width,
        height,
    )


# ******************************************************************************
def _render(svg: bytes, ink: QColor, size: QSize, scale: float) -> QPixmap:
    """Tint ``svg`` with ``ink`` and rasterise it at ``size`` times ``scale``.

    The viewBox is fitted to the target without stretching (see
    :func:`_fitRect`). The result is a ``QPixmap`` with ``devicePixelRatio``
    of ``scale``, so a HiDPI request renders at true device pixels rather
    than upscaled ones.
    """
    renderer = QtSvg.QSvgRenderer(_tint(svg, ink))
    target = QSize(
        max(1, round(size.width() * scale)),
        max(1, round(size.height() * scale)),
    )
    pixmap = QPixmap(target)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        renderer.render(painter, _fitRect(renderer.viewBoxF(), target))
    finally:
        painter.end()
    pixmap.setDevicePixelRatio(scale)
    return pixmap


# ******************************************************************************
def _truncated(numerator: int, denominator: int) -> int:
    """Divide like C++ integer division, truncating toward zero."""
    quotient = abs(numerator) // abs(denominator)
    return quotient if (numerator >= 0) == (denominator >= 0) else -quotient


# ******************************************************************************
def _disabledRemap(pixmap: QPixmap, anchor: QColor) -> QPixmap:
    """Apply Qt's ``Disabled`` treatment from ``QCommonStyle::generatedIconPixmap``.

    Each pixel's RGB is replaced by a value from a colour table anchored on
    ``anchor`` (the palette's disabled ``Window`` colour); the alpha channel is
    preserved. This is the same remap Qt applies to its own icons, so a tinted
    icon disables the way a native one does.
    """
    source = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    anchorRed, anchorGreen, anchorBlue = anchor.red(), anchor.green(), anchor.blue()

    reds = [0] * 256
    greens = [0] * 256
    blues = [0] * 256
    for i in range(128):
        reds[i] = (anchorRed * (i << 1)) >> 8
        greens[i] = (anchorGreen * (i << 1)) >> 8
        blues[i] = (anchorBlue * (i << 1)) >> 8
    for i in range(128):
        reds[i + 128] = min(anchorRed + (i << 1), 255)
        greens[i + 128] = min(anchorGreen + (i << 1), 255)
        blues[i + 128] = min(anchorBlue + (i << 1), 255)

    intensity = (77 * anchorRed + 150 * anchorGreen + 28 * anchorBlue) // 255
    factor = 191
    if (
        (anchorRed - factor > anchorGreen and anchorRed - factor > anchorBlue)
        or (anchorGreen - factor > anchorRed and anchorGreen - factor > anchorBlue)
        or (anchorBlue - factor > anchorRed and anchorBlue - factor > anchorGreen)
    ):
        intensity = min(255, intensity + 91)
    elif intensity <= 128:
        intensity -= 51

    for y in range(source.height()):
        for x in range(source.width()):
            colour = source.pixelColor(x, y)
            gray = (colour.red() * 11 + colour.green() * 16 + colour.blue() * 5) >> 5
            index = gray // 3 + (130 - _truncated(intensity, 3))
            source.setPixelColor(
                x, y, QColor(reds[index], greens[index], blues[index], colour.alpha())
            )

    result = QPixmap.fromImage(source)
    result.setDevicePixelRatio(pixmap.devicePixelRatio())
    return result


# ******************************************************************************
def _application() -> QGuiApplication:
    """The running application, cast from the base-class ``instance()``."""
    application = QGuiApplication.instance()
    assert application is not None
    return cast(QGuiApplication, application)


# ******************************************************************************
class TintedIconEngine(QIconEngine):
    """A ``QIconEngine`` that tints an SVG glyph with the active theme's ink.

    The ink is read from the application palette at render time, never captured
    at construction, so an icon already installed on an action recolours when
    the theme changes. ``path`` overrides the catalogue lookup for a glyph
    that lives outside the catalogue, such as a generated keyboard glyph.
    """

    # **************************************************************************
    def __init__(self, name: str, ink: QColor | None = None, path: Path | None = None) -> None:
        super().__init__()
        self._name = name
        self._ink_override = ink
        self._path = path

    # **************************************************************************
    def clone(self) -> QIconEngine:
        return TintedIconEngine(self._name, self._ink_override)

    # **************************************************************************
    def isNull(self) -> bool:
        return False

    # **************************************************************************
    def iconName(self) -> str:
        return self._name

    # **************************************************************************
    def key(self) -> str:
        """The engine's serialisation identity: the reference name.

        ``QIcon`` writes ``key()`` into a data stream when it serialises an
        icon; nothing reads it for caching, so it must not change on a theme
        switch.
        """
        return self._name

    # **************************************************************************
    def _ink(self) -> QColor:
        """The active theme's text colour, or the fixed ink when tinting one.

        A fixed ink overrides the palette for this icon only, so a glyph
        can carry a colour of its own (the close button's muted red)
        without touching the theme's ink.
        """
        if self._ink_override is not None:
            return self._ink_override
        return _application().palette().color(QPalette.ColorRole.WindowText)

    # **************************************************************************
    def _anchor(self) -> QColor:
        """The disabled ``Window`` colour, anchoring the ``Disabled`` remap."""
        palette = _application().palette()
        return palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window)

    # **************************************************************************
    def scaledPixmap(self, size, mode, state, scale) -> QPixmap:
        if self._path is not None:
            svg = self._path.read_bytes()
        else:
            stem = ICON_CATALOGUE[self._name]
            svg = (imagesDir() / f"{stem}.svg").read_bytes()
        result = _render(svg, self._ink(), size, scale)
        if mode is QIcon.Mode.Disabled:
            result = _disabledRemap(result, self._anchor())
        return result

    # **************************************************************************
    def paint(self, painter, rect, mode, state) -> None:
        device = painter.device()
        if device is not None:
            scale = device.devicePixelRatio()
        else:
            scale = _application().devicePixelRatio()
        painter.drawPixmap(rect, self.scaledPixmap(rect.size(), mode, state, scale))


# ******************************************************************************
class SwatchIconEngine(QIconEngine):
    """A ``QIconEngine`` painting one solid palette-role colour.

    The colour is read from the application palette at render time, never
    captured at construction, so a swatch already installed on a tab
    recolours when the theme changes: the same contract as the icon ink.
    Tabs are never disabled, so the ``Disabled`` mode needs no remap.
    """

    # **************************************************************************
    def __init__(self, name: str) -> None:
        super().__init__()
        self._name = name

    # **************************************************************************
    def clone(self) -> QIconEngine:
        return SwatchIconEngine(self._name)

    # **************************************************************************
    def isNull(self) -> bool:
        return False

    # **************************************************************************
    def iconName(self) -> str:
        return self._name

    # **************************************************************************
    def key(self) -> str:
        """The engine's serialisation identity: the swatch name."""
        return self._name

    # **************************************************************************
    def scaledPixmap(self, size, mode, state, scale) -> QPixmap:
        colour = _application().palette().color(SWATCH_ROLES[self._name])
        target = QSize(
            max(1, round(size.width() * scale)),
            max(1, round(size.height() * scale)),
        )
        pixmap = QPixmap(target)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colour)
            edge = min(target.width(), target.height())
            rect = QRectF(0.0, 0.0, float(target.width()), float(target.height()))
            painter.drawRoundedRect(rect, edge * 0.25, edge * 0.25)
        finally:
            painter.end()
        pixmap.setDevicePixelRatio(scale)
        return pixmap

    # **************************************************************************
    def paint(self, painter, rect, mode, state) -> None:
        device = painter.device()
        if device is not None:
            scale = device.devicePixelRatio()
        else:
            scale = _application().devicePixelRatio()
        painter.drawPixmap(rect, self.scaledPixmap(rect.size(), mode, state, scale))


# ******************************************************************************
def icon(name: str, ink: QColor | None = None) -> QIcon:
    """Return the theme-tinted icon for the kebab reference ``name``.

    An unknown reference returns a null ``QIcon`` and logs a warning, rather
    than a wrong glyph. When ``ink`` is given it overrides the theme's ink
    for this icon only.
    """
    stem = ICON_CATALOGUE.get(name)
    if stem is None:
        getLogger("ui").warning("unknown icon reference: %s", name)
        return QIcon()
    return QIcon(TintedIconEngine(name, ink))


# ******************************************************************************
def glyphStem(char: str) -> str:
    """The SVG stem of one keyboard character: ``glyph-`` and its codepoint.

    Codepoint stems, not transliterated letter names: stable forever, and
    the human-facing names already live where they belong (the key tooltips
    and accessible names).
    """
    return f"glyph-{ord(char):04x}"


# ******************************************************************************
def kbdIcon(char: str) -> QIcon:
    """Return the theme-tinted keyboard glyph icon for ``char``.

    A codepoint whose generated SVG is not in :func:`kbdDir` returns a null
    ``QIcon`` and logs a warning, mirroring :func:`icon`. The ink follows
    the theme at render time, like every catalogue icon.
    """
    stem = glyphStem(char)
    path = kbdDir() / f"{stem}.svg"
    if not path.is_file():
        getLogger("ui").warning("no keyboard glyph for U+%04X", ord(char))
        return QIcon()
    return QIcon(TintedIconEngine(stem, path=path))


# ******************************************************************************
def appLogo() -> QIcon:
    """Return the brand logo: theme-independent and never tinted."""
    return QIcon(str(imagesDir() / BRAND_IMAGE))


# ******************************************************************************
def swatch(name: str) -> QIcon:
    """Return the solid-colour tab swatch for the semantic name ``name``.

    An unknown name returns a null ``QIcon`` and logs a warning, mirroring
    :func:`icon`. The colour resolves from the palette at render time.
    """
    if name not in SWATCH_ROLES:
        getLogger("ui").warning("unknown swatch name: %s", name)
        return QIcon()
    return QIcon(SwatchIconEngine(name))


# ******************************************************************************
@dataclass(frozen=True)
class ThemeSpec:
    """One theme's complete palette: every ``ColorRole``, plus the ``Disabled`` overrides.

    ``QPalette()`` copies the application palette, so a role left out of
    ``colors`` keeps the platform value and Fusion would draw bevels and focus
    frames from it. ``Accent`` is the selection colour, spent on ``Highlight``
    in every theme; ``ToolTipBase`` and ``ToolTipText`` are the whole tooltip
    design, the border included, as Qt draws it.
    """

    colors: dict[QPalette.ColorRole, QColor]
    disabled: dict[QPalette.ColorRole, QColor]


# ******************************************************************************
THEMES: dict[Themes, ThemeSpec] = {
    Themes.Light: ThemeSpec(
        colors={
            QPalette.ColorRole.Window: QColor("#f0f0f0"),
            QPalette.ColorRole.WindowText: QColor("#1f1f1f"),
            QPalette.ColorRole.Base: QColor("#ffffff"),
            QPalette.ColorRole.AlternateBase: QColor("#f7f7f7"),
            QPalette.ColorRole.ToolTipBase: QColor("#ffffdc"),
            QPalette.ColorRole.ToolTipText: QColor("#1f1f1f"),
            QPalette.ColorRole.Button: QColor("#f0f0f0"),
            QPalette.ColorRole.ButtonText: QColor("#1f1f1f"),
            QPalette.ColorRole.BrightText: QColor("#b00020"),
            QPalette.ColorRole.Highlight: QColor("#0b5cad"),
            QPalette.ColorRole.HighlightedText: QColor("#ffffff"),
            QPalette.ColorRole.Link: QColor("#0b5cad"),
            QPalette.ColorRole.LinkVisited: QColor("#6a1b9a"),
            QPalette.ColorRole.Text: QColor("#1f1f1f"),
            QPalette.ColorRole.PlaceholderText: QColor("#6e6e6e"),
            QPalette.ColorRole.Accent: QColor("#0b5cad"),
            QPalette.ColorRole.Light: QColor("#ffffff"),
            QPalette.ColorRole.Midlight: QColor("#e3e3e3"),
            QPalette.ColorRole.Dark: QColor("#bfbfbf"),
            QPalette.ColorRole.Mid: QColor("#a9a9a9"),
            QPalette.ColorRole.Shadow: QColor("#7a7a7a"),
        },
        disabled={
            QPalette.ColorRole.WindowText: QColor("#9a9a9a"),
            QPalette.ColorRole.Text: QColor("#9a9a9a"),
            QPalette.ColorRole.ButtonText: QColor("#9a9a9a"),
        },
    ),
    Themes.Dark: ThemeSpec(
        colors={
            QPalette.ColorRole.Window: QColor("#353535"),
            QPalette.ColorRole.WindowText: QColor("#ffffff"),
            QPalette.ColorRole.Base: QColor("#191919"),
            QPalette.ColorRole.AlternateBase: QColor("#353535"),
            QPalette.ColorRole.ToolTipBase: QColor("#2a2a2a"),
            QPalette.ColorRole.ToolTipText: QColor("#ffffff"),
            QPalette.ColorRole.Button: QColor("#353535"),
            QPalette.ColorRole.ButtonText: QColor("#ffffff"),
            QPalette.ColorRole.BrightText: QColor("#ff8a80"),
            QPalette.ColorRole.Highlight: QColor("#2a82da"),
            QPalette.ColorRole.HighlightedText: QColor("#000000"),
            QPalette.ColorRole.Link: QColor("#7cc0ff"),
            QPalette.ColorRole.LinkVisited: QColor("#d0a9f5"),
            QPalette.ColorRole.Text: QColor("#ffffff"),
            QPalette.ColorRole.PlaceholderText: QColor("#9a9a9a"),
            QPalette.ColorRole.Accent: QColor("#2a82da"),
            QPalette.ColorRole.Light: QColor("#4a4a4a"),
            QPalette.ColorRole.Midlight: QColor("#414141"),
            QPalette.ColorRole.Dark: QColor("#1f1f1f"),
            QPalette.ColorRole.Mid: QColor("#2a2a2a"),
            QPalette.ColorRole.Shadow: QColor("#141414"),
        },
        disabled={
            QPalette.ColorRole.WindowText: QColor("#8a8a8a"),
            QPalette.ColorRole.Text: QColor("#8a8a8a"),
            QPalette.ColorRole.ButtonText: QColor("#8a8a8a"),
        },
    ),
    Themes.HighContrast: ThemeSpec(
        colors={
            QPalette.ColorRole.Window: QColor("#000000"),
            QPalette.ColorRole.WindowText: QColor("#ffffff"),
            QPalette.ColorRole.Base: QColor("#000000"),
            QPalette.ColorRole.AlternateBase: QColor("#000000"),
            QPalette.ColorRole.ToolTipBase: QColor("#000000"),
            QPalette.ColorRole.ToolTipText: QColor("#ffffff"),
            QPalette.ColorRole.Button: QColor("#000000"),
            QPalette.ColorRole.ButtonText: QColor("#ffffff"),
            QPalette.ColorRole.BrightText: QColor("#ff0000"),
            QPalette.ColorRole.Highlight: QColor("#1aebff"),
            QPalette.ColorRole.HighlightedText: QColor("#000000"),
            QPalette.ColorRole.Link: QColor("#ffff00"),
            QPalette.ColorRole.LinkVisited: QColor("#ffff00"),
            QPalette.ColorRole.Text: QColor("#ffffff"),
            QPalette.ColorRole.PlaceholderText: QColor("#a0a0a0"),
            QPalette.ColorRole.Accent: QColor("#1aebff"),
            QPalette.ColorRole.Light: QColor("#ffffff"),
            QPalette.ColorRole.Midlight: QColor("#ffffff"),
            QPalette.ColorRole.Dark: QColor("#000000"),
            QPalette.ColorRole.Mid: QColor("#808080"),
            QPalette.ColorRole.Shadow: QColor("#000000"),
        },
        disabled={
            QPalette.ColorRole.WindowText: QColor("#a0a0a0"),
            QPalette.ColorRole.Text: QColor("#a0a0a0"),
            QPalette.ColorRole.ButtonText: QColor("#a0a0a0"),
        },
    ),
}


# ******************************************************************************
def applyTheme(app: QApplication, theme: Themes) -> None:
    """Apply ``theme`` to ``app``: the Fusion style and the spec's palette.

    Fusion is the style in every theme, and every role is set from the spec,
    so nothing inherits from the platform and no stylesheet exists: the whole
    window derives its colour from the palette, and the icon ink follows the
    palette's ``WindowText`` with no mechanism of its own.
    """
    app.setStyle(QStyleFactory.create("Fusion"))
    spec = THEMES[theme]
    palette = QPalette()
    for role, colour in spec.colors.items():
        palette.setColor(role, colour)
    for role, colour in spec.disabled.items():
        palette.setColor(QPalette.ColorGroup.Disabled, role, colour)
    app.setPalette(palette)


# ******************************************************************************
