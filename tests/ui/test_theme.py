# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The appearance module: the icon catalogue and the tinting engine."""

# ******************************************************************************
import logging
import re
import unicodedata

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPalette, Qt
from PySide6.QtWidgets import QApplication, QStyleFactory

from mollana.infra.settings import Themes
from mollana.ui.keyboard import ALPHABET, MARKS
from mollana.ui.theme import (
    ICON_CATALOGUE,
    SWATCH_ROLES,
    THEMES,
    TintedIconEngine,
    _render,
    applyTheme,
    glyphStem,
    icon,
    imagesDir,
    kbdDir,
    kbdIcon,
    swatch,
)


# ******************************************************************************
def _darkPalette() -> QPalette:
    """A dark palette: white text on the dark window colour."""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, QColor(53, 53, 53))
    return palette


# ******************************************************************************
def test_unknownNameReturnsNullIcon(qapp: QApplication, caplog) -> None:
    """A name outside the catalogue is a null icon and a warning, never a glyph."""
    with caplog.at_level(logging.WARNING):
        result = icon("no-such-icon")
    assert result.isNull()
    assert any("no-such-icon" in message for message in caplog.messages)


# ******************************************************************************
def test_iconTakesTheActiveThemeInk(qapp: QApplication) -> None:
    """Fully opaque pixels carry exactly the palette's WindowText colour."""
    ink = qapp.palette().color(QPalette.ColorRole.WindowText)
    image = icon("save-file").pixmap(QSize(16, 16)).toImage()
    opaque = [
        image.pixelColor(x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() == 255
    ]
    assert opaque
    assert all(colour == ink for colour in opaque)


# ******************************************************************************
def test_wrapTextIconTakesTheActiveThemeInk(qapp: QApplication) -> None:
    """The Energy Icons wrap-text glyph tints like the Phosphor set."""
    assert ICON_CATALOGUE["word-wrap"] == "wrap-text"
    ink = qapp.palette().color(QPalette.ColorRole.WindowText)
    image = icon("word-wrap").pixmap(QSize(32, 32)).toImage()
    opaque = [
        image.pixelColor(x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() == 255
    ]
    assert opaque
    assert all(colour == ink for colour in opaque)


# ******************************************************************************
def test_proofreadIconTakesTheActiveThemeInk(qapp: QApplication) -> None:
    """The Fluent UI System Icons grammar wand tints like the Phosphor set."""
    assert ICON_CATALOGUE["proofread"] == "text-grammar-wand-24-filled"
    ink = qapp.palette().color(QPalette.ColorRole.WindowText)
    image = icon("proofread").pixmap(QSize(32, 32)).toImage()
    opaque = [
        image.pixelColor(x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() == 255
    ]
    assert opaque
    assert all(colour == ink for colour in opaque)


# ******************************************************************************
def test_themeSwitchRecoloursInstalledIcons(qapp: QApplication) -> None:
    """A palette change recolours an icon already installed.

    The engine's key is its serialisation identity, so a theme switch leaves
    it alone: recoloring happens at render time, from the palette.
    """
    installed = icon("save-file")
    engine = TintedIconEngine("save-file")
    beforeImage = installed.pixmap(QSize(24, 24)).toImage()  # bound: live memory
    before = bytes(beforeImage.constBits())
    original = qapp.palette()
    qapp.setPalette(_darkPalette())
    try:
        afterImage = installed.pixmap(QSize(24, 24)).toImage()  # bound: live memory
        after = bytes(afterImage.constBits())
        assert after != before
        assert engine.key() == "save-file"
    finally:
        qapp.setPalette(original)


# ******************************************************************************
def test_rendersAtDevicePixelRatio(qapp: QApplication) -> None:
    """A 2.0 request renders at true device pixels, not upscaled logical pixels."""
    pixmap = icon("save-file").pixmap(QSize(16, 16), 2.0)
    assert pixmap.devicePixelRatio() == 2.0
    assert pixmap.toImage().width() == 32


# ******************************************************************************
def test_disabledModeKeepsAlphaAndShiftsColour(qapp: QApplication) -> None:
    """Disabled keeps the alpha channel and shifts the colour, like Qt's remap."""
    normal = icon("save-file").pixmap(QSize(16, 16))
    disabled = icon("save-file").pixmap(QSize(16, 16), mode=QIcon.Mode.Disabled)
    source, result = normal.toImage(), disabled.toImage()
    assert [
        source.pixelColor(x, y).alpha()
        for y in range(source.height())
        for x in range(source.width())
    ] == [
        result.pixelColor(x, y).alpha()
        for y in range(result.height())
        for x in range(result.width())
    ]
    assert bytes(source.constBits()) != bytes(result.constBits())


# ******************************************************************************
def test_allPhosphorWeightsTakeTheInk(qapp: QApplication) -> None:
    """Regular, fill, and duotone SVG shapes all take the ink; none render black."""
    ink = qapp.palette().color(QPalette.ColorRole.WindowText)
    square = "M32 32 H224 V224 H32 Z"

    svgRoot = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'
    emptyCanvas = '<rect width="256" height="256" fill="none"/>'
    regular = (
        svgRoot
        + emptyCanvas
        + (f'<path d="{square}" fill="none" stroke="currentColor" stroke-width="16"/>')
        + "</svg>"
    )
    fillWeight = svgRoot + emptyCanvas + f'<path d="{square}"/>' + "</svg>"
    duotone = (
        svgRoot
        + emptyCanvas
        + (
            '<polygon points="32 32 224 32 224 224 32 224" opacity="0.2"/>'
            '<polyline points="32 32 224 32 224 224 32 224" fill="none"'
            ' stroke="currentColor" stroke-width="16"/>'
        )
        + "</svg>"
    )

    # The regular weight: a stroked outline, transparent interior.
    outline = _render(regular.encode("utf-8"), ink, QSize(32, 32), 1.0).toImage()
    assert outline.pixelColor(16, 16).alpha() == 0
    stroke = outline.pixelColor(16, 4)
    assert stroke.alpha() == 255
    assert stroke == ink

    # The fill weight: a path with no fill attribute must take the ink.
    solid = _render(fillWeight.encode("utf-8"), ink, QSize(32, 32), 1.0).toImage()
    centre = solid.pixelColor(16, 16)
    assert centre.alpha() == 255
    assert centre == ink

    # The duotone weight: the backdrop is the same ink at 0.2 opacity.
    backdrop = _render(duotone.encode("utf-8"), ink, QSize(32, 32), 1.0).toImage()
    faded = backdrop.pixelColor(16, 16)
    assert abs(faded.alpha() - 51) <= 3
    assert QColor(faded.red(), faded.green(), faded.blue()) == ink


# ******************************************************************************
def test_catalogueCoversExactlyTheImageFolder() -> None:
    """The catalogue and the image folder agree in both directions.

    Every Phosphor stem the catalogue points at exists as a file, no file is
    unreferenced, and the folder holds no subdirectories and exactly the two
    non-SVG brand files.
    """
    directory = imagesDir()
    assert all(not entry.is_dir() for entry in directory.iterdir())
    stems = {entry.stem for entry in directory.iterdir() if entry.suffix == ".svg"}
    assert set(ICON_CATALOGUE.values()) == stems
    assert {entry.name for entry in directory.iterdir() if entry.suffix != ".svg"} == {
        "mollana.ico",
        "mollana64.png",
    }


# ******************************************************************************
def test_kbdFolderCoversExactlyTheKeyboardCodepoints() -> None:
    """The glyph folder and the keyboard's codepoint lists agree in both directions.

    Every alphabet letter and every mark has its ``glyph-<hex>.svg`` file,
    and the folder holds nothing else: no stray glyph and no subdirectory.
    """
    codepoints = [ord(char) for char in ALPHABET] + [ord(mark.char) for mark in MARKS]
    expected = {glyphStem(chr(cp)) for cp in codepoints}
    directory = kbdDir()
    assert all(entry.is_file() for entry in directory.iterdir())
    assert {entry.stem for entry in directory.glob("glyph-*.svg")} == expected


# ******************************************************************************
def test_kbdIconTakesTheActiveThemeInk(qapp: QApplication) -> None:
    """A keyboard glyph tints with the palette's WindowText, like a catalogue icon."""
    ink = qapp.palette().color(QPalette.ColorRole.WindowText)
    # 48 px: on the shared frame the alif stroke is thin, and only a large
    # render leaves it fully opaque pixels to compare against the ink.
    image = kbdIcon("\u0627").pixmap(QSize(48, 48)).toImage()
    opaque = [
        image.pixelColor(x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() == 255
    ]
    assert opaque
    assert all(colour == ink for colour in opaque)


# ******************************************************************************
def test_unknownKbdCharReturnsNullIcon(qapp: QApplication, caplog) -> None:
    """A codepoint without a generated glyph is a null icon and a warning."""
    with caplog.at_level(logging.WARNING):
        result = kbdIcon("A")
    assert result.isNull()
    assert any("0041" in message for message in caplog.messages)


# ******************************************************************************
def test_renderFitsTheViewBoxWithoutStretching(qapp: QApplication) -> None:
    """The glyph keeps its proportions: the viewBox fits the box, centred.

    QtSvg stretches the viewBox to any rectangle it is given and ignores
    ``preserveAspectRatio``, so ``_render`` computes the SVG ``meet`` fit
    itself: a 10:1 wide rectangle in a square box becomes a wide, short,
    centred band, never a stretched square.
    """
    wide = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 10">'
        '<path d="M0 0H100V10H0Z"/></svg>'
    )
    ink = qapp.palette().color(QPalette.ColorRole.WindowText)
    image = _render(wide.encode("utf-8"), ink, QSize(28, 28), 1.0).toImage()
    rows = [
        y
        for y in range(image.height())
        if any(image.pixelColor(x, y).alpha() > 0 for x in range(image.width()))
    ]
    columns = [
        x
        for x in range(image.width())
        if any(image.pixelColor(x, y).alpha() > 0 for y in range(image.height()))
    ]
    assert len(columns) >= 25  # as wide as the box allows
    assert len(rows) <= 5  # a band, not a full box
    assert min(rows) >= 10 and max(rows) <= 17  # centred vertically


# ******************************************************************************
def test_letterProportionsSurviveTheSharedFrame(qapp: QApplication) -> None:
    """Proportion survives: the tallest letter renders taller than a short one.

    Under a per-glyph tight fit every letter filled the key, so a short
    letter matched the tallest; on the shared frame their true heights show.
    """

    def inkRows(char: str) -> int:
        image = kbdIcon(char).pixmap(QSize(28, 28)).toImage()
        return [
            y
            for y in range(image.height())
            if any(image.pixelColor(x, y).alpha() > 0 for x in range(image.width()))
        ]

    tall = len(inkRows("\u063a"))  # ghaf, the tallest letter (~0.96 em)
    short = len(inkRows("\u0646"))  # noon, a short letter
    assert tall > short


# ******************************************************************************
def test_scriptGlyphsShareOneViewBox() -> None:
    """The 62 script glyphs carry one shared viewBox; the Cf signs their own.

    A single viewBox for the letters and marks is what keeps their true
    relative sizes on the keys. The wide decorative signs (general category
    Cf) are the documented exception and are tight-fit instead.
    """
    codepoints = [ord(char) for char in ALPHABET] + [ord(mark.char) for mark in MARKS]
    script = [cp for cp in codepoints if unicodedata.category(chr(cp)) != "Cf"]
    signs = [cp for cp in codepoints if unicodedata.category(chr(cp)) == "Cf"]

    def viewBox(cp: int) -> str:
        text = (kbdDir() / f"glyph-{cp:04x}.svg").read_text(encoding="utf-8")
        return re.search(r'viewBox="([^"]+)"', text).group(1)

    shared = {viewBox(cp) for cp in script}
    assert len(shared) == 1  # every script glyph agrees on one frame
    tight = {viewBox(cp) for cp in signs}
    assert tight.isdisjoint(shared)
    assert len(tight) == len(signs)  # each sign keeps its own box


# ******************************************************************************
def test_numeralSignScalesItsWidthToTheKey(qapp: QApplication) -> None:
    """A wide numeral sign fills the key's width, not its height.

    The five Cf signs are tight-fit and width-driven: U+0604 runs 2.2 em
    wide, so on a square key its width scales to the edge and its height
    stays the short centred band the flourish deserves.
    """
    image = kbdIcon("\u0604").pixmap(QSize(28, 28)).toImage()
    columns = [
        x
        for x in range(image.width())
        if any(image.pixelColor(x, y).alpha() > 0 for y in range(image.height()))
    ]
    rows = [
        y
        for y in range(image.height())
        if any(image.pixelColor(x, y).alpha() > 0 for x in range(image.width()))
    ]
    assert len(columns) >= 25  # the width fills the key
    assert len(rows) <= 10  # the height is a short band


# ******************************************************************************
def test_everyGlyphInkIsCentredHorizontallyOnItsKey(qapp: QApplication) -> None:
    """Every glyph's ink sits centred on its key.

    The shared frame fixes the vertical rhythm, but a glyph's natural x
    position inside the frame is arbitrary - alif starts at the frame's
    left edge - so the generator shifts each glyph's ink onto the frame's
    horizontal centre; the centred meet fit then puts it on the key. The
    tight-fit Cf signs are centred by their own box already.
    """

    def inkCentre(char: str) -> float:
        image = kbdIcon(char).pixmap(QSize(56, 56)).toImage()
        columns = [
            x
            for x in range(image.width())
            if any(image.pixelColor(x, y).alpha() > 0 for y in range(image.height()))
        ]
        assert columns, f"U+{ord(char):04X} renders no ink"
        return (columns[0] + columns[-1]) / 2.0

    centre = (56 - 1) / 2.0  # column indices span 0..55
    codepoints = [ord(ch) for ch in ALPHABET] + [ord(mark.char) for mark in MARKS]
    for cp in codepoints:
        assert abs(inkCentre(chr(cp)) - centre) <= 2.0, f"U+{cp:04X} is off-centre"


# ******************************************************************************
def test_themesCoverEveryThemeAndEveryRole() -> None:
    """Every theme has a spec, and every spec sets every role.

    ``QPalette()`` copies the application palette, so a role left unset keeps
    the platform value; the coverage guard is what catches an inherited bevel.
    """
    assert set(THEMES) == set(Themes)
    for spec in THEMES.values():
        assert set(spec.colors) == set(QPalette.ColorRole) - {
            QPalette.ColorRole.NoRole,
            QPalette.ColorRole.NColorRoles,
        }
        assert set(spec.disabled) == {
            QPalette.ColorRole.WindowText,
            QPalette.ColorRole.Text,
            QPalette.ColorRole.ButtonText,
        }


# ******************************************************************************
def _linear(channel: int) -> float:
    """WCAG 2.x sRGB to linear-light for one channel."""
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _contrast(foreground: QColor, background: QColor) -> float:
    """The WCAG 2.x contrast ratio of ``foreground`` on ``background``."""

    def luminance(colour: QColor) -> float:
        red, green, blue = (
            _linear(colour.red()),
            _linear(colour.green()),
            _linear(colour.blue()),
        )
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    top, bottom = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (top + 0.05) / (bottom + 0.05)


# ******************************************************************************
def test_contrastFloors() -> None:
    """Text, selection, and links clear WCAG AA; HighContrast clears AAA."""
    for theme, spec in THEMES.items():
        window = spec.colors[QPalette.ColorRole.Window]
        base = spec.colors[QPalette.ColorRole.Base]
        highlight = spec.colors[QPalette.ColorRole.Highlight]
        floor = 7.0 if theme is Themes.HighContrast else 4.5
        assert _contrast(spec.colors[QPalette.ColorRole.WindowText], window) >= floor
        assert _contrast(spec.colors[QPalette.ColorRole.Text], base) >= floor
        assert (
            _contrast(
                spec.colors[QPalette.ColorRole.HighlightedText],
                highlight,
            )
            >= floor
        )
        assert _contrast(spec.colors[QPalette.ColorRole.Link], window) >= floor


# ******************************************************************************
def test_applyThemeSwitchesPalettes(qapp: QApplication) -> None:
    """Every theme is drawn by Fusion, and the palettes actually differ.

    ``applyTheme`` is the only writer: it sets the style, installs the
    palette, and leaves no stylesheet behind for a widget to deviate from.
    """
    originalPalette = qapp.palette()
    originalStyle = qapp.style().objectName()
    try:
        windows: list[QColor] = []
        for theme in Themes:
            applyTheme(qapp, theme)
            assert qapp.style().objectName() == "fusion"
            assert qapp.styleSheet() == ""
            assert (
                qapp.palette().color(QPalette.ColorRole.Window)
                == THEMES[theme].colors[QPalette.ColorRole.Window]
            )
            windows.append(qapp.palette().color(QPalette.ColorRole.Window))
        assert len({window.name() for window in windows}) == len(Themes)
    finally:
        qapp.setPalette(originalPalette)
        qapp.setStyle(QStyleFactory.create(originalStyle))


# ******************************************************************************
def test_swatchNamesResolveToDistinctPaletteRoles() -> None:
    """The semantic swatch names resolve to roles every theme distinguishes."""
    assert SWATCH_ROLES["primary"] == QPalette.ColorRole.Highlight
    assert SWATCH_ROLES["secondary"] == QPalette.ColorRole.BrightText


# ******************************************************************************
def test_swatchPaintsItsRoleColourAtRenderTime(qapp: QApplication) -> None:
    """Each swatch fills with its role's current palette colour."""
    palette = qapp.palette()
    for name, role in SWATCH_ROLES.items():
        image = swatch(name).pixmap(QSize(16, 16)).toImage()  # bound: live memory
        opaque = [
            image.pixelColor(x, y)
            for y in range(image.height())
            for x in range(image.width())
            if image.pixelColor(x, y).alpha() == 255
        ]
        assert opaque
        assert all(colour == palette.color(role) for colour in opaque)


# ******************************************************************************
def test_themeSwitchRecoloursSwatches(qapp: QApplication) -> None:
    """A palette change recolours a swatch already installed on a tab.

    The colour is read from the palette at render time, like the icon ink.
    """
    installed = swatch("secondary")
    beforeImage = installed.pixmap(QSize(16, 16)).toImage()  # bound: live memory
    before = bytes(beforeImage.constBits())
    recoloured = qapp.palette()
    recoloured.setColor(QPalette.ColorRole.BrightText, QColor(0, 200, 0))
    original = qapp.palette()
    qapp.setPalette(recoloured)
    try:
        afterImage = installed.pixmap(QSize(16, 16)).toImage()  # bound: live memory
        after = bytes(afterImage.constBits())
        assert after != before
    finally:
        qapp.setPalette(original)


# ******************************************************************************
def test_unknownSwatchNameReturnsNullIcon(qapp: QApplication, caplog) -> None:
    """A name outside the swatch roles is a null icon and a warning."""
    with caplog.at_level(logging.WARNING):
        result = swatch("no-such-swatch")
    assert result.isNull()
    assert any("no-such-swatch" in message for message in caplog.messages)


# ******************************************************************************
def test_swatchRendersAtDevicePixelRatio(qapp: QApplication) -> None:
    """A 2.0 request renders at true device pixels, like the catalogue icons."""
    pixmap = swatch("primary").pixmap(QSize(16, 16), 2.0)
    assert pixmap.devicePixelRatio() == 2.0
    assert pixmap.toImage().width() == 32
