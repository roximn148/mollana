# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The explorer container: the rooted folder's path field above its tree."""

# ******************************************************************************
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLineEdit, QTreeView

from mollana.ui.explorer import FileExplorer


# ******************************************************************************
def test_theFieldShowsTheRootsFullPath(qapp: QApplication, tmp_path: Path) -> None:
    root = tmp_path / "work"
    root.mkdir()

    explorer = FileExplorer()
    explorer.setRoot(root)

    field = explorer.findChild(QLineEdit, "txtFolderPath")
    assert field is not None
    assert field.text() == str(root)
    assert field.toolTip() == str(root)
    assert field.isReadOnly()
    assert not field.isHidden()


# ******************************************************************************
def test_theFieldIsVisibleOnlyWhileARootIsSet(qapp: QApplication, tmp_path: Path) -> None:
    explorer = FileExplorer()
    field = explorer.findChild(QLineEdit, "txtFolderPath")
    assert field is not None
    assert field.isHidden()

    explorer.setRoot(tmp_path)
    assert not field.isHidden()

    explorer.setRoot(None)
    assert field.isHidden()


# ******************************************************************************
def test_theLayoutUsesTightMargins(qapp: QApplication) -> None:
    explorer = FileExplorer()
    layout = explorer.layout()
    assert layout is not None
    margins = layout.contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (2, 2, 0, 0)
    assert layout.spacing() == 2


# ******************************************************************************
def test_theFieldSitsAboveTheTree(qapp: QApplication) -> None:
    explorer = FileExplorer()
    field = explorer.findChild(QLineEdit, "txtFolderPath")
    tree = explorer.findChild(QTreeView)
    assert field is not None
    assert tree is not None
    layout = explorer.layout()
    assert layout is not None
    assert layout.indexOf(field) < layout.indexOf(tree)
