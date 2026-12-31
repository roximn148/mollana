# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""Window-level smoke tests: tabs, saving, and reopening a file."""

# ******************************************************************************
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from pyraya import PyRaya
from PySide6.QtCore import QEvent, QMargins, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFontDatabase,
    QIcon,
    QKeySequence,
    QMouseEvent,
    QPixmap,
    QTextCursor,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDockWidget,
    QFrame,
    QMenu,
    QMessageBox,
    QWidget,
)
from romanalfaz.engine import Vocabulary

from mollana.editor.dictionaries import DictionaryStore
from mollana.editor.session import Session
from mollana.infra.settings import EditorStyles, Themes
from mollana.ui.editor_pane import EditorPane
from mollana.ui.explorer import FileExplorer
from mollana.ui.fonts import resolveTypeface
from mollana.ui.goto_dialog import GotoDialog
from mollana.ui.keyboard import Density, UrduKeyboardPanel
from mollana.ui.learn_dialog import LearnWordDialog
from mollana.ui.mainwindow import MainWindow
from mollana.ui.mainwindowui import servicePixmap
from mollana.ui.theme import appLogo, icon, imagesDir


# ******************************************************************************
@dataclass
class StubMain:
    """The subset of ``MainConfig`` the window reads."""

    LogLevel: str = "DEBUG"
    Theme: Themes = Themes.Light
    RecentFiles: list[Path] = field(default_factory=list)
    RecentFolders: list[Path] = field(default_factory=list)
    RecentMaxCount: int = 10
    RecentFoldersMaxCount: int = 10
    AutoSaveInterval: int = 5


# ******************************************************************************
@dataclass
class StubEditor:
    """The subset of ``EditorConfig`` the window reads."""

    FontFamily: str = ""
    FontSize: float = 0.0
    LineNumbers: bool = True
    AutoEnveloping: bool = True
    WordWrap: bool = True
    Whitespace: bool = False
    RegionWash: bool = True
    AssistMode: bool = True
    Style: EditorStyles = EditorStyles.Plain


# ******************************************************************************
@dataclass
class StubKeyboard:
    """The subset of ``KeyboardConfig`` the window reads."""

    LearnDlgKbdAlwaysOn: bool = True


# ******************************************************************************
@dataclass
class StubSettings:
    """Stand-in for ``RSettings`` so tests never touch the user's preferences."""

    Main: StubMain = field(default_factory=StubMain)
    Editor: StubEditor = field(default_factory=StubEditor)
    Keyboard: StubKeyboard = field(default_factory=StubKeyboard)
    saved: bool = False

    def save(self) -> None:
        self.saved = True


# ******************************************************************************
def _window(tmp_path: Path, settings: StubSettings | None = None) -> MainWindow:
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()
    return MainWindow(Session(), store, settings if settings is not None else StubSettings())


# ******************************************************************************
def test_newDocumentOpensOneTab(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)
    window.onNew()
    assert window.ui.tbwEditors.count() == 1
    assert window.session.active is not None
    # The app name is not part of the widget title: the platform QPA plugin
    # appends the application display name to the native caption itself.
    assert window.windowTitle() == "Untitled"
    window.close()


# ******************************************************************************
def test_eachDocumentGetsItsOwnEditor(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)
    window.onNew()
    window.onNew()
    assert window.ui.tbwEditors.count() == 2
    assert len(window.session.documents) == 2
    assert len(window.ui.tbwEditors.editors()) == 2
    window.close()


# ******************************************************************************
def test_newDocumentsFollowTheWordWrapAction(qapp: QApplication, tmp_path: Path) -> None:
    """Every newly opened editor starts with the application-wide wrap state."""
    window = _window(tmp_path)
    window.ui.actionWordWrap.setChecked(False)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert not first.isLineWrapEnabled()
    # The open/close cycle must not reset the state: the next document follows it too.
    window.onTabCloseRequested(0)
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert second is not None
    assert not second.isLineWrapEnabled()
    window.close()


# ******************************************************************************
def test_wordWrapToggleReachesEveryOpenDocument(qapp: QApplication, tmp_path: Path) -> None:
    """Toggling the action wraps or unwraps every open editor, not just the active one."""
    window = _window(tmp_path)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert second is not None

    window.ui.actionWordWrap.setChecked(False)
    assert not first.isLineWrapEnabled()
    assert not second.isLineWrapEnabled()
    assert window.settings.Editor.WordWrap is False
    assert window.settings.saved  # the choice was persisted

    window.ui.actionWordWrap.setChecked(True)
    assert first.isLineWrapEnabled()
    assert second.isLineWrapEnabled()
    window.close()


# ******************************************************************************
def test_wordWrapSeedsFromPreferences(qapp: QApplication, tmp_path: Path) -> None:
    """The persisted state seeds the action at startup, and new documents follow it."""
    settings = StubSettings(Editor=StubEditor(WordWrap=False))
    window = _window(tmp_path, settings)
    assert not window.ui.actionWordWrap.isChecked()
    assert not settings.saved  # the startup seed must not rewrite the file
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert not editor.isLineWrapEnabled()
    window.close()


# ******************************************************************************
def test_whitespaceTogglePersistsItsSetting(qapp: QApplication, tmp_path: Path) -> None:
    """The whitespace toggle remembers its state like its view-toggle siblings."""
    settings = StubSettings()
    window = _window(tmp_path, settings)
    assert not window.ui.actionWhitespace.isChecked()  # off until asked

    window.ui.actionWhitespace.setChecked(True)
    assert window.settings.Editor.Whitespace is True
    assert window.settings.saved  # the choice was persisted
    window.close()


# ******************************************************************************
def test_whitespaceSeedsFromPreferences(qapp: QApplication, tmp_path: Path) -> None:
    """The persisted state seeds the action at startup, without rewriting the file."""
    settings = StubSettings(Editor=StubEditor(Whitespace=True))
    window = _window(tmp_path, settings)
    assert window.ui.actionWhitespace.isChecked()
    assert not settings.saved  # the startup seed must not rewrite the file
    window.close()


# ******************************************************************************
def test_assistModeTogglePersistsItsSetting(qapp: QApplication, tmp_path: Path) -> None:
    """The assist-mode toggle remembers its state like its sibling toggles."""
    settings = StubSettings()
    window = _window(tmp_path, settings)
    assert window.ui.actionAssistMode.isChecked()  # on until asked

    window.ui.actionAssistMode.setChecked(False)
    assert window.settings.Editor.AssistMode is False
    assert window.settings.saved  # the choice was persisted

    window.ui.actionAssistMode.setChecked(True)
    assert window.settings.Editor.AssistMode is True
    window.close()


# ******************************************************************************
def test_assistModeSeedsFromPreferences(qapp: QApplication, tmp_path: Path) -> None:
    """The persisted state seeds the action at startup, without rewriting the file."""
    settings = StubSettings(Editor=StubEditor(AssistMode=False))
    window = _window(tmp_path, settings)
    assert not window.ui.actionAssistMode.isChecked()
    assert not settings.saved  # the startup seed must not rewrite the file
    window.close()


# ******************************************************************************
def test_newDocumentInheritsTheAssistToggle(qapp: QApplication, tmp_path: Path) -> None:
    """Documents opened after the toggle follow the persisted choice."""
    settings = StubSettings(Editor=StubEditor(AssistMode=False))
    window = _window(tmp_path, settings)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert not editor.isAssistEnabled()
    window.close()


# ******************************************************************************
def test_autosaveTimerStaysStoppedAtZeroInterval(qapp: QApplication, tmp_path: Path) -> None:
    """An autosave interval of 0 turns the feature off: the timer never starts."""
    settings = StubSettings(Main=StubMain(AutoSaveInterval=0))
    window = _window(tmp_path, settings)
    assert not window.autoSaveTimer.isActive()
    window.close()


# ******************************************************************************
def test_whitespaceToggleReachesEveryOpenDocument(qapp: QApplication, tmp_path: Path) -> None:
    """Toggling the action shows or hides whitespace marks in every open
    editor, not just the active one, and remembers the choice."""
    window = _window(tmp_path)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert second is not None

    window.ui.actionWhitespace.setChecked(True)
    assert first.isShowWhitespace()
    assert second.isShowWhitespace()
    assert window.settings.Editor.Whitespace is True
    assert window.settings.saved  # the choice was persisted

    window.ui.actionWhitespace.setChecked(False)
    assert not first.isShowWhitespace()
    assert not second.isShowWhitespace()
    window.close()


# ******************************************************************************
def test_newDocumentInheritsTheWhitespaceToggle(qapp: QApplication, tmp_path: Path) -> None:
    """Documents opened after the toggle follow the persisted choice."""
    settings = StubSettings(Editor=StubEditor(Whitespace=False))
    window = _window(tmp_path, settings)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert not editor.isShowWhitespace()
    window.close()


# ******************************************************************************
def test_regionHighlightToggleReachesEveryOpenDocument(qapp: QApplication, tmp_path: Path) -> None:
    """Toggling the action shows or hides the region highlight in every open
    editor, not just the active one, and remembers the choice."""
    window = _window(tmp_path)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert second is not None

    window.ui.actionRegionHighlight.setChecked(False)
    assert not first.isRegionWashEnabled()
    assert not second.isRegionWashEnabled()
    assert window.settings.Editor.RegionWash is False
    assert window.settings.saved  # the choice was persisted

    window.ui.actionRegionHighlight.setChecked(True)
    assert first.isRegionWashEnabled()
    assert second.isRegionWashEnabled()
    window.close()


# ******************************************************************************
def test_regionHighlightSeedsFromPreferences(qapp: QApplication, tmp_path: Path) -> None:
    """The persisted state seeds the action at startup, and new documents follow it."""
    settings = StubSettings(Editor=StubEditor(RegionWash=False))
    window = _window(tmp_path, settings)
    assert not window.ui.actionRegionHighlight.isChecked()
    assert not settings.saved  # the startup seed must not rewrite the file
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert not editor.isRegionWashEnabled()
    window.close()


# ******************************************************************************
def test_openPathSavesThroughTheDocument(qapp: QApplication, tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("سلام", encoding="utf-8")

    window = _window(tmp_path)
    document = window.openPath(source)
    assert document is not None
    assert document.path == source

    window.ui.tbwEditors.activeEditor().setPlainText("سلام دنیا")
    assert window.saveDocument(document) is True
    assert source.read_text(encoding="utf-8") == "سلام دنیا"
    window.close()


# ******************************************************************************
def test_editingAfterSaveMarksTheDocumentDirtyAgain(qapp: QApplication, tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("a", encoding="utf-8")

    window = _window(tmp_path)
    document = window.openPath(source)
    assert document is not None
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None

    editor.insertPlainText("b")
    assert document.dirty
    assert window.saveDocument(document) is True
    assert not document.dirty

    # Regression: the save must re-arm the widget's modified flag, or the
    # next edit emits no modificationChanged and the document stays clean.
    editor.insertPlainText("c")
    assert document.dirty
    assert window.session.dirtyDocuments == [document]

    document.dirty = False  # close clean, without a save prompt
    window.close()


# ******************************************************************************
def test_openingTheSamePathReusesItsTab(qapp: QApplication, tmp_path: Path) -> None:
    source = tmp_path / "note.txt"
    source.write_text("x", encoding="utf-8")

    window = _window(tmp_path)
    window.openPath(source)
    window.openPath(source)
    assert window.ui.tbwEditors.count() == 1
    window.close()


# ******************************************************************************
def test_closingATabRemovesItFromTheSession(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)
    window.onNew()
    document = window.session.active
    assert document is not None

    window.onTabCloseRequested(0)
    assert window.ui.tbwEditors.count() == 0
    assert window.session.find(document.id) is None
    window.close()


# ******************************************************************************
EXPECTED_ACTIONS: dict[str, tuple[str, str, bool, bool]] = {
    "actionNew": ("&New", "Ctrl+N", False, False),
    "actionOpen": ("&Open", "Ctrl+O", False, False),
    "actionOpenFolder": ("Open F&older", "Ctrl+Shift+O", False, False),
    "actionCloseFolder": ("Close F&older", "", False, False),
    "actionSave": ("&Save", "Ctrl+S", False, False),
    "actionSaveAs": ("Save &As", "Ctrl+Shift+S", False, False),
    "actionPreferences": ("&Preferences", "Ctrl+,", False, False),
    "actionQuit": ("&Quit", "Ctrl+Q", False, False),
    "actionUndo": ("&Undo", "Ctrl+Z", False, False),
    "actionRedo": ("&Redo", "Ctrl+Shift+Z", False, False),
    "actionCut": ("Cu&t", "Ctrl+X", False, False),
    "actionCopy": ("&Copy", "Ctrl+C", False, False),
    "actionPaste": ("&Paste", "Ctrl+V", False, False),
    "actionSelectAll": ("Select &All", "Ctrl+A", False, False),
    "actionFind": ("&Find", "Ctrl+F", False, False),
    "actionFindNext": ("Find &Next", "F3", False, False),
    "actionFindPrev": ("Find &Previous", "Shift+F3", False, False),
    "actionReplace": ("Re&place", "Ctrl+H", False, False),
    "actionGoto": ("&Goto Line/Character", "Ctrl+G", False, False),
    "actionNextError": ("Next Error", "F4", False, False),
    "actionPreviousError": ("Previous Error", "Shift+F4", False, False),
    "actionWordWrap": ("Word &Wrap", "", True, True),
    "actionSpellChecker": ("&Spell Checker", "F5", True, True),
    "actionAssistMode": ("&Assist Mode", "F6", True, True),
    "actionLineNumbers": ("Line &Numbers", "", True, True),
    "actionWhitespace": ("&Whitespace", "", True, False),
    "actionRegionHighlight": ("Region &Highlight", "", True, True),
    "actionAutoEnveloping": ("Auto &Enveloping", "", True, True),
    "actionProofread": ("&Proofread", "", False, False),
    "actionAbout": ("&About", "F1", False, False),
    "actionUrduKeyboard": ("Urdu Keyboard", "F2", True, False),
}

EXPECTED_TOOLTIPS: dict[str, str] = {
    "actionNew": "New [Ctrl+N]\nCreate a new document",
    "actionOpen": "Open [Ctrl+O]\nOpen a text file",
    "actionOpenFolder": "Open Folder [Ctrl+Shift+O]\nOpen a folder and restore what was open in it",
    "actionCloseFolder": "Close Folder\nClose the folder and keep its session for next time",
    "actionSave": "Save [Ctrl+S]\nSave the active document",
    "actionSaveAs": "Save As [Ctrl+Shift+S]\nSave the active document under another path",
    "actionPreferences": "Preferences [Ctrl+,]\nChange the application's settings",
    "actionQuit": "Quit [Ctrl+Q]\nQuit Mollana",
    "actionUndo": "Undo [Ctrl+Z]\nUndo last edit",
    "actionRedo": "Redo [Ctrl+Shift+Z]\nRedo last undone edit",
    "actionCut": "Cut [Ctrl+X]\nCut selection to clipboard",
    "actionCopy": "Copy [Ctrl+C]\nCopy selection to clipboard",
    "actionPaste": "Paste [Ctrl+V]\nPaste clipboard into document",
    "actionSelectAll": "Select All [Ctrl+A]\nSelect whole document",
    "actionFind": "Find [Ctrl+F]\nFind text in the document",
    "actionFindNext": "Find Next [F3]\nFind the next match",
    "actionFindPrev": "Find Previous [Shift+F3]\nFind the previous match",
    "actionReplace": "Replace [Ctrl+H]\nFind and replace text in the document",
    "actionGoto": "Goto Line/Character [Ctrl+G]\nMove the caret to a line, column, or both",
    "actionNextError": "Next Error [F4]\nMove the caret to the next spell-check error",
    "actionPreviousError": (
        "Previous Error [Shift+F4]\nMove the caret to the previous spell-check error"
    ),
    "actionWordWrap": "Word Wrap\nWrap long lines at window edge",
    "actionSpellChecker": "Spell Checker [F5]\nShow/Hide spell checker feedback",
    "actionAssistMode": "Assist Mode [F6]\nEnable/Disable real-time roman substitution",
    "actionLineNumbers": "Line Numbers\nShow/Hide line-numbers",
    "actionWhitespace": "Whitespace\nShow/Hide whitespace marks",
    "actionRegionHighlight": "Region Highlight\nShow/Hide the region highlight",
    "actionAutoEnveloping": "Auto Enveloping\nEnable/Disable selection enveloping by character",
    "actionProofread": "Proofread\nShow proofreading dialog box",
    "actionAbout": "About [F1]\nShow Mollana's about dialog box",
    "actionFileExplorer": "File Explorer [F8]\nShow/Hide file explorer",
    "actionUrduKeyboard": "Urdu Keyboard [F2]\nShow/Hide on-screen keyboard",
}

ICON_NAMES: dict[str, str] = {
    "actionNew": "new-file",
    "actionOpen": "open-file",
    "actionOpenFolder": "open-folder",
    "actionCloseFolder": "close-tab",
    "actionSave": "save-file",
    "actionSaveAs": "save-file-as",
    "actionPreferences": "preferences",
    "actionQuit": "quit",
    "actionUndo": "undo",
    "actionRedo": "redo",
    "actionCut": "cut",
    "actionCopy": "copy",
    "actionPaste": "paste",
    "actionSelectAll": "select-all",
    "actionFind": "find",
    "actionFindNext": "find-next",
    "actionFindPrev": "find-prev",
    "actionReplace": "replace",
    "actionGoto": "goto",
    "actionNextError": "next-error",
    "actionPreviousError": "previous-error",
    "actionFileExplorer": "file-tree",
    "actionUrduKeyboard": "keyboard",
    "actionWordWrap": "word-wrap",
    "actionSpellChecker": "spell-check",
    "actionAssistMode": "assist",
    "actionLineNumbers": "line-numbers",
    "actionWhitespace": "whitespace",
    "actionRegionHighlight": "region-highlight",
    "actionAutoEnveloping": "enveloping",
    "actionProofread": "proofread",
    "actionAbout": "about",
}


# ******************************************************************************
def test_windowBuildsWithoutGeneratedUiModules() -> None:
    """The window must build without uic or rcc output."""
    script = """
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class BlockGeneratedModules:
    def find_spec(self, name, path=None, target=None):
        if name in {"mollana.ui.mainwindow_ui", "mollana.ui.mollana_rc"}:
            raise ImportError(f"generated module imported: {name}")
        return None


sys.meta_path.insert(0, BlockGeneratedModules())

from PySide6.QtWidgets import QApplication
from mollana.editor.dictionaries import DictionaryStore
from mollana.editor.folder import MANIFEST_DIRNAME, MANIFEST_FILENAME
from mollana.editor.session import Session
from mollana.infra.settings import EditorStyles, Themes
from mollana.ui.mainwindow import MainWindow


class StubMain:
    LogLevel = "DEBUG"
    Theme = Themes.Light
    RecentFiles = []
    RecentFolders = []
    RecentMaxCount = 10
    RecentFoldersMaxCount = 10
    AutoSaveInterval = 5


class StubEditor:
    FontFamily = ""
    FontSize = 0.0
    LineNumbers = True
    AutoEnveloping = True
    WordWrap = True
    Whitespace = False
    RegionWash = True
    AssistMode = True
    Style = EditorStyles.Plain


class StubSettings:
    Main = StubMain()
    Editor = StubEditor()

    def save(self):
        pass


app = QApplication([])
store = DictionaryStore(Path(tempfile.mkdtemp()) / "dictionaries")
store.ensureDefault()
window = MainWindow(Session(), store, StubSettings())
assert window.ui.actionNew.shortcut().toString() == "Ctrl+N"
print("ok")
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


# ******************************************************************************
def test_windowLayoutUsesEditorCentreAndExplorerDock(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)

    assert window.width() == 1024
    assert window.height() == 720
    assert window.minimumWidth() == 480
    assert window.minimumHeight() == 320
    assert window.iconSize().width() == 24
    assert window.iconSize().height() == 24
    assert not window.windowIcon().isNull()

    assert isinstance(window.centralWidget(), EditorPane)
    assert window.centralWidget() is window.ui.tbwEditors
    assert window.ui.tbwEditors.objectName() == "tbwEditors"

    dock = window.ui.dockExplorer
    assert isinstance(dock, QDockWidget)
    assert dock.objectName() == "dockExplorer"
    assert dock.windowTitle() == "Explorer"
    assert dock.widget() is window.ui.trvExplorer
    assert isinstance(window.ui.trvExplorer, FileExplorer)
    assert window.ui.trvExplorer.objectName() == "trvExplorer"
    assert window.dockWidgetArea(dock) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert dock.allowedAreas() == (
        Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
    )
    assert not dock.isFloating()
    assert dock.features() & QDockWidget.DockWidgetFeature.DockWidgetMovable
    assert dock.features() & QDockWidget.DockWidgetFeature.DockWidgetFloatable
    assert dock.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable

    assert window.ui.menuBar.objectName() == "menuBar"
    assert window.ui.mainToolBar.objectName() == "mainToolBar"
    assert window.ui.editToolBar.objectName() == "editToolBar"
    assert window.ui.viewToolBar.objectName() == "viewToolBar"
    assert window.ui.formatToolBar.objectName() == "formatToolBar"
    assert window.ui.statusBar.objectName() == "statusBar"
    assert window.menuBar() is window.ui.menuBar
    assert window.statusBar() is window.ui.statusBar
    window.close()


# ******************************************************************************
def test_actionsKeepTheirContract(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)

    for name, (text, shortcut, checkable, checked) in EXPECTED_ACTIONS.items():
        action = getattr(window.ui, name)
        assert action.objectName() == name
        assert action.text() == text
        assert action.shortcut() == QKeySequence(shortcut)
        assert action.isCheckable() is checkable
        assert action.isChecked() is checked

    for name, tooltip in EXPECTED_TOOLTIPS.items():
        assert getattr(window.ui, name).toolTip() == tooltip
    window.close()


# ******************************************************************************
def test_tooltipsFollowTheSharedTwoLineFormat(qapp: QApplication, tmp_path: Path) -> None:
    """Every action's tooltip: name and shortcut on the first line, description below.

    The heading is the action's text with its mnemonic stripped, plus the
    shortcut in square brackets when one is set; the second line is never
    empty. Catches a leaked ``&``, a missing bracket, or a one-line tooltip.
    """
    window = _window(tmp_path)
    for name in sorted({*EXPECTED_ACTIONS, "actionFileExplorer"}):
        action = getattr(window.ui, name)
        lines = action.toolTip().split("\n")
        assert len(lines) == 2, name
        heading = action.text().replace("&", "")
        shortcut = action.shortcut()
        if not shortcut.isEmpty():
            heading = f"{heading} [{shortcut.toString()}]"
        assert lines[0] == heading, name
        assert lines[1], name
    window.close()


# ******************************************************************************
def _menuEntries(menu: QMenu) -> list[str]:
    """Return object names, texts for unnamed actions, and ``-`` separators."""
    entries: list[str] = []
    for action in menu.actions():
        if action.isSeparator():
            entries.append("-")
        elif action.objectName():
            entries.append(action.objectName())
        else:
            entries.append(action.text())
    return entries


# ******************************************************************************
def _iconPixels(source: QIcon) -> bytes:
    """Return the rendered pixels of an icon so two icons can be compared.

    The ``QImage`` is bound first: PySide6's ``constBits()`` keeps viewing
    the buffer after the temporary image is collected, and ``bytes()`` on
    that view would read freed heap memory — whose first block bytes hold
    allocator bookkeeping — so one-expression chains compare garbage.
    """
    image = source.pixmap(24, 24).toImage()
    return bytes(image.constBits())


# ******************************************************************************
def _pixmapPixels(pixmap: QPixmap) -> bytes:
    """Return a pixmap's pixels so two pixmaps can be compared.

    The ``QImage`` is bound first; see :func:`_iconPixels`.
    """
    image = pixmap.toImage()
    return bytes(image.constBits())


# ******************************************************************************
def _meanAlpha(pixmap: QPixmap) -> float:
    """Return the average opacity of a pixmap, over every pixel."""
    image = pixmap.toImage()
    total = 0.0
    for y in range(image.height()):
        for x in range(image.width()):
            total += image.pixelColor(x, y).alphaF()
    return total / (image.width() * image.height())


# ******************************************************************************
def _click(widget: QWidget) -> None:
    """Press the left mouse button on ``widget`` at its centre."""
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        widget.rect().center(),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mousePressEvent(event)


# ******************************************************************************
def _meanLuminance(pixmap: QPixmap, background: str) -> float:
    """Return a pixmap's average luminance, composited on ``background``."""
    image = pixmap.toImage()
    bg = QColor(background)
    total = 0.0
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            alpha = color.alphaF()
            red = color.redF() * alpha + bg.redF() * (1 - alpha)
            green = color.greenF() * alpha + bg.greenF() * (1 - alpha)
            blue = color.blueF() * alpha + bg.blueF() * (1 - alpha)
            total += 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return total / (image.width() * image.height())


# ******************************************************************************
def test_menusAndToolbarKeepTheirContract(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)

    assert window.ui.menuFile.title() == "&File"
    assert window.ui.menuEdit.title() == "&Edit"
    assert window.ui.menuView.title() == "&View"
    assert window.ui.menuFormat.title() == "F&ormat"
    assert window.ui.menuHelp.title() == "&Help"
    assert [action.text() for action in window.ui.menuBar.actions()] == [
        "&File",
        "&Edit",
        "&View",
        "F&ormat",
        "&Help",
    ]

    assert _menuEntries(window.ui.menuFile) == [
        "actionNew",
        "actionOpen",
        "Recent Files",
        "-",
        "actionOpenFolder",
        "actionCloseFolder",
        "Recent Folders",
        "-",
        "actionSave",
        "actionSaveAs",
        "-",
        "actionPreferences",
        "actionQuit",
    ]
    assert _menuEntries(window.ui.menuEdit) == [
        "actionUndo",
        "actionRedo",
        "-",
        "actionCut",
        "actionCopy",
        "actionPaste",
        "-",
        "actionSelectAll",
        "-",
        "actionFind",
        "actionFindNext",
        "actionFindPrev",
        "actionReplace",
        "-",
        "actionGoto",
        "-",
        "actionNextError",
        "actionPreviousError",
    ]
    assert _menuEntries(window.ui.menuView) == [
        "actionFileExplorer",
        "actionUrduKeyboard",
        "-",
        "actionLineNumbers",
        "actionWhitespace",
        "actionRegionHighlight",
        "actionWordWrap",
    ]
    assert _menuEntries(window.ui.menuFormat) == [
        "actionSpellChecker",
        "actionAssistMode",
        "actionAutoEnveloping",
        "actionProofread",
    ]
    assert _menuEntries(window.ui.menuHelp) == ["actionAbout"]
    assert window.ui.menuFile.actions()[-1] is window.ui.actionQuit

    assert window.ui.mainToolBar.actions() == [
        window.ui.actionNew,
        window.ui.actionOpen,
        window.ui.actionSave,
    ]
    assert window.ui.mainToolBar.windowTitle() == "Standard"
    assert [a.objectName() or "-" for a in window.ui.editToolBar.actions()] == [
        "actionUndo",
        "actionRedo",
        "-",
        "actionCut",
        "actionCopy",
        "actionPaste",
        "-",
        "actionSelectAll",
    ]
    assert window.ui.editToolBar.windowTitle() == "Edit"
    assert window.ui.viewToolBar.windowTitle() == "View"
    assert [a.objectName() for a in window.ui.viewToolBar.actions()] == [
        "actionLineNumbers",
        "actionWhitespace",
        "actionRegionHighlight",
        "actionWordWrap",
    ]
    assert window.ui.formatToolBar.windowTitle() == "Format"
    assert [a.objectName() for a in window.ui.formatToolBar.actions()] == [
        "actionSpellChecker",
        "actionAssistMode",
        "actionAutoEnveloping",
        "actionProofread",
    ]

    for toolbar in (
        window.ui.mainToolBar,
        window.ui.editToolBar,
        window.ui.viewToolBar,
        window.ui.formatToolBar,
    ):
        assert window.toolBarArea(toolbar) == Qt.ToolBarArea.TopToolBarArea
        assert not toolbar.isMovable()
        assert toolbar.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
    window.close()


# ******************************************************************************
def test_menusKeepTheirItemsTwoPixelsFromTheFrame(qapp: QApplication, tmp_path: Path) -> None:
    """Every menu insets its items from the frame: Fusion draws the 1px border
    on the widget's outermost rows, so a margin of 3 leaves a 2px visible gap
    and no item touches the border."""
    window = _window(tmp_path)
    for menu in (
        window.ui.menuFile,
        window.ui.menuEdit,
        window.ui.menuView,
        window.ui.menuFormat,
        window.ui.menuHelp,
        window.recentMenu,
        window.recentFoldersMenu,
    ):
        assert menu.contentsMargins() == QMargins(0, 3, 0, 3)
    window.close()


# ******************************************************************************
def test_viewMenuTogglesTheExplorerDock(qapp: QApplication, tmp_path: Path) -> None:
    """The explorer dock starts hidden; F8 and the View action bring it up and back."""
    window = _window(tmp_path)
    action = window.ui.actionFileExplorer
    dock = window.ui.dockExplorer

    assert action.objectName() == "actionFileExplorer"
    assert action.text() == "File Explorer"
    assert action.shortcut() == QKeySequence("F8")
    assert action.isCheckable()
    assert not action.isChecked()
    assert not dock.isVisible()  # hidden until the View action calls for it
    window.show()
    qapp.processEvents()
    assert not dock.isVisible()  # still hidden now that the window is up

    QTest.keyClick(window, Qt.Key.Key_F8)
    qapp.processEvents()
    assert dock.isVisible()
    assert action.isChecked()
    assert window.dockWidgetArea(dock) == Qt.DockWidgetArea.LeftDockWidgetArea

    QTest.keyClick(window, Qt.Key.Key_F8)
    qapp.processEvents()
    assert not dock.isVisible()
    assert not action.isChecked()
    window.close()


# ******************************************************************************
def test_viewMenuTogglesTheUrduKeyboardDock(qapp: QApplication, tmp_path: Path) -> None:
    """The Urdu Keyboard dock starts hidden; the View action and F2 bring it up."""
    window = _window(tmp_path)
    action = window.ui.actionUrduKeyboard
    dock = window.ui.dockKeyboard

    assert action.objectName() == "actionUrduKeyboard"
    assert action.text() == "Urdu Keyboard"
    assert action.shortcut() == QKeySequence("F2")
    assert action.isCheckable()
    assert not action.isChecked()
    assert not dock.isVisible()  # hidden until the View action calls for it
    window.show()
    qapp.processEvents()
    assert not dock.isVisible()  # still hidden now that the window is up

    action.trigger()
    qapp.processEvents()
    assert dock.isVisible()
    assert action.isChecked()
    assert window.dockWidgetArea(dock) == Qt.DockWidgetArea.BottomDockWidgetArea
    assert dock.windowTitle() == "Urdu Keyboard"
    assert dock.features() & QDockWidget.DockWidgetFeature.DockWidgetMovable

    action.trigger()
    qapp.processEvents()
    assert not dock.isVisible()
    window.close()


# ******************************************************************************
def test_iconsLoadFromTheImageFolder(qapp: QApplication, tmp_path: Path) -> None:
    assert not icon("new-file").isNull()

    window = _window(tmp_path)
    assert _iconPixels(window.windowIcon()) == _iconPixels(appLogo())
    for name, iconName in ICON_NAMES.items():
        action = getattr(window.ui, name)
        assert not action.icon().isNull()
        assert _iconPixels(action.icon()) == _iconPixels(icon(iconName))
    # The recent-files submenu carries its icon on its menu action.
    recent = window.recentMenu.menuAction()
    assert not recent.icon().isNull()
    assert _iconPixels(recent.icon()) == _iconPixels(icon("recent-files"))
    # The empty-state placeholder is not a file, so it carries no icon.
    empty = window.recentMenu.actions()[0]
    assert empty.text() == "No recent files"
    assert empty.icon().isNull()
    # Recent file entries carry the simple file icon; Clear Recent the clear icon.
    source = tmp_path / "recent.txt"
    source.write_text("x", encoding="utf-8")
    window.openPath(source)
    fileIcon = icon("document")
    clearIcon = icon("clear-recent")
    assert not fileIcon.isNull()
    assert not clearIcon.isNull()
    for action in window.recentMenu.actions():
        if action.isSeparator():
            continue
        if action.text() == str(source):
            assert not action.icon().isNull()
            assert _iconPixels(action.icon()) == _iconPixels(fileIcon)
        elif action.text() == "Clear Recent":
            assert not action.icon().isNull()
            assert _iconPixels(action.icon()) == _iconPixels(clearIcon)
    # The changelog claims every menu entry shows an icon: hold it.
    menus = (
        window.ui.menuFile,
        window.ui.menuEdit,
        window.ui.menuView,
        window.ui.menuFormat,
        window.ui.menuHelp,
    )
    for menu in menus:
        for action in menu.actions():
            if not action.isSeparator():
                assert not action.icon().isNull(), action.text()
    # No two actions may be pointed at the same icon.
    pixels = [_iconPixels(getattr(window.ui, name).icon()) for name in ICON_NAMES]
    pixels.append(_iconPixels(fileIcon))
    pixels.append(_iconPixels(clearIcon))
    assert len(set(pixels)) == len(pixels)
    window.close()


# ******************************************************************************
def test_aboutBoxCreditsTheIconSets(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The about box credits every icon set and glyph font the app draws from."""
    window = _window(tmp_path)
    captured: list[str] = []

    def fakeAbout(parent: object, title: str, text: str) -> None:
        captured.append(text)

    monkeypatch.setattr(QMessageBox, "about", staticmethod(fakeAbout))
    window.onAbout()
    fluentLink = (
        '<a href="https://github.com/microsoft/fluentui-system-icons">Fluent UI System Icons</a>'
    )
    mdiLink = '<a href="https://pictogrammers.com/library/mdi/">Material Design Icons</a>'
    notoLink = (
        '<a href="https://fonts.google.com/noto/specimen/Noto+Naskh+Arabic">Noto Naskh Arabic</a>'
    )
    credits = (
        '<a href="https://phosphoricons.com">Phosphor Icons</a>',
        '<a href="https://energyicons.com">Energy Icons</a>',
        fluentLink,
        mdiLink,
        notoLink,
    )
    assert all(any(credit in text for text in captured) for credit in credits)
    assert all("Oxygen" not in text for text in captured)
    window.close()


# ******************************************************************************
def test_startupLoadsTheActiveDictionary(qapp: QApplication, tmp_path: Path) -> None:
    """The active dictionary on disk reaches PyRaya's shared vocabulary."""
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()
    store.write("default", {"کتابچہ": 5})

    window = MainWindow(Session(), store, StubSettings())
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    dictionary = editor.localDictionary()
    assert dictionary.counter["کتابچہ"] == 5
    assert "کتابچہ" in dictionary.completed
    window.close()


# ******************************************************************************
def test_startupLoadsTheActiveDictionaryInOneSwap(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stored dictionary is installed in one swap, not one word at a time."""
    words = {
        "کتاب": 1,
        "کتابچہ": 2,
        "دفتر": 3,
        "میز": 4,
        "قلم": 5,
        "دوست": 6,
        "شہر": 7,
        "گھر": 8,
        "اتوار": 9,
        "احمق": 10,
        "استقامت": 11,
        "معزز": 12,
    }
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()
    store.write("default", words)
    document = tmp_path / "doc.txt"
    document.write_text("کتاب", encoding="utf-8")

    swaps: list[Vocabulary] = []
    original = PyRaya.setLocalDictionary

    def spy(self: PyRaya, vocabulary: Vocabulary) -> None:
        swaps.append(vocabulary)
        original(self, vocabulary)

    monkeypatch.setattr(PyRaya, "setLocalDictionary", spy)

    window = MainWindow(Session(), store, StubSettings())
    window.openPath(document)

    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert editor.localDictionary().counter["کتابچہ"] == 2
    assert len(swaps) == 1  # the whole stored list travels in one install
    assert set(swaps[0].counter) == set(words)
    window.close()


# ******************************************************************************
def test_closingKeepsEarlierWordsAndAddsNew(qapp: QApplication, tmp_path: Path) -> None:
    """A word learned now must not wipe the dictionary saved earlier."""
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()
    store.write("default", {"دفتر": 4})

    window = MainWindow(Session(), store, StubSettings())
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.localDictionary().add("میز", isCompleted=True)
    window.close()

    words = store.read("default")
    assert words["دفتر"] == 4
    assert words["میز"] == 1


# ******************************************************************************
def test_closeMergesWordsSavedByAnotherInstance(qapp: QApplication, tmp_path: Path) -> None:
    """Saving merges with the disk instead of replacing another instance's words."""
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()

    window = MainWindow(Session(), store, StubSettings())
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.localDictionary().add("اندر", isCompleted=True)
    store.write("default", {"باہر": 2})  # another instance saves after our start
    window.close()

    words = store.read("default")
    assert words["باہر"] == 2
    assert words["اندر"] == 1


# ******************************************************************************
def test_autoSaveTimerFlushesTheVocabulary(qapp: QApplication, tmp_path: Path) -> None:
    """A timer tick persists a learned word without closing the app."""
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()

    window = MainWindow(Session(), store, StubSettings())
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.localDictionary().add("وقتی", isCompleted=True)

    window.autoSaveTimer.timeout.emit()
    qapp.processEvents()

    assert store.read("default")["وقتی"] == 1
    window.close()


# ******************************************************************************
def test_autoSaveTimerUsesTheConfiguredInterval(qapp: QApplication, tmp_path: Path) -> None:
    """The timer runs at the configured minutes, converted to milliseconds."""
    settings = StubSettings()
    settings.Main.AutoSaveInterval = 3
    window = MainWindow(Session(), DictionaryStore(tmp_path / "dictionaries"), settings)

    assert window.autoSaveTimer.isActive()
    assert window.autoSaveTimer.interval() == 3 * 60 * 1000
    window.close()


# ******************************************************************************
def test_autoSaveDoesNotRewriteAnUnchangedVocabulary(
    qapp: QApplication, tmp_path: Path, monkeypatch
) -> None:
    """Only a changed vocabulary is written; an idle tick is a no-op."""
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()
    window = MainWindow(Session(), store, StubSettings())
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.localDictionary().add("یکبار", isCompleted=True)

    writes: list[dict[str, int]] = []
    originalWrite = store.write

    def spy(dictionaryId: str, words: dict[str, int]) -> None:
        writes.append(dict(words))
        originalWrite(dictionaryId, words)

    monkeypatch.setattr(store, "write", spy)
    window.autoSaveTimer.timeout.emit()
    window.autoSaveTimer.timeout.emit()

    assert len(writes) == 1
    window.close()


# ******************************************************************************
def test_imagesDirUsesMeipass(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert imagesDir() == tmp_path / "mollana" / "ui" / "resources" / "images"


# ******************************************************************************
def test_newDocumentInstallsTheLearnHandler(
    qapp: QApplication, tmp_path: Path, monkeypatch
) -> None:
    """Every editor Mollana opens routes its learn flow through the window."""
    handlers: list[object] = []

    def record(editor: PyRaya, handler: object) -> None:
        handlers.append(handler)

    monkeypatch.setattr(PyRaya, "setAddWordHandler", record)
    window = _window(tmp_path)
    window.onNew()
    assert len(handlers) == 1
    assert handlers[0] == window.openLearnDialog
    window.close()


# ******************************************************************************
def test_learnDialogBorrowsTheDockKeyboard(qapp: QApplication, tmp_path: Path, monkeypatch) -> None:
    """An open dock lends its panel to the dialog and takes it back."""
    created: dict[str, object] = {}

    class StubDialog:
        def __init__(
            self,
            font=None,
            prefill: str = "",
            hint: str = "",
            parent=None,
            keyboard=None,
            keyboardVisible: bool = True,
        ) -> None:
            created.update(prefill=prefill, hint=hint, keyboard=keyboard, visible=keyboardVisible)

        def exec(self) -> QDialog.DialogCode:
            created["dockHiddenDuring"] = not dock.isVisible()
            created["actionUncheckedDuring"] = not window.ui.actionUrduKeyboard.isChecked()
            return QDialog.DialogCode.Accepted

        def word(self) -> str:
            return "سلام"

        def takeKeyboard(self) -> None:
            created["taken"] = True

    monkeypatch.setattr("mollana.ui.mainwindow.LearnWordDialog", StubDialog)
    window = _window(tmp_path)
    window.show()
    dock = window.ui.dockKeyboard
    dock.setVisible(True)
    qapp.processEvents()
    panel = dock.widget()
    assert panel is not None

    assert window.openLearnDialog("سلام") == "سلام"
    assert created["keyboard"] is panel
    assert created["visible"] is True  # always-on forces the keyboard up
    assert created["dockHiddenDuring"] is True  # requirement: the dock steps aside
    assert created["actionUncheckedDuring"] is True
    assert created["taken"] is True
    assert dock.widget() is panel  # the one panel came home
    assert dock.isVisible()  # and the dock's state came back
    window.close()


# ******************************************************************************
def _stubLearnDialog(monkeypatch) -> dict[str, object]:
    """A ``LearnWordDialog`` stand-in recording the visibility it was handed."""
    created: dict[str, object] = {}

    class StubDialog:
        def __init__(
            self,
            font=None,
            prefill: str = "",
            hint: str = "",
            parent=None,
            keyboard=None,
            keyboardVisible: bool = True,
        ) -> None:
            created["visible"] = keyboardVisible

        def exec(self) -> QDialog.DialogCode:
            return QDialog.DialogCode.Rejected

        def word(self) -> str:
            return ""

        def takeKeyboard(self) -> None:
            pass

    monkeypatch.setattr("mollana.ui.mainwindow.LearnWordDialog", StubDialog)
    return created


# ******************************************************************************
def test_learnDialogForcesTheKeyboardOverAClosedDock(
    qapp: QApplication, tmp_path: Path, monkeypatch
) -> None:
    """Always-on shows the dialog's keyboard whatever state the dock is in."""
    created = _stubLearnDialog(monkeypatch)
    window = _window(tmp_path)
    window.show()
    dock = window.ui.dockKeyboard
    qapp.processEvents()
    panel = dock.widget()
    assert panel is not None
    assert not dock.isVisible()

    assert window.openLearnDialog("سلام") is None
    assert created["visible"] is True  # the preference forces it, dock closed
    assert dock.widget() is panel  # the one panel came home
    assert not dock.isVisible()  # and the dock stayed closed
    window.close()


# ******************************************************************************
def test_alwaysOnOffTheDialogFollowsTheDock(
    qapp: QApplication, tmp_path: Path, monkeypatch
) -> None:
    """With the preference off, the dialog starts in the dock's own state."""
    created = _stubLearnDialog(monkeypatch)
    settings = StubSettings()
    settings.Keyboard.LearnDlgKbdAlwaysOn = False
    window = _window(tmp_path, settings)
    window.show()
    dock = window.ui.dockKeyboard
    qapp.processEvents()

    assert not dock.isVisible()
    assert window.openLearnDialog("سلام") is None
    assert created["visible"] is False
    assert not dock.isVisible()

    dock.setVisible(True)
    qapp.processEvents()
    assert dock.isVisible()
    assert window.openLearnDialog("سلام") is None
    assert created["visible"] is True
    assert dock.isVisible()
    window.close()


# ******************************************************************************
def test_learnDialogRoundTripReturnsThePanel(qapp: QApplication, tmp_path: Path) -> None:
    """With the real dialog: the panel is inside it, then home again."""
    window = _window(tmp_path)
    window.show()
    window.onNew()
    dock = window.ui.dockKeyboard
    dock.setVisible(True)
    qapp.processEvents()
    panel = dock.widget()
    assert panel is not None
    seen: dict[str, bool] = {}

    def accept() -> None:
        modal = QApplication.activeModalWidget()
        seen["isOurs"] = isinstance(modal, LearnWordDialog)
        seen["borrowed"] = modal is not None and modal.findChild(UrduKeyboardPanel) is panel
        seen["dockHidden"] = not dock.isVisible()
        if isinstance(modal, LearnWordDialog):
            modal.accept()

    QTimer.singleShot(50, accept)
    QTimer.singleShot(
        5000,
        window,
        lambda: QApplication.activeModalWidget() and QApplication.activeModalWidget().close(),
    )
    assert window.openLearnDialog("سلام") == "سلام"

    assert seen == {"isOurs": True, "borrowed": True, "dockHidden": True}
    assert dock.widget() is panel
    assert panel.parent() is dock
    assert panel.isVisible()
    assert dock.isVisible()
    assert panel.density() is Density.Spaced  # the dock's context came back
    window.close()


# ******************************************************************************
def test_prefillFailureLeavesTheDockIntact(qapp: QApplication, tmp_path: Path, monkeypatch) -> None:
    """The panel is only lent once the prefill succeeded."""

    def boom(*_args, **_kwargs) -> str:
        raise RuntimeError("prefill failed")

    monkeypatch.setattr("mollana.ui.mainwindow.prefillFor", boom)
    window = _window(tmp_path)
    window.show()
    window.onNew()
    dock = window.ui.dockKeyboard
    dock.setVisible(True)
    qapp.processEvents()
    panel = dock.widget()
    assert panel is not None

    with pytest.raises(RuntimeError):
        window.openLearnDialog("سلام")

    assert dock.widget() is panel
    assert panel.parent() is dock
    assert dock.isVisible()
    window.close()


# ******************************************************************************
# Status indicators
# ******************************************************************************
def test_statusBarCarriesTheServiceIconsOnTheRight(qapp: QApplication, tmp_path: Path) -> None:
    """Spell check and assist mode are permanent icons on the status bar."""
    window = _window(tmp_path)
    statusBar = window.ui.statusBar
    spell = window.ui.lblSpellCheck
    assist = window.ui.lblAssist
    spellIcon = icon("spell-check")
    assistIcon = icon("assist")

    assert spell.objectName() == "lblSpellCheck"
    assert assist.objectName() == "lblAssist"
    # Icon-only: the meaning rides on the tooltip and the accessible name.
    assert spell.text() == ""
    assert assist.text() == ""
    assert spell.toolTip() == "Spell Check"
    assert assist.toolTip() == "Assist Mode"
    assert spell.accessibleName() == "Spell Check"
    assert assist.accessibleName() == "Assist Mode"
    # The 16-pixel icons are the theme's, faded while the service is off.
    spellPixmap = spell.pixmap()
    assistPixmap = assist.pixmap()
    assert spellPixmap.size() == QSize(16, 16)
    assert assistPixmap.size() == QSize(16, 16)
    assert _pixmapPixels(spellPixmap) == _pixmapPixels(servicePixmap(spellIcon, False))
    assert _pixmapPixels(assistPixmap) == _pixmapPixels(servicePixmap(assistIcon, False))
    # Two different images, so a copy-paste slip cannot pass as two services.
    assert _pixmapPixels(spellIcon.pixmap(QSize(16, 16))) != _pixmapPixels(
        assistIcon.pixmap(QSize(16, 16))
    )
    assert spell.parent() is statusBar
    assert assist.parent() is statusBar
    # The icons are buttons: a pointing hand says they respond to clicks.
    assert spell.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert assist.cursor().shape() == Qt.CursorShape.PointingHandCursor

    # No document is open, so neither service is live.
    assert not spell.isEnabled()
    assert not assist.isEnabled()

    # Permanent widgets stay put when a transient message takes the left side.
    window.show()
    qapp.processEvents()
    statusBar.showMessage("Browsing somewhere", 4000)
    qapp.processEvents()
    assert spell.isVisible()
    assert assist.isVisible()
    window.close()


# ******************************************************************************
def test_theOffStateDimsTheServiceIcons(qapp: QApplication, tmp_path: Path) -> None:
    """A service that is off is less prominent than one that is on, any theme.

    ``QIcon.Mode.Disabled`` greyscales a pixmap rather than dimming it, which
    made the off state stand out more than the on one against the dark window.
    """
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    onPixmap = window.ui.lblSpellCheck.pixmap()

    editor.setSpellCheckEnabled(False)
    offPixmap = window.ui.lblSpellCheck.pixmap()

    for background in ("#353535", "#f0f0f0"):
        bg = QColor(background)
        bgLuminance = 0.2126 * bg.redF() + 0.7152 * bg.greenF() + 0.0722 * bg.blueF()
        onContrast = abs(_meanLuminance(onPixmap, background) - bgLuminance)
        offContrast = abs(_meanLuminance(offPixmap, background) - bgLuminance)
        assert offContrast < onContrast
    # The icon keeps its own colours; only its opacity drops.
    assert _meanAlpha(offPixmap) < _meanAlpha(onPixmap)
    window.close()


# ******************************************************************************
def test_statusIconsFollowTheActiveEditor(qapp: QApplication, tmp_path: Path) -> None:
    """An open document lights both icons; each service switch dims its own."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    spellIcon = icon("spell-check")
    assistIcon = icon("assist")
    assert window.ui.lblSpellCheck.isEnabled()
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblSpellCheck.pixmap()) == _pixmapPixels(
        servicePixmap(spellIcon, True)
    )
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(assistIcon, True)
    )

    # The icons stay clickable while a document is open; the fade carries the
    # per-service state, not enabledness.
    editor.setSpellCheckEnabled(False)
    assert window.ui.lblSpellCheck.isEnabled()
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblSpellCheck.pixmap()) == _pixmapPixels(
        servicePixmap(spellIcon, False)
    )

    editor.setAssistEnabled(False)
    assert window.ui.lblSpellCheck.isEnabled()
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(assistIcon, False)
    )

    editor.setSpellCheckEnabled(True)
    editor.setAssistEnabled(True)
    assert window.ui.lblSpellCheck.isEnabled()
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblSpellCheck.pixmap()) == _pixmapPixels(
        servicePixmap(spellIcon, True)
    )
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(assistIcon, True)
    )
    window.close()


# ******************************************************************************
def test_statusIconsFollowTheActiveTab(qapp: QApplication, tmp_path: Path) -> None:
    """The icons reflect the active tab, not whichever one changed last."""
    window = _window(tmp_path)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert second is not None
    assistIcon = icon("assist")

    first.setAssistEnabled(False)  # a background tab must not move the icons
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(assistIcon, True)
    )

    window.ui.tbwEditors.setCurrentWidget(first)
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(assistIcon, False)
    )

    window.ui.tbwEditors.setCurrentWidget(second)
    assert window.ui.lblAssist.isEnabled()
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(assistIcon, True)
    )
    window.close()


# ******************************************************************************
def test_closingTheLastTabFadesTheStatusIcons(qapp: QApplication, tmp_path: Path) -> None:
    """With no document left, both services are reported as unavailable."""
    window = _window(tmp_path)
    window.onNew()
    assert window.ui.lblSpellCheck.isEnabled()
    assert window.ui.lblAssist.isEnabled()

    window.onTabCloseRequested(0)
    assert not window.ui.lblSpellCheck.isEnabled()
    assert not window.ui.lblAssist.isEnabled()
    window.close()


# ******************************************************************************
def test_statsLabelShowsTheCaretPosition(qapp: QApplication, tmp_path: Path) -> None:
    """The status label shows the active editor's Row:Column and follows the caret."""
    window = _window(tmp_path)
    stats = window.ui.lblStats
    assert stats.objectName() == "lblStats"
    assert stats.toolTip() == "Go to Line/Character"
    assert stats.accessibleName() == "Go to Line/Character"
    assert stats.cursor().shape() == Qt.CursorShape.PointingHandCursor
    # No document is open: the label is disabled and shows a placeholder.
    assert not stats.isEnabled()
    assert stats.text() == "–:–"

    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert stats.isEnabled()
    assert stats.text() == "1:1"

    editor.setPlainText("alpha\nbeta\ngamma")
    qapp.processEvents()

    # The caret rests inside "beta", one character in: row 2, column 2.
    cursor = editor.textCursor()
    cursor.setPosition(7)
    editor.setTextCursor(cursor)
    qapp.processEvents()
    assert stats.text() == "2:2"

    # Typing at the caret moves the column with it.
    cursor = editor.textCursor()
    cursor.insertText("z")
    editor.setTextCursor(cursor)
    qapp.processEvents()
    assert stats.text() == "2:3"

    editor.document().setModified(False)  # the edits dirtied it; close clean
    window.close()


# ******************************************************************************
def test_statsLabelFollowsTheActiveTab(qapp: QApplication, tmp_path: Path) -> None:
    """Switching tabs points the label at the incoming editor's caret."""
    window = _window(tmp_path)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert second is not None
    stats = window.ui.lblStats

    first.setPlainText("one\ntwo")
    second.setPlainText("alpha\nbeta\ngamma")
    first.document().setModified(False)
    second.document().setModified(False)

    # The first document's caret rests on its second line while it is in the
    # background: a background caret must not move the label.
    cursor = first.textCursor()
    cursor.setPosition(4)  # start of "two"
    first.setTextCursor(cursor)
    qapp.processEvents()
    assert stats.text() == "1:1"

    window.ui.tbwEditors.setCurrentWidget(first)
    qapp.processEvents()
    assert stats.text() == "2:1"

    window.ui.tbwEditors.setCurrentWidget(second)
    qapp.processEvents()
    assert stats.text() == "1:1"  # the second document's caret is at its start
    window.close()


# ******************************************************************************
def test_closingTheLastTabDisablesTheStatsLabel(qapp: QApplication, tmp_path: Path) -> None:
    """With no document left, the position label falls back to its placeholder."""
    window = _window(tmp_path)
    window.onNew()
    assert window.ui.lblStats.isEnabled()

    window.onTabCloseRequested(0)
    stats = window.ui.lblStats
    assert not stats.isEnabled()
    assert stats.text() == "–:–"
    window.close()


# ******************************************************************************
def test_gotoMovesTheCaretToTheEnteredPosition(qapp: QApplication, tmp_path: Path) -> None:
    """A line:column entry lands the caret exactly there, label included."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)

    window.goTo("2:3")
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 1
    assert cursor.position() - cursor.block().position() == 2
    assert window.ui.lblStats.text() == "2:3"
    window.close()


# ******************************************************************************
def test_gotoLineOnlyLandsAtTheStartOfTheLine(qapp: QApplication, tmp_path: Path) -> None:
    """A bare line number moves to that line's beginning."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)

    window.goTo("3")
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 2
    assert cursor.position() - cursor.block().position() == 0
    window.close()


# ******************************************************************************
def test_gotoBareColumnUsesTheCurrentLine(qapp: QApplication, tmp_path: Path) -> None:
    """A :column entry keeps the caret's line and moves only its column."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)
    cursor = editor.textCursor()
    cursor.setPosition(6)  # start of "beta", row 2
    editor.setTextCursor(cursor)

    window.goTo(":3")
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 1
    assert cursor.position() - cursor.block().position() == 2  # column 3 of "beta"
    window.close()


# ******************************************************************************
def test_gotoClampsBeyondTheDocument(qapp: QApplication, tmp_path: Path) -> None:
    """Entries past the ends clamp to the document's bounds."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)

    # Past the last line and past its last character: the document's end.
    window.goTo("99:99")
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 2
    assert cursor.position() - cursor.block().position() == 5  # "gamma" holds 5

    # Below the start: the first line's beginning.
    window.goTo("0:0")
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 0
    assert cursor.position() == 0
    window.close()


# ******************************************************************************
def test_gotoRejectsUnparseableTextWithoutMoving(qapp: QApplication, tmp_path: Path) -> None:
    """Text outside the grammar is a no-op: the caret stays where it was."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)
    cursor = editor.textCursor()
    cursor.setPosition(7)
    editor.setTextCursor(cursor)

    for text in ("", "abc", "12:", ":", "1:2:3"):
        window.goTo(text)
    cursor = editor.textCursor()
    assert cursor.position() == 7
    window.close()


# ******************************************************************************
def test_gotoWithoutADocumentIsANoOp(qapp: QApplication, tmp_path: Path) -> None:
    """Goto on an empty window changes nothing and does not raise."""
    window = _window(tmp_path)
    window.goTo("2:3")
    assert window.ui.lblStats.text() == "–:–"
    window.close()


# ******************************************************************************
def test_gotoDialogIsAFieldAndTwoButtons(qapp: QApplication) -> None:
    """The dialog is one field and two buttons; parsing belongs to navigation."""
    dialog = GotoDialog()
    assert dialog.windowTitle() == "Goto Line/Character"
    assert dialog.objectName() == "gotoDialog"
    field = dialog.editTarget
    assert field.objectName() == "editTarget"
    assert field.placeholderText()  # the accepted pattern is hinted at the field
    field.setText("4:2")
    assert dialog.targetText() == "4:2"
    field.setText("  7  ")
    assert dialog.targetText() == "  7  "  # raw text; navigation strips the whitespace
    dialog.deleteLater()


# ******************************************************************************
def test_clickingTheStatsLabelRunsGoto(qapp: QApplication, tmp_path: Path, monkeypatch) -> None:
    """A click opens the dialog, and the dialog's answer moves the caret."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)

    class StubDialog:
        def __init__(self, parent=None) -> None:
            self._text = "2:3"

        def exec(self) -> QDialog.DialogCode:
            return QDialog.DialogCode.Accepted

        def targetText(self) -> str:
            return self._text

    monkeypatch.setattr("mollana.ui.mainwindow.GotoDialog", StubDialog)
    QTest.mouseClick(window.ui.lblStats, Qt.MouseButton.LeftButton)
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 1
    assert cursor.position() - cursor.block().position() == 2
    window.close()


# ******************************************************************************
def test_gotoActionRunsGoto(qapp: QApplication, tmp_path: Path, monkeypatch) -> None:
    """The Edit menu entry opens the same dialog as the status-bar label."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("alpha\nbeta\ngamma")
    editor.document().setModified(False)

    class StubDialog:
        def __init__(self, parent=None) -> None:
            self._text = "3:1"

        def exec(self) -> QDialog.DialogCode:
            return QDialog.DialogCode.Accepted

        def targetText(self) -> str:
            return self._text

    monkeypatch.setattr("mollana.ui.mainwindow.GotoDialog", StubDialog)
    window.ui.actionGoto.trigger()
    cursor = editor.textCursor()
    assert cursor.blockNumber() == 2
    assert cursor.position() - cursor.block().position() == 0
    window.close()


# ******************************************************************************
def test_gotoDialogOpensAtTwiceTheNaturalWidth(qapp: QApplication) -> None:
    """The dialog opens twice as wide as its contents need, at the natural height."""
    dialog = GotoDialog()
    natural = dialog.sizeHint()
    assert dialog.width() == 2 * natural.width()
    assert dialog.height() == natural.height()
    dialog.deleteLater()


# ******************************************************************************
def test_statsLabelWearsASunkenFrame(qapp: QApplication, tmp_path: Path) -> None:
    """The position label reads as a recessed status indicator."""
    window = _window(tmp_path)
    stats = window.ui.lblStats
    assert stats.frameShape() == QFrame.Shape.Panel
    assert stats.frameShadow() == QFrame.Shadow.Sunken
    window.close()


# ******************************************************************************
def test_errorWalkMovesAndWraps(qapp: QApplication, tmp_path: Path) -> None:
    """Next and Previous Error walk the spell-check spans in document
    order, wrap at both ends, and park the cursor at the error's start,
    the way the PyRaya demo lands."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.setPlainText("اردو دوست\nئزقموں alpha\nbeta ٹویزقمو gamma\nڈیزقمو")
    editor.document().setModified(False)

    errors = list(editor.errorRuns())
    assert errors == [(10, 16), (28, 35), (42, 48)], errors

    editor.textCursor().setPosition(0)
    editor.setTextCursor(editor.textCursor())

    # Next lands on the first error ahead of the caret, parking the
    # cursor at its start.
    window.ui.actionNextError.trigger()
    assert editor.textCursor().position() == 10

    window.ui.actionNextError.trigger()
    assert editor.textCursor().position() == 28

    window.ui.actionNextError.trigger()
    assert editor.textCursor().position() == 42

    # Past the last error, next wraps to the first.
    window.ui.actionNextError.trigger()
    assert editor.textCursor().position() == 10

    # Before the first error, previous wraps to the last.
    window.ui.actionPreviousError.trigger()
    assert editor.textCursor().position() == 42

    # From the last error, previous walks to the middle one.
    window.ui.actionPreviousError.trigger()
    assert editor.textCursor().position() == 28
    window.close()


# ******************************************************************************
def test_errorWalkGatesOnDocumentAndSpellCheck(qapp: QApplication, tmp_path: Path) -> None:
    """The walk actions live only while a document is open and its spell
    check is on."""
    window = _window(tmp_path)
    assert not window.ui.actionNextError.isEnabled()
    assert not window.ui.actionPreviousError.isEnabled()

    window.onNew()
    assert window.ui.actionNextError.isEnabled()
    assert window.ui.actionPreviousError.isEnabled()

    window.ui.actionSpellChecker.setChecked(False)
    assert not window.ui.actionNextError.isEnabled()
    assert not window.ui.actionPreviousError.isEnabled()

    window.ui.actionSpellChecker.setChecked(True)
    assert window.ui.actionNextError.isEnabled()

    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    editor.document().setModified(False)
    window.close()  # ******************************************************************************


def test_newDocumentInheritsTheSpellCheckSwitch(qapp: QApplication, tmp_path: Path) -> None:
    """After F5 off, a new document must not come back spell-checked."""
    window = _window(tmp_path)
    window.onNew()
    window.ui.actionSpellChecker.setChecked(False)

    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert not editor.isSpellCheckEnabled()
    # The icon stays clickable with a document open; the fade says spell is off.
    assert window.ui.lblSpellCheck.isEnabled()
    assert _pixmapPixels(window.ui.lblSpellCheck.pixmap()) == _pixmapPixels(
        servicePixmap(icon("spell-check"), False)
    )
    window.close()


# ******************************************************************************
def test_newDocumentsInheritTheAssistMode(qapp: QApplication, tmp_path: Path) -> None:
    """After F6 off, a new document must not come back in assist mode."""
    window = _window(tmp_path)
    window.onNew()
    window.ui.actionAssistMode.setChecked(False)

    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None
    assert not editor.isAssistEnabled()
    assert _pixmapPixels(window.ui.lblAssist.pixmap()) == _pixmapPixels(
        servicePixmap(icon("assist"), False)
    )
    window.close()


# ******************************************************************************
def test_viewMenuTogglesTheLineNumbersGutter(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Line numbers start on, the toggle fans out, and the choice persists."""
    monkeypatch.setattr(QFontDatabase, "families", lambda: ["A Real Font"])
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None

    action = window.ui.actionLineNumbers
    assert action.isCheckable()
    assert action.isChecked()
    assert editor.isGutterEnabled()
    # The gutter digits: the editor's typeface, resolved from the preferences.
    family, size = resolveTypeface(window.settings.Editor)
    assert editor.gutterFont().families()[0] == family
    assert editor.gutterFont().pointSizeF() == size

    action.setChecked(False)
    assert not editor.isGutterEnabled()
    assert window.settings.Editor.LineNumbers is False
    assert window.settings.saved  # the choice was persisted

    window.onNew()
    newEditor = window.ui.tbwEditors.activeEditor()
    assert newEditor is not None
    assert not newEditor.isGutterEnabled()  # a new tab inherits the switch
    window.close()


# ******************************************************************************
def test_formatMenuTogglesAutoEnveloping(qapp: QApplication, tmp_path: Path) -> None:
    """Auto enveloping starts on, the toggle fans out, and the choice persists."""
    window = _window(tmp_path)
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None

    action = window.ui.actionAutoEnveloping
    assert action.isCheckable()
    assert action.isChecked()
    assert editor.isAutoWrapEnabled()

    action.setChecked(False)
    assert not editor.isAutoWrapEnabled()
    assert window.settings.Editor.AutoEnveloping is False
    assert window.settings.saved  # the choice was persisted

    window.onNew()
    newEditor = window.ui.tbwEditors.activeEditor()
    assert newEditor is not None
    assert not newEditor.isAutoWrapEnabled()  # a new tab inherits the switch
    window.close()


# ******************************************************************************
def test_statusIconsToggleTheirService(qapp: QApplication, tmp_path: Path) -> None:
    """Clicking a status icon toggles that service, its action, and its icon."""
    window = _window(tmp_path)
    spell = window.ui.lblSpellCheck
    assist = window.ui.lblAssist
    spellIcon = icon("spell-check")
    assistIcon = icon("assist")

    # No document is open: the icons are disabled, so clicks do nothing.
    assert not spell.isEnabled()
    assert not assist.isEnabled()
    _click(spell)
    _click(assist)
    assert window.ui.actionSpellChecker.isChecked()
    assert window.ui.actionAssistMode.isChecked()

    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    assert editor is not None

    _click(spell)
    assert not editor.isSpellCheckEnabled()
    assert not window.ui.actionSpellChecker.isChecked()
    assert _pixmapPixels(spell.pixmap()) == _pixmapPixels(servicePixmap(spellIcon, False))

    _click(spell)
    assert editor.isSpellCheckEnabled()
    assert window.ui.actionSpellChecker.isChecked()
    assert _pixmapPixels(spell.pixmap()) == _pixmapPixels(servicePixmap(spellIcon, True))

    _click(assist)
    assert not editor.isAssistEnabled()
    assert not window.ui.actionAssistMode.isChecked()
    assert _pixmapPixels(assist.pixmap()) == _pixmapPixels(servicePixmap(assistIcon, False))

    _click(assist)
    assert editor.isAssistEnabled()
    assert window.ui.actionAssistMode.isChecked()
    assert _pixmapPixels(assist.pixmap()) == _pixmapPixels(servicePixmap(assistIcon, True))
    window.close()


# ******************************************************************************
def test_statusIconClickAppliesToEveryOpenEditor(qapp: QApplication, tmp_path: Path) -> None:
    """A status-icon click reaches every open editor, not just the active one."""
    window = _window(tmp_path)
    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert second is not None

    window.ui.actionSpellChecker.toggle()
    window.ui.actionAssistMode.toggle()
    assert not first.isSpellCheckEnabled()
    assert not second.isSpellCheckEnabled()
    assert not first.isAssistEnabled()
    assert not second.isAssistEnabled()

    window.ui.actionSpellChecker.toggle()
    window.ui.actionAssistMode.toggle()
    assert first.isSpellCheckEnabled()
    assert second.isSpellCheckEnabled()
    assert first.isAssistEnabled()
    assert second.isAssistEnabled()
    window.close()


# ******************************************************************************
def test_findAndReplaceActionsOpenTheWidget(qapp: QApplication, tmp_path: Path) -> None:
    window = _window(tmp_path)
    window.show()
    source = tmp_path / "doc.txt"
    source.write_text("abc abc", encoding="utf-8")
    window.openPath(source)

    widget = window.ui.tbwEditors.activeFindWidget()
    assert widget is not None
    assert not widget.isVisible()  # hidden until an action calls for it

    window.ui.actionFind.trigger()
    qapp.processEvents()
    assert widget.isVisible()
    assert not widget.replaceRow.isVisible()

    window.ui.actionReplace.trigger()
    qapp.processEvents()
    assert widget.replaceRow.isVisible()
    assert widget.findField.hasFocus()
    window.close()


# ******************************************************************************
def test_actionFindSeedsTheSelection(qapp: QApplication, tmp_path: Path) -> None:
    """Ctrl+F with an active selection seeds the field and searches at once."""
    window = _window(tmp_path)
    window.show()
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    editor.setPlainText("abc def abc")
    cursor = editor.textCursor()
    cursor.setPosition(4)
    cursor.setPosition(7, QTextCursor.MoveMode.KeepAnchor)  # "def"
    editor.setTextCursor(cursor)

    window.ui.actionFind.trigger()
    qapp.processEvents()

    widget = window.ui.tbwEditors.activeFindWidget()
    assert widget is not None
    assert widget.findField.text() == "def"
    assert widget.isVisible()
    assert editor.textCursor().selectionStart() == 4  # searched immediately
    window.close()


# ******************************************************************************
def test_actionFindReseedsWhileAlreadyOpen(qapp: QApplication, tmp_path: Path) -> None:
    """A fresh selection re-seeds the open bar through Ctrl+F."""
    window = _window(tmp_path)
    window.show()
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    editor.setPlainText("abc def abc ghi")
    window.ui.actionFind.trigger()
    widget = window.ui.tbwEditors.activeFindWidget()
    assert widget is not None
    widget.findField.setText("abc")
    qapp.processEvents()

    cursor = editor.textCursor()
    cursor.setPosition(8)
    cursor.setPosition(11, QTextCursor.MoveMode.KeepAnchor)  # the second "abc"
    editor.setTextCursor(cursor)
    window.ui.actionFind.trigger()
    qapp.processEvents()

    assert widget.findField.text() == "abc"
    assert editor.textCursor().selectionStart() == 8  # the re-seed's own match
    window.close()


# ******************************************************************************
# ******************************************************************************
def test_actionReplaceReplacesWhenTheRowShows(qapp: QApplication, tmp_path: Path) -> None:
    """Ctrl+H opens the replace row first, then acts as the Replace button."""
    window = _window(tmp_path)
    window.show()
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    editor.setPlainText("abc abc")
    cursor = editor.textCursor()
    cursor.setPosition(0)
    cursor.setPosition(3, QTextCursor.MoveMode.KeepAnchor)  # "abc"
    editor.setTextCursor(cursor)
    window.ui.actionFind.trigger()  # seeds "abc", selects the first match
    widget = window.ui.tbwEditors.activeFindWidget()
    assert widget is not None
    assert widget.findField.text() == "abc"

    window.ui.actionReplace.trigger()  # the row opens, nothing is replaced
    qapp.processEvents()
    assert widget.replaceRow.isVisible()
    assert editor.toPlainText() == "abc abc"

    widget.replaceField.setText("xyz")
    window.ui.actionReplace.trigger()  # the row shows: the button's click
    qapp.processEvents()
    assert editor.toPlainText() == "xyz abc"

    window.ui.actionReplace.trigger()  # and it steps to the remaining match
    qapp.processEvents()
    assert editor.toPlainText() == "xyz xyz"
    window.session.active.dirty = False  # the replace dirtied it; close clean
    window.close()


# ******************************************************************************
def test_findNextAndPrevActionsNavigate(qapp: QApplication, tmp_path: Path) -> None:
    """F3 and Shift+F3 step through the matches, wrapping at both ends."""
    window = _window(tmp_path)
    window.show()
    window.onNew()
    editor = window.ui.tbwEditors.activeEditor()
    editor.setPlainText("abc def abc")
    cursor = editor.textCursor()
    cursor.setPosition(0)
    cursor.setPosition(3, QTextCursor.MoveMode.KeepAnchor)  # "abc"
    editor.setTextCursor(cursor)
    window.ui.actionFind.trigger()  # seeds "abc", selects the first match
    assert editor.textCursor().selectionStart() == 0

    window.ui.actionFindNext.trigger()
    assert editor.textCursor().selectionStart() == 8

    window.ui.actionFindPrev.trigger()
    assert editor.textCursor().selectionStart() == 0

    window.ui.actionFindPrev.trigger()  # wraps back to the last match
    assert editor.textCursor().selectionStart() == 8
    window.close()


# ******************************************************************************
def test_proofreadActionFollowsTheActiveEditorsErrors(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Proofread rests disabled until the active editor reports errors, then
    drives the widget's public proofread slot; a background tab never arms it."""
    calls: list[int] = []
    monkeypatch.setattr(PyRaya, "proofreadDocument", lambda self: calls.append(1))
    window = _window(tmp_path)
    action = window.ui.actionProofread
    assert not action.isEnabled()

    window.onNew()
    first = window.ui.tbwEditors.activeEditor()
    assert first is not None
    assert not action.isEnabled()

    window.onNew()
    second = window.ui.tbwEditors.activeEditor()
    assert second is not None
    first.hasErrorsChanged.emit(True)  # the background tab stays out of the loop
    assert not action.isEnabled()

    second.hasErrorsChanged.emit(True)
    assert action.isEnabled()
    action.trigger()
    assert calls == [1]

    second.hasErrorsChanged.emit(False)
    assert not action.isEnabled()

    window.onTabCloseRequested(0)
    window.onTabCloseRequested(0)
    assert not action.isEnabled()
    window.close()
