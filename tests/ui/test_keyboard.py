# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The on-screen Urdu keyboard: grid construction and focused-field routing."""

# ******************************************************************************
from pyraya import PyRaya
from PySide6.QtCore import QEvent, QMargins, QSize, Qt
from PySide6.QtGui import QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QWidget,
)

from mollana.ui.find_widget import FindWidget
from mollana.ui.keyboard import (
    ALPHABET,
    CONTROL_FONT_SIZE,
    MARKS,
    Density,
    UrduKeyboardDock,
    UrduKeyboardPanel,
)


# ******************************************************************************
def _glyphButton(panel: UrduKeyboardPanel, char: str) -> QPushButton:
    """The alphabet key that types ``char``: identity lives in the name."""
    return next(b for b in panel.findChildren(QPushButton) if b.accessibleName() == char)


# ******************************************************************************
def _glyphSize(panel: UrduKeyboardPanel) -> QSize:
    """The size of the first alphabet key."""
    return _glyphButton(panel, "\u0622").size()


# ******************************************************************************
def _tabs(widget: QWidget) -> QTabWidget:
    """The widget's tab widget; every page contract reaches through it."""
    tabs = widget.findChild(QTabWidget)
    assert tabs is not None
    return tabs


# ******************************************************************************
def test_panelDefaultsToSpacedMetrics(qapp: QApplication) -> None:
    """The dock's panel ships Spaced: 45 px glyphs, 60x45 controls, word labels."""
    panel = UrduKeyboardPanel()
    assert panel.density() is Density.Spaced
    assert _glyphSize(panel) == QSize(45, 45)
    control = next(b for b in panel.findChildren(QPushButton) if b.text() == "Bksp")
    assert control.size() == QSize(60, 45)


# ******************************************************************************
def test_compactDensityPacksKeysAndUsesGlyphs(qapp: QApplication) -> None:
    """Compact: 34 px glyphs, 48x34 controls, glyphs on all six controls."""
    panel = UrduKeyboardPanel()
    panel.setDensity(Density.Compact)
    assert panel.density() is Density.Compact

    glyphs = [b for b in panel.findChildren(QPushButton) if b.accessibleName() in ALPHABET]
    assert len(glyphs) == 42
    assert all(b.size() == QSize(34, 34) for b in glyphs)
    assert all(b.iconSize() == QSize(21, 21) for b in glyphs)

    labels = {b.text(): b for b in panel.findChildren(QPushButton)}
    for glyph in ("\u21a4", "\u2715", "\u21e4", "\u21e5", "\u2190", "\u2192"):
        assert glyph in labels
        assert labels[glyph].size() == QSize(48, 34)
    assert not ({"Del", "Bksp", "Home", "End"} & set(labels))


# ******************************************************************************
def test_controlTypeIsTheSameInBothDensities(qapp: QApplication) -> None:
    """Density changes geometry only, never the key typeface."""
    panel = UrduKeyboardPanel()
    control = next(b for b in panel.findChildren(QPushButton) if b.text() == "Bksp")
    glyph = _glyphButton(panel, "\u0622")
    spacedControlFont = control.font()
    assert ["Calibri", "Arial"] == spacedControlFont.families()
    assert spacedControlFont.pixelSize() == CONTROL_FONT_SIZE

    panel.setDensity(Density.Compact)
    assert control.font() == spacedControlFont
    assert glyph.text() == ""  # the icon key carries no text at any density
    assert not control.styleSheet()  # colour comes from the palette, not a sheet


# ******************************************************************************
def test_controlKeysCarryTheirWordsAsTooltips(qapp: QApplication) -> None:
    """Compact glyphs stay unambiguous: every control names itself on hover."""
    panel = UrduKeyboardPanel()
    tooltips = {b.toolTip() for b in panel.findChildren(QPushButton)}
    assert {"Delete", "Backspace", "Home", "End", "Move left", "Move right"} <= tooltips

    panel.setDensity(Density.Compact)
    tooltips = {b.toolTip() for b in panel.findChildren(QPushButton)}
    assert {"Delete", "Backspace", "Home", "End", "Move left", "Move right"} <= tooltips


# ******************************************************************************
def test_glyphIconScalesWithTheKeyBox(qapp: QApplication) -> None:
    """The icon key's artwork scales with the density's key box."""
    panel = UrduKeyboardPanel()
    glyph = _glyphButton(panel, "\u0622")
    assert glyph.iconSize() == QSize(28, 28)

    panel.setDensity(Density.Compact)
    assert glyph.iconSize() == QSize(21, 21)
    assert glyph.size() == QSize(34, 34)


# ******************************************************************************
def test_characterKeysAreIconOnly(qapp: QApplication) -> None:
    """Character keys carry no text: the glyph icon is the face, the accessible
    name is the character, and the icon scales with the density."""
    panel = UrduKeyboardPanel()
    chars = [b for b in panel.findChildren(QPushButton) if b.accessibleName()]
    assert len(chars) == 67  # 42 alphabet + 25 marks
    assert all(b.text() == "" for b in chars)
    assert all(not b.icon().isNull() for b in chars)
    assert all(b.iconSize() == QSize(28, 28) for b in chars)

    panel.setDensity(Density.Compact)
    assert all(b.iconSize() == QSize(21, 21) for b in chars)


# ******************************************************************************
def test_compactTightensSpacingAndMargins(qapp: QApplication) -> None:
    """Compact: zero grid spacing, 8 px group gap, 2 px margins."""
    panel = UrduKeyboardPanel()
    panel.setDensity(Density.Compact)

    layout = panel.layout()
    assert layout is not None
    assert layout.contentsMargins() == QMargins(2, 2, 2, 2)

    # Only the control grid hangs off the top level; the tab widget is a
    # widget item, and the two page grids live inside the tab pages.
    grids = [
        item.layout()
        for index in range(layout.count())
        if (item := layout.itemAt(index)).layout() is not None and item.widget() is None
    ]
    assert len(grids) == 1
    tabs = _tabs(panel)
    pageGrids = [tabs.widget(index).layout() for index in range(tabs.count())]
    assert len(pageGrids) == 2
    for grid in [*grids, *pageGrids]:
        assert grid is not None  # every page installed its grid
        assert grid.spacing() == 0
        assert grid.contentsMargins() == QMargins(0, 0, 0, 0)


# ******************************************************************************
def test_panelHasTwoColourCodedTabsOnTheLeft(qapp: QApplication) -> None:
    """Two icon-only tabs run down the left of the keys: no text to rotate."""
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    assert tabs.count() == 2
    assert tabs.tabPosition() == QTabWidget.TabPosition.West
    assert tabs.documentMode()
    assert tabs.tabText(0) == ""  # no text: the swatches carry the identity
    assert tabs.tabText(1) == ""
    assert not tabs.tabIcon(0).isNull()
    assert not tabs.tabIcon(1).isNull()
    # The two swatches are distinct colours, not one colour twice.
    first = tabs.tabIcon(0).pixmap(QSize(16, 16)).toImage()  # bound: live memory
    second = tabs.tabIcon(1).pixmap(QSize(16, 16)).toImage()  # bound: live memory
    assert bytes(first.constBits()) != bytes(second.constBits())


# ******************************************************************************
def test_theTabsNameThemselvesOnHover(qapp: QApplication) -> None:
    """The textless tabs carry their descriptions as tooltips."""
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    assert tabs.tabToolTip(0) == "Urdu alphabet"
    assert tabs.tabToolTip(1) == "Marks and signs"


# ******************************************************************************
def test_alphabetPageKeepsTheFullAlphabet(qapp: QApplication) -> None:
    """Tab 1 is the 42-glyph alphabet, verbatim and in order."""
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    buttons = tabs.widget(0).findChildren(QPushButton)
    assert [b.accessibleName() for b in buttons] == ALPHABET
    assert all(b.text() == "" for b in buttons)


# ******************************************************************************
def test_marksPageCarriesEveryMarkWithItsName(qapp: QApplication) -> None:
    """Tab 2 carries all 25 marks and signs, each named as its tooltip.

    The page arranges the keys by their approved grouping (pinned by the
    next test), so the pair check is a lookup, not an order.
    """
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    buttons = tabs.widget(1).findChildren(QPushButton)
    assert len(buttons) == 25
    assert {b.accessibleName(): b.toolTip() for b in buttons} == {
        mark.char: mark.name for mark in MARKS
    }


# ******************************************************************************
def test_marksPageArrangesColumnsRightToLeft(qapp: QApplication) -> None:
    """The approved arrangement: three rows, harakat right, signs left.

    Column 1 (zabar/pesh/zer) sits rightmost of the page and each group
    reads top to bottom in its column; the two sign rows occupy their own
    five-column block to the left, right to left, leaving its third row
    empty.
    """
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    page = tabs.widget(1)
    grid = page.layout()
    position = {}
    for row in range(grid.rowCount()):
        for col in range(grid.columnCount()):
            item = grid.itemAtPosition(row, col)
            if item is not None and item.widget() is not None:
                position[item.widget().accessibleName()] = (row, col)

    groups = [
        [chr(0x64E), chr(0x64F), chr(0x650)],
        [chr(0x64B), chr(0x64C), chr(0x64D)],
        [chr(0x651), chr(0x652), chr(0x658)],
        [chr(0x653), chr(0x670), chr(0x656)],
        [chr(0x657), chr(0x654), chr(0x655)],
    ]
    for column, group in enumerate(groups):
        col = 9 - column  # column 1 rightmost of the ten-column page
        for row, char in enumerate(group):
            assert position[char] == (row, col)

    sign_rows = [
        [chr(0x610), chr(0x611), chr(0x612), chr(0x613), chr(0x614)],
        [chr(0x600), chr(0x601), chr(0x602), chr(0x603), chr(0x604)],
    ]
    for row, chars in enumerate(sign_rows):
        for col, char in enumerate(chars):
            assert position[char] == (row, 4 - col)

    # the sign block's third row is empty
    assert not any(row == 2 and col < 5 for row, col in position.values())


# ******************************************************************************
def test_shiftPressOpensTheMarksPageAndAMarksClickReverts(qapp: QApplication) -> None:
    """Shift flips the tabs both ways; a marks click is the other way home.

    The press needs no release to unwind: it flips alphabet to marks and
    marks back, a held key's auto-repeat presses are dropped, and the marks
    page's own clicks still revert it.
    """
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    field = QLineEdit()
    field.show()
    field.setFocus()
    qapp.processEvents()

    def pressShift() -> None:
        QApplication.sendEvent(
            qapp,
            QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Shift, Qt.KeyboardModifier.NoModifier),
        )

    pressShift()
    assert tabs.currentIndex() == 1

    buttons = tabs.widget(1).findChildren(QPushButton)
    first = buttons[0]
    field.clear()
    first.click()
    assert field.text() == first.accessibleName()
    assert tabs.currentIndex() == 0

    pressShift()
    assert tabs.currentIndex() == 1
    pressShift()
    assert tabs.currentIndex() == 0  # the flip works both ways

    # the fifth positional argument is the auto-repeat flag
    repeat = QKeyEvent(
        QEvent.Type.KeyPress,
        Qt.Key.Key_Shift,
        Qt.KeyboardModifier.NoModifier,
        "",
        True,
    )
    QApplication.sendEvent(qapp, repeat)
    assert tabs.currentIndex() == 0  # a held key's repeats do not flip


# ******************************************************************************
def test_switchingTabsSwapsThePagesAndLeavesTheControls(qapp: QApplication) -> None:
    """The tab strip picks the visible page; the control grid never moves."""
    panel = UrduKeyboardPanel()
    tabs = _tabs(panel)
    assert tabs.widget(1).isHidden()  # page 2 starts hidden behind tab 1
    tabs.setCurrentIndex(1)
    assert tabs.currentIndex() == 1
    assert not tabs.widget(1).isHidden()
    assert tabs.widget(0).isHidden()
    controls = {b.text(): b for b in panel.findChildren(QPushButton)}
    for name in ("Del", "Bksp", "Home", "End"):
        assert not tabs.isAncestorOf(controls[name])  # outside the tabs


# ******************************************************************************
def test_markKeyTypesItsOwnCodepoint(qapp: QApplication) -> None:
    """Every marks key inserts its codepoint into the focused field."""
    dock = UrduKeyboardDock()
    tabs = _tabs(dock)
    field = QLineEdit()
    field.show()
    field.setFocus()
    qapp.processEvents()
    buttons = tabs.widget(1).findChildren(QPushButton)
    for button in buttons:
        field.clear()
        button.click()
        assert field.text() == button.accessibleName()


# ******************************************************************************
def test_aMarkLandsAfterItsBaseCharacter(qapp: QApplication) -> None:
    """A harakat key marks the letter before it: the mark joins the base."""
    dock = UrduKeyboardDock()
    tabs = _tabs(dock)
    field = QLineEdit()
    field.show()
    field.setText("\u0628")  # bez stands as the base letter
    field.setCursorPosition(1)
    field.setFocus()
    qapp.processEvents()
    zabar = next(
        b for b in tabs.widget(1).findChildren(QPushButton) if b.accessibleName() == "\u064e"
    )
    zabar.click()
    assert field.text() == "\u0628\u064e"


# ******************************************************************************
def test_dockTakesThePanelBackSpaced(qapp: QApplication) -> None:
    """However the dialog left it, the dock's panel returns Spaced."""
    dock = UrduKeyboardDock()
    panel = dock.widget()
    assert isinstance(panel, UrduKeyboardPanel)
    panel.setDensity(Density.Compact)

    dock.detachPanel()
    dock.attachPanel(panel, False)

    assert panel.density() is Density.Spaced
    assert _glyphSize(panel) == QSize(45, 45)
    assert {b.text() for b in panel.findChildren(QPushButton)} >= {
        "Del",
        "Bksp",
        "Home",
        "End",
    }


# ******************************************************************************
def test_dockBuildsCharacterAndControlGrid(qapp: QApplication) -> None:
    """Both pages sit in the dock: 42 glyphs, 25 marks, six controls."""
    dock = UrduKeyboardDock()
    buttons = dock.findChildren(QPushButton)
    assert len(buttons) == 73  # 42 alphabet + 25 marks + 6 control buttons
    # The flat "first button" pin is gone: the tab widget's internal stack
    # orders the pages, and each page's own test pins its order.
    names = {b.accessibleName() for b in buttons if b.accessibleName()}
    texts = {b.text() for b in buttons}
    assert names >= set(ALPHABET)
    assert texts >= {"Del", "Bksp", "Home", "End", "\u2190", "\u2192"}
    assert all(b.focusPolicy() == Qt.FocusPolicy.NoFocus for b in buttons)
    assert dock.windowTitle() == "Urdu Keyboard"
    assert dock.allowedAreas() == Qt.DockWidgetArea.BottomDockWidgetArea
    # py12 keeps the dock movable; see the ruling for the full feature set
    assert dock.features() & QDockWidget.DockWidgetFeature.DockWidgetMovable
    # Floatable would let the dock's floating tool window activate without
    # any focused target inside, leaving the keys dead there.
    assert not (dock.features() & QDockWidget.DockWidgetFeature.DockWidgetFloatable)


# ******************************************************************************
def test_dockLendsAndTakesBackTheSamePanel(qapp: QApplication) -> None:
    """The panel is the app's one keyboard: lending it empties the dock."""
    dock = UrduKeyboardDock()
    panel = dock.widget()
    assert isinstance(panel, UrduKeyboardPanel)

    detached, wasVisible = dock.detachPanel()
    assert detached is panel
    assert dock.widget() is not panel  # the slot is emptied for the dialog
    assert not wasVisible  # the dock was never shown

    dock.attachPanel(panel, False)
    assert dock.widget() is panel


# ******************************************************************************
def test_characterClickInsertsIntoTheFocusedField(qapp: QApplication) -> None:
    """Clicking a glyph key types into whatever QLineEdit currently holds focus."""
    dock = UrduKeyboardDock()
    field = QLineEdit()
    field.show()
    field.setFocus()
    qapp.processEvents()
    buttons = dock.findChildren(QPushButton)
    buttons[0].click()
    assert field.text() == buttons[0].accessibleName()
    field.selectAll()
    buttons[3].click()
    assert field.text() == buttons[3].accessibleName()  # replaced, not appended


# ******************************************************************************
def test_controlKeysIntoTheFocusedField(qapp: QApplication) -> None:
    """Bksp/Del step and Home/End/+/> act on the focused QLineEdit like py12."""
    dock = UrduKeyboardDock()
    buttons = {b.text(): b for b in dock.findChildren(QPushButton)}

    field = QLineEdit("salam")
    field.show()
    field.setCursorPosition(len("salam"))
    field.setFocus()
    qapp.processEvents()
    buttons["Bksp"].click()
    assert field.text() == "sala"
    field.clear()
    field.setText("s")
    field.setCursorPosition(0)
    buttons["Del"].click()
    assert field.text() == ""

    empty = QLineEdit()
    empty.show()
    empty.setFocus()
    qapp.processEvents()
    buttons["Bksp"].click()  # backspace at position 0: silent no-op
    assert empty.text() == ""

    field = QLineEdit("salam")
    field.show()
    field.setCursorPosition(2)
    field.setFocus()
    qapp.processEvents()
    buttons["\u2190"].click()  # RTL visual-left: logical cursor advances
    assert field.cursorPosition() == 3
    buttons["\u2192"].click()  # and visual-right retreats
    assert field.cursorPosition() == 2


# ******************************************************************************
def test_characterClickInsertsIntoTheFocusedEditor(qapp: QApplication) -> None:
    """Clicking a glyph key types into whatever QPlainTextEdit has focus."""
    dock = UrduKeyboardDock()
    editor = QPlainTextEdit("salam")
    editor.show()
    editor.moveCursor(QTextCursor.MoveOperation.End)  # the caret starts where the text ends
    editor.setFocus()
    qapp.processEvents()
    buttons = dock.findChildren(QPushButton)
    buttons[0].click()
    assert editor.toPlainText() == "salam" + buttons[0].accessibleName()
    editor.selectAll()
    buttons[2].click()
    assert editor.toPlainText() == buttons[2].accessibleName()  # replaced, not appended


# ******************************************************************************
def test_controlKeysIntoTheFocusedEditor(qapp: QApplication) -> None:
    """Bksp/Del/Home/End/+/> drive the focused editor's cursor."""
    dock = UrduKeyboardDock()
    buttons = {b.text(): b for b in dock.findChildren(QPushButton)}

    editor = QPlainTextEdit()
    editor.show()
    editor.setFocus()
    qapp.processEvents()
    buttons["Bksp"].click()  # backspace in an empty editor: silent no-op
    assert editor.toPlainText() == ""

    editor.setPlainText("salam")
    buttons["Del"].click()  # caret starts at 0: the first character goes
    assert editor.toPlainText() == "alam"

    editor.setPlainText("salam")
    buttons["Home"].click()
    assert editor.textCursor().position() == 0
    buttons["End"].click()
    assert editor.textCursor().position() == len("salam")
    buttons["\u2190"].click()  # visual left from the end: one step back
    assert editor.textCursor().position() == len("salam") - 1
    buttons["\u2192"].click()  # and visual right: one step forward again
    assert editor.textCursor().position() == len("salam")

    editor.setPlainText("salam")
    selection = QTextCursor(editor.textCursor())
    selection.setPosition(2)
    selection.setPosition(4, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(selection)
    buttons["Bksp"].click()  # backspace over a selection removes it
    assert editor.toPlainText() == "sam"


# ******************************************************************************
def test_keyboardTypesIntoTheActivePyrayaEditor(qapp: QApplication) -> None:
    """PyRaya is a QPlainTextEdit subclass, so the routing finds it the same way."""
    dock = UrduKeyboardDock()
    editor = PyRaya()
    editor.setPlainText("salam")
    editor.moveCursor(QTextCursor.MoveOperation.End)  # the caret starts where the text ends
    editor.show()
    editor.setFocus()
    qapp.processEvents()
    buttons = dock.findChildren(QPushButton)
    buttons[0].click()
    assert editor.toPlainText() == "salam" + buttons[0].accessibleName()


# ******************************************************************************
def test_consecutiveKeysTypeIntoTheActivePyrayaDocument(qapp: QApplication) -> None:
    """Every click lands in the document, never in the roman overlay.

    PyRaya's roman-assist overlay activates on the caret's word and moves
    the focus into its own line edit; the dock must resolve that focus
    back to the editor, suspend the overlay around the edit, and keep the
    consecutive clicks landing in the document.
    """
    host = QMainWindow()
    editor = PyRaya(host)
    host.setCentralWidget(editor)
    dock = UrduKeyboardDock(host)
    host.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)

    editor.setPlainText("سلام")  # an Arabic word the roman overlay will cover
    editor.moveCursor(QTextCursor.MoveOperation.End)
    host.show()
    editor.setFocus()
    qapp.processEvents()

    buttons = dock.findChildren(QPushButton)
    for _ in range(3):
        buttons[0].click()
        qapp.processEvents()
    assert editor.toPlainText() == "سلام" + buttons[0].accessibleName() * 3

    selection = QTextCursor(editor.textCursor())
    selection.setPosition(0)
    selection.setPosition(2, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(selection)
    qapp.processEvents()
    buttons[4].click()
    qapp.processEvents()
    assert editor.toPlainText().startswith(buttons[4].accessibleName())  # replaced
    host.close()


# ******************************************************************************
def test_keyboardTypesIntoTheFindFieldsInPlace(qapp: QApplication) -> None:
    """The find bar's fields take keys in place; the editor behind stays put.

    The fields are children of the editor, so the routing must stop at the
    FindWidget and never reach the editor behind the bar.
    """
    dock = UrduKeyboardDock()
    editor = PyRaya()
    editor.show()
    editor.setPlainText("abc")
    widget = FindWidget(editor)
    widget.openFind()
    qapp.processEvents()
    assert widget.findField.hasFocus()

    keys = dock.findChildren(QPushButton)
    keys[0].click()
    assert widget.findField.text() == keys[0].accessibleName()
    assert editor.toPlainText() == "abc"  # nothing leaked to the editor
    controls = {b.text(): b for b in dock.findChildren(QPushButton)}
    controls["Bksp"].click()  # the control keys act in place as well
    assert widget.findField.text() == ""

    widget.openReplace()
    widget.replaceField.setFocus()
    qapp.processEvents()
    keys[1].click()
    assert widget.replaceField.text() == keys[1].accessibleName()
    assert editor.toPlainText() == "abc"


# ******************************************************************************
def test_noFocusedTargetIsNoOp(qapp: QApplication) -> None:
    """Clicking keys with no editable focus target is a silent no-op."""
    # The suite shares one QApplication, so plant a focus that is not a text
    # widget; the routing must ignore it whatever its previous state was.
    bystander = QWidget()
    bystander.show()
    bystander.setFocus()
    qapp.processEvents()

    dock = UrduKeyboardDock()
    buttons = {b.text(): b for b in dock.findChildren(QPushButton)}
    buttons["Bksp"].click()  # must not raise
