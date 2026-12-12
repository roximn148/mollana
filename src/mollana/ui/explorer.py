# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""A file tree over any folder.

The widget shows whichever folder the user opened and never decides anything
about sessions; it only lists what is there. A read-only field above the tree
names the rooted folder by its full path, ready for the user to select and
copy; it mirrors the root, so it hides when there is none.
"""

# ******************************************************************************
from pathlib import Path

from PySide6.QtCore import QDir, QModelIndex, Signal
from PySide6.QtWidgets import QFileSystemModel, QLineEdit, QTreeView, QVBoxLayout, QWidget

# ******************************************************************************
HIDDEN_COLUMNS: tuple[int, ...] = (1, 2, 3)
"""Size, type, and date columns, hidden to leave a single name column."""


# ******************************************************************************
class FileExplorer(QWidget):
    """The rooted folder's path above a tree that reports double-clicked files."""

    fileActivated = Signal(str)
    """Emitted with the absolute path of a double-clicked file."""

    # **************************************************************************
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pathField = QLineEdit(self)
        self._pathField.setObjectName("txtFolderPath")
        self._pathField.setReadOnly(True)
        self._pathField.hide()

        self._tree = QTreeView(self)
        self._model = QFileSystemModel(self)
        self._model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot)
        self._model.setReadOnly(True)
        self._tree.setModel(self._model)
        self._tree.setHeaderHidden(True)
        self._tree.setUniformRowHeights(True)
        self._tree.setAnimated(False)
        for column in HIDDEN_COLUMNS:
            self._tree.hideColumn(column)
        self._tree.doubleClicked.connect(self.onDoubleClicked)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self._pathField)
        layout.addWidget(self._tree)

    # **************************************************************************
    @property
    def fileModel(self) -> QFileSystemModel:
        """The filesystem model behind the view."""
        return self._model

    # **************************************************************************
    def setRoot(self, root: Path | str | None) -> None:
        """Show ``root`` as the top of the tree, or nothing when ``None``.

        The path field mirrors the root: it carries the full path while one
        is set, and hides when there is none.
        """
        if root is None:
            self._tree.setRootIndex(QModelIndex())
            self._pathField.hide()
            return
        path = str(root)
        self._model.setRootPath(path)
        self._tree.setRootIndex(self._model.index(path))
        self._pathField.setText(path)
        self._pathField.setToolTip(path)
        self._pathField.show()

    # **************************************************************************
    def root(self) -> Path | None:
        """The folder currently shown at the top of the tree."""
        path = self._model.filePath(self._tree.rootIndex())
        return Path(path) if path else None

    # **************************************************************************
    def onDoubleClicked(self, index: QModelIndex) -> None:
        """Report a double-clicked file; folders expand as usual."""
        if index.isValid() and not self._model.isDir(index):
            self.fileActivated.emit(self._model.filePath(index))


# ******************************************************************************
