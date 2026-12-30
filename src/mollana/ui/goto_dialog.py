# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The Goto dialog: one field for a line, a line:column, or a :column.

The dialog is a field and two buttons; parsing and clamping belong to
:mod:`mollana.editor.navigation`, so the raw text travels back to the caller
untouched and an unparseable entry is the caller's no-op to make.
"""

# ******************************************************************************
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)


# ******************************************************************************
class GotoDialog(QDialog):
    """Asks for the position the caret should move to."""

    # **************************************************************************
    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the dialog.

        Args:
            parent: The parent widget.
        """
        super().__init__(parent)
        self.setObjectName("gotoDialog")
        self.setWindowTitle("Goto Line/Character")

        self.editTarget = QLineEdit(self)
        self.editTarget.setObjectName("editTarget")
        self.editTarget.setPlaceholderText("e.g. 12, 12:5, or :5")
        # Enter in the field is the OK button.
        self.editTarget.returnPressed.connect(self.accept)

        self.buttonBox = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self
        )
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.editTarget)
        layout.addWidget(self.buttonBox)

        # The dialog opens twice as wide as its contents need, at the
        # natural height.
        hint = self.sizeHint()
        self.resize(hint.width() * 2, hint.height())

    # **************************************************************************
    def targetText(self) -> str:
        """The raw text the field holds, for the navigation grammar to parse."""
        return self.editTarget.text()
