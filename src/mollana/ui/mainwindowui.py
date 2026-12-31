# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""Hand-written construction of the main window's widget graph.

The widgets and actions here are the same ones Qt Designer produced before the
design file was retired. Behavior lives in :mod:`mollana.ui.mainwindow`; this
module only builds the window and names its parts.
"""

# ******************************************************************************
from PySide6.QtCore import QMargins, QObject, QSize, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QKeySequence, QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import (
    QDockWidget,
    QFrame,
    QLabel,
    QMainWindow,
    QMenu,
    QMenuBar,
    QStatusBar,
    QToolBar,
)

from mollana.ui.editor_pane import EditorPane
from mollana.ui.explorer import FileExplorer
from mollana.ui.keyboard import UrduKeyboardDock
from mollana.ui.theme import appLogo, icon

# ******************************************************************************
STATUS_ICON_SIZE: QSize = QSize(16, 16)
STATUS_ICON_OPACITY: float = 0.4

# Menus inset their items from the frame: Fusion draws the 1px frame on the
# widget's outermost rows, so a margin of 3 leaves a 2px visible gap between
# the border and the first and last item.
MENU_INSET: QMargins = QMargins(0, 3, 0, 3)

# The position label's placeholder while no document is open.
STATS_PLACEHOLDER: str = "–:–"


# ******************************************************************************
def servicePixmap(source: QIcon, active: bool) -> QPixmap:
    """Render a status-bar service icon, faded while the service is off.

    ``QIcon.Mode.Disabled`` greyscales the pixmap instead of dimming it, which
    on the dark theme leaves the off state brighter than the on one. Fading
    keeps the icon's own colours and lowers its opacity, so "off" always reads
    as the quieter state.
    """
    pixmap = source.pixmap(STATUS_ICON_SIZE)
    if active:
        return pixmap
    faded = QPixmap(pixmap.size())
    faded.fill(Qt.GlobalColor.transparent)
    painter = QPainter(faded)
    painter.setOpacity(STATUS_ICON_OPACITY)
    painter.drawPixmap(faded.rect(), pixmap)
    painter.end()
    faded.setDevicePixelRatio(pixmap.devicePixelRatio())
    return faded


# ******************************************************************************
class ClickableLabel(QLabel):
    """A label that reports its clicks.

    Clicks only count while the label is enabled, which is the window's way of
    saying a document is open.
    """

    clicked = Signal()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Emit ``clicked`` on a left-button press while enabled."""
        if self.isEnabled() and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


# ******************************************************************************
class ServiceIconLabel(ClickableLabel):
    """A status-bar service icon that reports its clicks.

    The fade still carries the service's on/off state, so a faded icon is the
    clickable "off" state, not a dead one.
    """


# ******************************************************************************
def _actionTooltip(text: str, shortcut: str | None, description: str) -> str:
    """The two-line tooltip every action carries: name and shortcut, then description."""
    name = text.replace("&", "")
    if shortcut:
        name = f"{name} [{shortcut}]"
    return f"{name}\n{description}"


# ******************************************************************************
def _makeAction(
    parent: QObject,
    objectName: str,
    text: str,
    *,
    iconName: str | None = None,
    shortcut: str | None = None,
    description: str,
    checkable: bool = False,
    checked: bool = False,
) -> QAction:
    """Create an action with the properties the retired design file declared."""
    action = QAction(parent)
    action.setObjectName(objectName)
    action.setText(text)
    if iconName is not None:
        action.setIcon(icon(iconName))
    if shortcut is not None:
        action.setShortcut(QKeySequence(shortcut))
    action.setToolTip(_actionTooltip(text, shortcut, description))
    if checkable:
        action.setCheckable(True)
        action.setChecked(checked)
    return action


# ******************************************************************************
def _makeMenu(parent: QMenuBar, objectName: str, title: str) -> QMenu:
    """Create a menu, add it to the menu bar, and return it."""
    menu = QMenu(parent)
    menu.setObjectName(objectName)
    menu.setTitle(title)
    menu.setContentsMargins(MENU_INSET)
    parent.addAction(menu.menuAction())
    return menu


# ******************************************************************************
def _makeToolBar(window: QMainWindow, objectName: str, title: str) -> QToolBar:
    """Create a fixed icon-only toolbar and add it to the top area."""
    toolbar = QToolBar(window)
    toolbar.setObjectName(objectName)
    toolbar.setMovable(False)
    toolbar.setWindowTitle(title)
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
    return toolbar


# ******************************************************************************
class MainWindowUi:
    """Build the main window's widgets and expose them as attributes."""

    # **************************************************************************
    def __init__(self, window: QMainWindow) -> None:
        """Create every widget on ``window`` and name it as the design did."""
        if not window.objectName():
            window.setObjectName("MainWindow")
        window.resize(1024, 720)
        window.setMinimumSize(QSize(480, 320))
        window.setWindowIcon(appLogo())
        window.setIconSize(QSize(24, 24))
        # The title is owned by MainWindow._updateTitle(), not the view.

        self._buildActions(window)
        self._buildCentralWidget(window)
        self._buildExplorerDock(window)
        self._buildKeyboardDock(window)
        self._buildMenus(window)
        self._buildToolBar(window)
        self._buildStatusBar(window)

    # **************************************************************************
    def _buildActions(self, window: QMainWindow) -> None:
        """Create every menu and toolbar action."""
        self.actionNew = _makeAction(
            window,
            "actionNew",
            "&New",
            iconName="new-file",
            shortcut="Ctrl+N",
            description="Create a new document",
        )
        self.actionOpen = _makeAction(
            window,
            "actionOpen",
            "&Open",
            iconName="open-file",
            shortcut="Ctrl+O",
            description="Open a text file",
        )
        self.actionOpenFolder = _makeAction(
            window,
            "actionOpenFolder",
            "Open F&older",
            iconName="open-folder",
            shortcut="Ctrl+Shift+O",
            description="Open a folder and restore what was open in it",
        )
        self.actionCloseFolder = _makeAction(
            window,
            "actionCloseFolder",
            "Close F&older",
            iconName="close-tab",
            description="Close the folder and keep its session for next time",
        )
        self.actionSave = _makeAction(
            window,
            "actionSave",
            "&Save",
            iconName="save-file",
            shortcut="Ctrl+S",
            description="Save the active document",
        )
        self.actionSaveAs = _makeAction(
            window,
            "actionSaveAs",
            "Save &As",
            iconName="save-file-as",
            shortcut="Ctrl+Shift+S",
            description="Save the active document under another path",
        )
        self.actionPreferences = _makeAction(
            window,
            "actionPreferences",
            "&Preferences",
            iconName="preferences",
            shortcut="Ctrl+,",
            description="Change the application's settings",
        )
        self.actionQuit = _makeAction(
            window,
            "actionQuit",
            "&Quit",
            iconName="quit",
            shortcut="Ctrl+Q",
            description="Quit Mollana",
        )
        self.actionUndo = _makeAction(
            window,
            "actionUndo",
            "&Undo",
            iconName="undo",
            shortcut="Ctrl+Z",
            description="Undo last edit",
        )
        self.actionRedo = _makeAction(
            window,
            "actionRedo",
            "&Redo",
            iconName="redo",
            shortcut="Ctrl+Shift+Z",
            description="Redo last undone edit",
        )
        self.actionCut = _makeAction(
            window,
            "actionCut",
            "Cu&t",
            iconName="cut",
            shortcut="Ctrl+X",
            description="Cut selection to clipboard",
        )
        self.actionCopy = _makeAction(
            window,
            "actionCopy",
            "&Copy",
            iconName="copy",
            shortcut="Ctrl+C",
            description="Copy selection to clipboard",
        )
        self.actionPaste = _makeAction(
            window,
            "actionPaste",
            "&Paste",
            iconName="paste",
            shortcut="Ctrl+V",
            description="Paste clipboard into document",
        )
        self.actionSelectAll = _makeAction(
            window,
            "actionSelectAll",
            "Select &All",
            iconName="select-all",
            shortcut="Ctrl+A",
            description="Select whole document",
        )
        self.actionFind = _makeAction(
            window,
            "actionFind",
            "&Find",
            iconName="find",
            shortcut="Ctrl+F",
            description="Find text in the document",
        )
        self.actionFindNext = _makeAction(
            window,
            "actionFindNext",
            "Find &Next",
            iconName="find-next",
            shortcut="F3",
            description="Find the next match",
        )
        self.actionFindPrev = _makeAction(
            window,
            "actionFindPrev",
            "Find &Previous",
            iconName="find-prev",
            shortcut="Shift+F3",
            description="Find the previous match",
        )
        self.actionReplace = _makeAction(
            window,
            "actionReplace",
            "Re&place",
            iconName="replace",
            shortcut="Ctrl+H",
            description="Find and replace text in the document",
        )
        self.actionGoto = _makeAction(
            window,
            "actionGoto",
            "&Goto Line/Character",
            iconName="goto",
            shortcut="Ctrl+G",
            description="Move the caret to a line, column, or both",
        )
        self.actionNextError = _makeAction(
            window,
            "actionNextError",
            "Next Error",
            iconName="next-error",
            shortcut="F4",
            description="Move the caret to the next spell-check error",
        )
        self.actionPreviousError = _makeAction(
            window,
            "actionPreviousError",
            "Previous Error",
            iconName="previous-error",
            shortcut="Shift+F4",
            description="Move the caret to the previous spell-check error",
        )
        self.actionWordWrap = _makeAction(
            window,
            "actionWordWrap",
            "Word &Wrap",
            iconName="word-wrap",
            description="Wrap long lines at window edge",
            checkable=True,
            checked=True,
        )
        self.actionSpellChecker = _makeAction(
            window,
            "actionSpellChecker",
            "&Spell Checker",
            iconName="spell-check",
            shortcut="F5",
            description="Show/Hide spell checker feedback",
            checkable=True,
            checked=True,
        )
        self.actionAssistMode = _makeAction(
            window,
            "actionAssistMode",
            "&Assist Mode",
            iconName="assist",
            shortcut="F6",
            description="Enable/Disable real-time roman substitution",
            checkable=True,
            checked=True,
        )
        self.actionLineNumbers = _makeAction(
            window,
            "actionLineNumbers",
            "Line &Numbers",
            iconName="line-numbers",
            description="Show/Hide line-numbers",
            checkable=True,
            checked=True,
        )
        self.actionWhitespace = _makeAction(
            window,
            "actionWhitespace",
            "&Whitespace",
            iconName="whitespace",
            description="Show/Hide whitespace marks",
            checkable=True,
        )
        self.actionRegionHighlight = _makeAction(
            window,
            "actionRegionHighlight",
            "Region &Highlight",
            iconName="region-highlight",
            description="Show/Hide the region highlight",
            checkable=True,
            checked=True,
        )
        self.actionAutoEnveloping = _makeAction(
            window,
            "actionAutoEnveloping",
            "Auto &Enveloping",
            iconName="enveloping",
            description="Enable/Disable selection enveloping by character",
            checkable=True,
            checked=True,
        )
        self.actionProofread = _makeAction(
            window,
            "actionProofread",
            "&Proofread",
            iconName="proofread",
            description="Show proofreading dialog box",
        )
        self.actionProofread.setEnabled(False)
        self.actionAbout = _makeAction(
            window,
            "actionAbout",
            "&About",
            iconName="about",
            shortcut="F1",
            description="Show Mollana's about dialog box",
        )

    # **************************************************************************
    def _buildCentralWidget(self, window: QMainWindow) -> None:
        """Create the editor tabs and make them the central widget."""
        self.tbwEditors = EditorPane(window)
        self.tbwEditors.setObjectName("tbwEditors")
        window.setCentralWidget(self.tbwEditors)

    # **************************************************************************
    def _buildExplorerDock(self, window: QMainWindow) -> None:
        """Create the file explorer as a left/right dock, hidden by default."""
        self.dockExplorer = QDockWidget("Explorer", window)
        self.dockExplorer.setObjectName("dockExplorer")
        self.dockExplorer.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.dockExplorer.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetClosable
            | QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )

        self.trvExplorer = FileExplorer()
        self.trvExplorer.setObjectName("trvExplorer")
        self.dockExplorer.setWidget(self.trvExplorer)

        window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dockExplorer)
        self.dockExplorer.setVisible(False)

    # **************************************************************************
    def _buildKeyboardDock(self, window: QMainWindow) -> None:
        """Create the on-screen Urdu keyboard as a bottom dock, hidden by default."""
        self.dockKeyboard = UrduKeyboardDock(window)
        self.dockKeyboard.setObjectName("dockKeyboard")
        window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dockKeyboard)
        self.dockKeyboard.setVisible(False)

    # **************************************************************************
    def _buildMenus(self, window: QMainWindow) -> None:
        """Create the menu bar and place every action in its menu."""
        self.menuBar = QMenuBar(window)
        self.menuBar.setObjectName("menuBar")
        window.setMenuBar(self.menuBar)

        self.menuFile = _makeMenu(self.menuBar, "menuFile", "&File")
        self.menuEdit = _makeMenu(self.menuBar, "menuEdit", "&Edit")
        self.menuView = _makeMenu(self.menuBar, "menuView", "&View")
        self.menuFormat = _makeMenu(self.menuBar, "menuFormat", "F&ormat")
        self.menuHelp = _makeMenu(self.menuBar, "menuHelp", "&Help")

        self.actionFileExplorer = self.dockExplorer.toggleViewAction()
        self.actionFileExplorer.setObjectName("actionFileExplorer")
        self.actionFileExplorer.setText("File Explorer")
        self.actionFileExplorer.setShortcut(QKeySequence("F8"))
        self.actionFileExplorer.setIcon(icon("file-tree"))
        self.actionFileExplorer.setToolTip(
            _actionTooltip("File Explorer", "F8", "Show/Hide file explorer")
        )
        self.menuView.addAction(self.actionFileExplorer)

        self.actionUrduKeyboard = self.dockKeyboard.toggleViewAction()
        self.actionUrduKeyboard.setObjectName("actionUrduKeyboard")
        self.actionUrduKeyboard.setText("Urdu Keyboard")
        self.actionUrduKeyboard.setShortcut(QKeySequence("F2"))
        self.actionUrduKeyboard.setIcon(icon("keyboard"))
        self.actionUrduKeyboard.setToolTip(
            _actionTooltip("Urdu Keyboard", "F2", "Show/Hide on-screen keyboard")
        )
        self.menuView.addAction(self.actionUrduKeyboard)

        self.menuView.addSeparator()
        self.menuView.addAction(self.actionLineNumbers)
        self.menuView.addAction(self.actionWhitespace)
        self.menuView.addAction(self.actionRegionHighlight)

        self.menuFile.addAction(self.actionNew)
        self.menuFile.addAction(self.actionOpen)
        self.fileSectionSeparator = self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionOpenFolder)
        self.menuFile.addAction(self.actionCloseFolder)
        self.folderSectionSeparator = self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionSave)
        self.menuFile.addAction(self.actionSaveAs)
        self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionPreferences)
        self.menuFile.addAction(self.actionQuit)

        self.menuEdit.addAction(self.actionUndo)
        self.menuEdit.addAction(self.actionRedo)
        self.menuEdit.addSeparator()
        self.menuEdit.addAction(self.actionCut)
        self.menuEdit.addAction(self.actionCopy)
        self.menuEdit.addAction(self.actionPaste)
        self.menuEdit.addSeparator()
        self.menuEdit.addAction(self.actionSelectAll)
        self.menuEdit.addSeparator()
        self.menuEdit.addAction(self.actionFind)
        self.menuEdit.addAction(self.actionFindNext)
        self.menuEdit.addAction(self.actionFindPrev)
        self.menuEdit.addAction(self.actionReplace)
        self.menuEdit.addSeparator()
        self.menuEdit.addAction(self.actionGoto)
        self.menuEdit.addSeparator()
        self.menuEdit.addAction(self.actionNextError)
        self.menuEdit.addAction(self.actionPreviousError)

        self.menuFormat.addAction(self.actionWordWrap)
        self.menuFormat.addAction(self.actionSpellChecker)
        self.menuFormat.addAction(self.actionAssistMode)
        self.menuFormat.addAction(self.actionAutoEnveloping)
        self.menuFormat.addAction(self.actionProofread)
        self.menuHelp.addAction(self.actionAbout)

    # **************************************************************************
    def _buildToolBar(self, window: QMainWindow) -> None:
        """Create the Standard, Edit, View, and Format toolbars."""
        self.mainToolBar = _makeToolBar(window, "mainToolBar", "Standard")
        self.mainToolBar.addAction(self.actionNew)
        self.mainToolBar.addAction(self.actionOpen)
        self.mainToolBar.addAction(self.actionSave)

        self.editToolBar = _makeToolBar(window, "editToolBar", "Edit")
        self.editToolBar.addAction(self.actionUndo)
        self.editToolBar.addAction(self.actionRedo)
        self.editToolBar.addSeparator()
        self.editToolBar.addAction(self.actionCut)
        self.editToolBar.addAction(self.actionCopy)
        self.editToolBar.addAction(self.actionPaste)
        self.editToolBar.addSeparator()
        self.editToolBar.addAction(self.actionSelectAll)

        self.viewToolBar = _makeToolBar(window, "viewToolBar", "View")
        self.viewToolBar.addAction(self.actionLineNumbers)
        self.viewToolBar.addAction(self.actionWhitespace)
        self.viewToolBar.addAction(self.actionRegionHighlight)

        self.formatToolBar = _makeToolBar(window, "formatToolBar", "Format")
        self.formatToolBar.addAction(self.actionWordWrap)
        self.formatToolBar.addAction(self.actionSpellChecker)
        self.formatToolBar.addAction(self.actionAssistMode)
        self.formatToolBar.addAction(self.actionAutoEnveloping)
        self.formatToolBar.addAction(self.actionProofread)

    # **************************************************************************
    def _buildStatusBar(self, window: QMainWindow) -> None:
        """Create the status bar and its right-edge widgets.

        The position label reports the active editor's caret as Row:Column and
        opens the Goto dialog on a click; the icons report the active editor's
        spell-check and assist-mode state, and clicking one toggles its service
        through the matching menu action. They are permanent widgets, so a
        transient message on the left never covers them, and they start
        disabled because no document is open yet.
        """
        self.statusBar = QStatusBar(window)
        self.statusBar.setObjectName("statusBar")

        self.lblStats = ClickableLabel(self.statusBar)
        self.lblStats.setObjectName("lblStats")
        self.lblStats.setToolTip("Go to Line/Character")
        self.lblStats.setAccessibleName("Go to Line/Character")
        self.lblStats.setText(STATS_PLACEHOLDER)
        # A sunken frame reads the label as a recessed status indicator.
        self.lblStats.setFrameShape(QFrame.Shape.Panel)
        self.lblStats.setFrameShadow(QFrame.Shadow.Sunken)
        self.lblStats.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lblStats.setEnabled(False)

        self.iconSpellCheck = icon("spell-check")
        self.iconAssist = icon("assist")

        self.lblSpellCheck = ServiceIconLabel(self.statusBar)
        self.lblSpellCheck.setObjectName("lblSpellCheck")
        self.lblSpellCheck.setToolTip("Spell Check")
        self.lblSpellCheck.setAccessibleName("Spell Check")
        self.lblSpellCheck.setPixmap(servicePixmap(self.iconSpellCheck, False))
        self.lblSpellCheck.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lblSpellCheck.setEnabled(False)

        self.lblAssist = ServiceIconLabel(self.statusBar)
        self.lblAssist.setObjectName("lblAssist")
        self.lblAssist.setToolTip("Assist Mode")
        self.lblAssist.setAccessibleName("Assist Mode")
        self.lblAssist.setPixmap(servicePixmap(self.iconAssist, False))
        self.lblAssist.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lblAssist.setEnabled(False)

        self.statusBar.addPermanentWidget(self.lblStats)
        self.statusBar.addPermanentWidget(self.lblSpellCheck)
        self.statusBar.addPermanentWidget(self.lblAssist)
        window.setStatusBar(self.statusBar)
