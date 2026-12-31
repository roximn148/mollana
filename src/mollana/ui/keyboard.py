# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The on-screen Urdu keyboard.

:class:`UrduKeyboardPanel` carries the keys and the routing: the character
area is tabbed (the alphabet on one page, the marks and signs on the other)
while the editing keys beside the tabs never move. The character keys are
icon-only: their faces are the generated SVG glyphs of
:func:`mollana.ui.theme.kbdIcon`, uniform on every machine, and the
character a key types lives in its accessible name. Every click types into
whatever widget holds the keyboard focus, so one panel serves the dock in the
main window and the learn-word dialog alike. Characters are inserted into
the focused :class:`QLineEdit` or :class:`QPlainTextEdit` (which covers
``PyRaya``, itself a ``QPlainTextEdit``). The keys take ``NoFocus``, so
clicking them never moves the caret away from the field being edited.

:class:`UrduKeyboardDock` is the panel's home in the main window. A modal
dialog cannot reach the dock, so the dock *lends* the panel to the learn-word
dialog while it is open; there is only ever one panel.
"""

# ******************************************************************************
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from pyraya import PyRaya
from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import QFont, QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QTabWidget,
    QWidget,
)

from mollana.ui.find_widget import FindWidget
from mollana.ui.theme import kbdIcon, swatch

# ******************************************************************************
ALPHABET: list[str] = [
    "\u0622",
    "\u0627",
    "\u0628",
    "\u067e",
    "\u062a",
    "\u0679",
    "\u062b",
    "\u062c",
    "\u0686",
    "\u062d",
    "\u062e",
    "\u062f",
    "\u0688",
    "\u0630",
    "\u0631",
    "\u0691",
    "\u0632",
    "\u0698",
    "\u0633",
    "\u0634",
    "\u0635",
    "\u0636",
    "\u0637",
    "\u0638",
    "\u0639",
    "\u063a",
    "\u0641",
    "\u0642",
    "\u06a9",
    "\u06af",
    "\u0644",
    "\u0645",
    "\u0646",
    "\u06ba",
    "\u0648",
    "\u06c1",
    "\u0629",
    "\u06be",
    "\u0621",
    "\u0626",
    "\u06cc",
    "\u06d2",
]
"""The Urdu alphabet in its one-character glyph order, verbatim from py12."""


# ******************************************************************************
@dataclass(frozen=True)
class ControlKey:
    """One editing key: action, Spaced word, Compact glyph, tooltip."""

    action: str
    label: str
    glyph: str
    description: str


# ******************************************************************************
CONTROLS: list[ControlKey] = [
    ControlKey("delete", "Del", "\u2715", "Delete"),
    ControlKey("backspace", "Bksp", "\u21a4", "Backspace"),
    ControlKey("home", "Home", "\u21e4", "Home"),
    ControlKey("end", "End", "\u21e5", "End"),
    ControlKey("left", "\u2190", "\u2190", "Move left"),
    ControlKey("right", "\u2192", "\u2192", "Move right"),
]
"""The editing keys. The erase control pictures (U+232B, U+2326) ship in no
installed font, so Compact uses the nearest rendering glyphs instead."""


# ******************************************************************************
@dataclass(frozen=True)
class MarkKey:
    """One marks-page key: the codepoint it types, and the name it shows."""

    char: str
    name: str


# ******************************************************************************
MARKS: list[MarkKey] = [
    MarkKey("\u0600", "Number Sign"),
    MarkKey("\u0601", "Sign Sanah"),
    MarkKey("\u0602", "Footnote Marker"),
    MarkKey("\u0603", "Sign Safha"),
    MarkKey("\u0604", "Sign Samvat"),
    MarkKey("\u0610", "Sign Sallallahou Alayhe Wassallam"),
    MarkKey("\u0611", "Sign Alayhe Assallam"),
    MarkKey("\u0612", "Sign Rahmatullah Alayhe"),
    MarkKey("\u0613", "Sign Radi Alllahou Anhu"),
    MarkKey("\u0614", "Sign Takhallus"),
    MarkKey("\u064b", "Fathatan"),
    MarkKey("\u064c", "Dammatan"),
    MarkKey("\u064d", "Kasratan"),
    MarkKey("\u064e", "Zabar"),
    MarkKey("\u064f", "Pesh"),
    MarkKey("\u0650", "Zer"),
    MarkKey("\u0651", "Shadda"),
    MarkKey("\u0652", "Sukun"),
    MarkKey("\u0653", "Maddah Above"),
    MarkKey("\u0654", "Hamza Above"),
    MarkKey("\u0655", "Hamza Below"),
    MarkKey("\u0656", "Subscript Alef"),
    MarkKey("\u0657", "Inverted Damma"),
    MarkKey("\u0658", "Mark Noon Ghunnah"),
    MarkKey("\u0670", "Superscript Alef"),
]
"""The marks and signs in codepoint order (the page arranges them via
MARKS_GROUPS and MARKS_SIGN_ROWS): the numeral and honorific
signs, the harakat with their tanween under their Urdu teaching names, the
Quranic and orthographic marks, and the superscript alef. The keys show
the generated glyph faces (combining marks sit on a tatweel stroke that
reads above or below the line); the names are the hover tooltips."""

MARKS_GROUPS: list[list[str]] = [
    ["\u064e", "\u064f", "\u0650"],
    ["\u064b", "\u064c", "\u064d"],
    ["\u0651", "\u0652", "\u0658"],
    ["\u0653", "\u0670", "\u0656"],
    ["\u0657", "\u0654", "\u0655"],
]
"""The marks page's harakat columns, column 1 rightmost: zabar/pesh/zer,
their tanween, shadda/sukun/ghunna, maddah with the two daggers, and the
two hamzas with the hooked damma. Each group reads top to bottom in its
column."""

MARKS_SIGN_ROWS: list[list[str]] = [
    ["\u0610", "\u0611", "\u0612", "\u0613", "\u0614"],
    ["\u0600", "\u0601", "\u0602", "\u0603", "\u0604"],
]
"""The marks page's sign block, left of the harakat columns: the honorific
signs over the number signs, each row running right to left; the block's
third row stays empty."""

COLUMNS_PER_ROW: int = 14
"""The alphabet page's grid columns: the 42 glyphs fill three rows. The
marks page lays itself out in MARKS_GROUPS' and MARKS_SIGN_ROWS' columns
instead - ten across and three rows deep."""

CONTROL_FONT_SIZE: int = 12
"""The control-key type size, shared by both densities."""


# ******************************************************************************
class Density(Enum):
    """How tightly the keyboard packs its keys."""

    Spaced = "spaced"
    Compact = "compact"


# ******************************************************************************
@dataclass(frozen=True)
class DensityMetrics:
    """The dimensions one density applies, labelled for targeted edits."""

    glyphKey: int
    glyphIcon: int
    controlWidth: int
    controlHeight: int
    gridSpacing: int
    groupGap: int
    margin: int


METRICS: dict[Density, DensityMetrics] = {
    Density.Spaced: DensityMetrics(45, 28, 60, 45, 6, 45, 11),
    Density.Compact: DensityMetrics(34, 21, 48, 34, 0, 8, 2),
}
"""Spaced is the dock's baseline; Compact is the Add Word dialog's."""


# ******************************************************************************
class _ShiftWatch(QObject):
    """The application-level Shift watch, owned by the application.

    A Shift key event goes to the focused widget, never to the keyboard
    panel, so this watcher - which lives as long as the application - sees
    every press and emits :attr:`shiftPressed`. Panels connect to it; the
    connection dies with the panel, so the application's filter list never
    holds a deleted object.
    """

    shiftPressed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Emit on a Shift press (auto-repeat dropped); others pass through."""
        if (
            isinstance(event, QKeyEvent)
            and event.type() is QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Shift
            and not event.isAutoRepeat()
        ):
            self.shiftPressed.emit()
        return super().eventFilter(watched, event)


# ******************************************************************************
class UrduKeyboardPanel(QWidget):
    """The tabbed key pages and their routing into the focused widget.

    Every key types into whatever widget currently holds the keyboard
    focus, so the panel serves every focused field its host shows. The
    character keys carry the RTL ``QLineEdit`` cursor semantics of the
    original py12 implementation: the left and right keys advance or
    retreat the logical cursor, so the caret moves visually leftward and
    rightward. In a :class:`QPlainTextEdit` the keys move the cursor
    visually instead, the way a caret behaves there.
    """

    # **************************************************************************
    def __init__(self, parent: QWidget | None = None) -> None:
        """Lay out the tabbed key pages and the control grid on ``parent``."""
        super().__init__(parent)
        self._density = Density.Spaced
        self._glyphButtons: list[QPushButton] = []
        self._controlButtons: list[QPushButton] = []
        self._contentLayout = QHBoxLayout(self)
        self._contentLayout.addStretch()
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.setTabPosition(QTabWidget.TabPosition.West)
        self._alphabetPage = QWidget()
        self._marksPage = QWidget()
        self._glyphGrid = QGridLayout()
        self._marksGrid = QGridLayout()
        self._controlGrid = QGridLayout()
        self._buildCharacterGrid()
        self._buildMarksGrid()
        self._tabs.addTab(self._alphabetPage, "")
        self._tabs.addTab(self._marksPage, "")
        self._tabs.setTabIcon(0, swatch("primary"))
        self._tabs.setTabIcon(1, swatch("secondary"))
        self._tabs.setTabToolTip(0, "Urdu alphabet")
        self._tabs.setTabToolTip(1, "Marks and signs")
        # Shift key events go to the focused widget, never to this panel, so
        # an application-owned watcher sees the press; the connection dies
        # with the panel and the watcher never dangles.
        app = QApplication.instance()
        if app is not None:
            watch = app.findChild(_ShiftWatch)
            if watch is None:
                watch = _ShiftWatch(app)
            watch.shiftPressed.connect(self._toggleMarksPage)
        self._contentLayout.addWidget(self._tabs)
        self._groupSpacer = QSpacerItem(0, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        self._contentLayout.addItem(self._groupSpacer)
        self._buildControlGrid()
        self._contentLayout.addStretch()
        self._applyMetrics(Density.Spaced)

    # **************************************************************************
    def density(self) -> Density:
        """The density this panel currently uses."""
        return self._density

    # **************************************************************************
    def setDensity(self, density: Density) -> None:
        """Repack the keys for ``density`` in place; no key is rebuilt."""
        if density is self._density:
            return
        self._applyMetrics(density)

    # **************************************************************************
    def _applyMetrics(self, density: Density) -> None:
        """Apply one density's dimensions to the keys and layout."""
        metrics = METRICS[density]
        controlFont = self._keyFont(CONTROL_FONT_SIZE)
        iconSize = QSize(metrics.glyphIcon, metrics.glyphIcon)
        for button in self._glyphButtons:
            button.setFixedSize(metrics.glyphKey, metrics.glyphKey)
            button.setIconSize(iconSize)
        for button, key in zip(self._controlButtons, CONTROLS, strict=True):
            button.setFixedSize(metrics.controlWidth, metrics.controlHeight)
            button.setText(key.label if density is Density.Spaced else key.glyph)
            button.setFont(controlFont)
        for grid in (self._glyphGrid, self._marksGrid, self._controlGrid):
            grid.setSpacing(metrics.gridSpacing)
            grid.setContentsMargins(0, 0, 0, 0)
        self._contentLayout.setContentsMargins(
            metrics.margin, metrics.margin, metrics.margin, metrics.margin
        )
        self._groupSpacer.changeSize(
            metrics.groupGap, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum
        )
        self._contentLayout.invalidate()
        self.updateGeometry()
        self._density = density

    # **************************************************************************
    @staticmethod
    def _keyFont(fontSize: int) -> QFont:
        """The key typeface: Calibri falling back to Arial, in the theme's colours.

        Only the font is set here; the key's colour comes from the palette,
        like every other widget, rather than from a per-button stylesheet.
        """
        font = QFont()
        font.setFamilies(["Calibri", "Arial"])
        font.setPixelSize(fontSize)
        font.setWeight(QFont.Weight.DemiBold)
        return font

    # **************************************************************************
    def _buildCharacterGrid(self) -> None:
        """Add the alphabet grid to the first page; rows run right to left."""
        for index, glyph in enumerate(ALPHABET):
            row = index // COLUMNS_PER_ROW
            col = (COLUMNS_PER_ROW - 1) - (index % COLUMNS_PER_ROW)
            self._glyphGrid.addWidget(self._createButton(glyph), row, col)
        self._alphabetPage.setLayout(self._glyphGrid)

    # **************************************************************************
    def _showAlphabetPage(self) -> None:
        """Revert the tabs to the alphabet: a marks click carries the user home."""
        self._tabs.setCurrentIndex(0)

    # **************************************************************************
    def _buildMarksGrid(self) -> None:
        """Add the marks and signs grid to the second page, RTL like the first.

        The harakat sit in five right-to-left columns, group 1 rightmost;
        the sign block stands to their left, two rows deep with its third
        row empty. Keys are created in codepoint order, so the page's
        children keep the list order even though the placement differs.
        """
        buttons = {
            mark.char: self._createButton(mark.char, description=mark.name) for mark in MARKS
        }
        columns = len(MARKS_GROUPS) + len(MARKS_SIGN_ROWS[0])
        for column, group in enumerate(MARKS_GROUPS):
            col = (columns - 1) - column  # column 1 rightmost
            for row, char in enumerate(group):
                self._marksGrid.addWidget(buttons[char], row, col)
        for offset, row in enumerate(MARKS_SIGN_ROWS):
            for col, char in enumerate(row):
                self._marksGrid.addWidget(buttons[char], offset, (len(row) - 1) - col)
        for button in buttons.values():
            button.clicked.connect(self._showAlphabetPage)
        self._marksPage.setLayout(self._marksGrid)

    # **************************************************************************
    def _toggleMarksPage(self) -> None:
        """Shift flips the tabs: alphabet to marks, marks back to alphabet.

        A marks click is the other way home; the watch drops auto-repeat, so
        a held key flips once instead of on every repeat.
        """
        self._tabs.setCurrentIndex(1 - self._tabs.currentIndex())

    # **************************************************************************
    def _buildControlGrid(self) -> None:
        """Add the editing keys: one button per control pair."""
        for index, key in enumerate(CONTROLS):
            row = index // 2
            col = index % 2
            button = self._createButton(key.label, isChar=False, description=key.description)
            button.clicked.connect(lambda _checked=False, a=key.action: self._performControl(a))
            self._controlGrid.addWidget(button, row, col)
        self._contentLayout.addLayout(self._controlGrid)

    # **************************************************************************
    def _createButton(self, face: str, isChar: bool = True, description: str = "") -> QPushButton:
        """Create one key; the density pass sizes and styles it.

        A character key is icon-only: the generated glyph is its face and
        ``face`` (the character it types) lives in its accessible name. A
        control key carries its label as text.
        """
        button = QPushButton()
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if description:
            button.setToolTip(description)
        if isChar:
            button.setIcon(kbdIcon(face))
            button.setAccessibleName(face)
            button.clicked.connect(lambda _checked=False, char=face: self._insertCharacter(char))
            self._glyphButtons.append(button)
        else:
            button.setText(face)
            self._controlButtons.append(button)
        return button

    # **************************************************************************
    def _insertCharacter(self, char: str) -> None:
        """Insert ``char`` into whatever editable widget holds the focus."""
        widget = QApplication.focusWidget()
        editor = self._pyRayaEditor(widget)
        if editor is not None:
            self._editPyraya(editor, lambda cursor: cursor.insertText(char))
        elif isinstance(widget, QLineEdit):
            widget.insert(char)
        elif isinstance(widget, QPlainTextEdit):
            cursor = widget.textCursor()
            cursor.insertText(char)  # a selection, if any, is replaced
            widget.setTextCursor(cursor)

    # **************************************************************************
    def _performControl(self, action: str) -> None:
        """Apply ``action`` to the focused field or editor."""
        widget = QApplication.focusWidget()
        editor = self._pyRayaEditor(widget)
        if editor is not None:
            self._editPyraya(editor, lambda cursor: self._applyCursorAction(cursor, action))
            return
        if isinstance(widget, QLineEdit):
            if action == "backspace":
                widget.backspace()
            elif action == "delete":
                widget.del_()
            elif action == "left":
                # The logical cursor advances, so the caret moves visually left.
                widget.setCursorPosition(widget.cursorPosition() + 1)
            elif action == "right":
                # And retreats, moving the caret visually right.
                widget.setCursorPosition(widget.cursorPosition() - 1)
            elif action == "home":
                widget.home(False)
            elif action == "end":
                widget.end(False)
        elif isinstance(widget, QPlainTextEdit):
            cursor = widget.textCursor()
            if self._applyCursorAction(cursor, action):
                widget.setTextCursor(cursor)

    # **************************************************************************
    def _pyRayaEditor(self, widget: QWidget | None) -> PyRaya | None:
        """The :class:`PyRaya` that owns ``widget`` in the parent chain.

        PyRaya's roman-assist overlay is a child line edit that takes the
        focus while it edits the caret's word; a key click must reach the
        editor itself, never the overlay's roman strip. A :class:`FindWidget`
        is a child of the editor too, but its find and replace fields are
        edited in place, so the walk stops there rather than reaching the
        editor behind them.
        """
        while widget is not None:
            if isinstance(widget, PyRaya):
                return widget
            if isinstance(widget, FindWidget):
                return None  # the find bar's fields are edited in place
            if widget.isWindow():
                return None  # a dialog's keys never leak to an editor behind it
            widget = widget.parentWidget()
        return None

    # **************************************************************************
    def _editPyraya(self, editor: PyRaya, edit: Callable[[QTextCursor], object]) -> None:
        """Apply ``edit`` to the editor's caret with the overlay suspended.

        Inserting changed or moved the caret, which lets PyRaya reactivate
        its roman-assist overlay and move the focus into the overlay's
        line edit — the very click that made it happen must escape that:
        suspending the assist around the edit leaves the focus alone.
        """
        assist = editor.isAssistEnabled()
        editor.setAssistEnabled(False)
        try:
            cursor = editor.textCursor()
            edit(cursor)
            editor.setTextCursor(cursor)
        finally:
            editor.setAssistEnabled(assist)  # re-enabling shows no overlay

    # **************************************************************************
    @staticmethod
    def _applyCursorAction(cursor: QTextCursor, action: str) -> bool:
        """Apply ``action`` to ``cursor``; whether the action was known.

        The left and right moves track the caret visually, the way a
        caret behaves in a plain-text editor.
        """
        if action == "backspace":
            cursor.deletePreviousChar()  # over a selection: the selection goes
            return True
        if action == "delete":
            cursor.deleteChar()
            return True
        moves = {
            "left": QTextCursor.MoveOperation.Left,
            "right": QTextCursor.MoveOperation.Right,
            "home": QTextCursor.MoveOperation.StartOfLine,
            "end": QTextCursor.MoveOperation.EndOfLine,
        }
        if action in moves:
            cursor.movePosition(moves[action])
            return True
        return False


# ******************************************************************************
class UrduKeyboardDock(QDockWidget):
    """The on-screen Urdu alphabet keyboard docked in the main window.

    The dock owns nothing but placement and toggling; the keys and their
    routing live in :class:`UrduKeyboardPanel`, which the learn-word dialog
    also embeds while the main-window dock is out of reach.
    """

    # **************************************************************************
    def __init__(self, parent: QMainWindow | None = None) -> None:
        """Create the dock on ``parent``; bottom area only, toggle-friendly."""
        super().__init__("Urdu Keyboard", parent)
        self.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
        # The toggleViewAction can only show or hide a dock that is closable.
        # Not floatable: the floating tool window has no focusable target,
        # so telling it apart from the main window keeps the keys working.
        self.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self._panel = UrduKeyboardPanel(self)
        self._placeholder = QWidget(self)
        self.setWidget(self._panel)

    # **************************************************************************
    def detachPanel(self) -> tuple[UrduKeyboardPanel, bool]:
        """Lend the app's keyboard panel to a modal dialog.

        Returns:
            The panel and whether the dock was open, so the dock can be
            restored to its own state when the dialog closes.
        """
        panel = self._panel
        wasVisible = not self.isHidden()
        self.setWidget(self._placeholder)  # empty the slot before the dialog adopts it
        panel.setParent(self)
        panel.hide()
        self.hide()  # an empty dock strip behind a modal serves nobody
        return panel, wasVisible

    # **************************************************************************
    def attachPanel(self, panel: UrduKeyboardPanel, visible: bool) -> None:
        """Take the panel back as the dock's Spaced keyboard, and restore it."""
        panel.setDensity(Density.Spaced)
        panel.setParent(self)
        panel.show()
        self.setWidget(panel)
        self.setVisible(visible)
