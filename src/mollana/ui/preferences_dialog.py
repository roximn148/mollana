# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The preferences dialog: the app-wide home of every setting.

The dialog seeds its fields from the settled preferences and edits them:
OK writes the fields back, saves them, and closes; Cancel discards. The
window applies what the dialog settles to the running app (theme, typeface,
editor switches, and log level — see ``MainWindow._applyPreferences``).
"""

# ******************************************************************************
from pydantic import BaseModel
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QSpinBox,
    QVBoxLayout,
)

from mollana.infra.logging import getLogger
from mollana.infra.settings import EditorStyles, LogLevels, MainConfig, RSettings, Themes
from mollana.ui.fonts import resolveTypeface


# ******************************************************************************
def _settingLimits(model: type[BaseModel], fieldName: str) -> tuple[int, int]:
    """The ``(minimum, maximum)`` spin range ``model`` defines for ``fieldName``.

    Pydantic keeps a field's constraints in its metadata — ``Gt``/``Ge``
    bound the minimum (``Gt(0)`` on an integer means one), ``Le`` the
    maximum — so the dialog's spin boxes read their ranges from the model
    instead of repeating its numbers.
    """
    minimum = 1
    maximum: int | None = None
    for constraint in model.model_fields[fieldName].metadata:
        gt = getattr(constraint, "gt", None)
        ge = getattr(constraint, "ge", None)
        le = getattr(constraint, "le", None)
        if gt is not None:
            minimum = max(minimum, gt + 1)
        if ge is not None:
            minimum = max(minimum, ge)
        if le is not None:
            maximum = le if maximum is None else min(maximum, le)
    if maximum is None:
        # Every field the dialog exposes defines an upper bound; a missing
        # one falls back to the spin's own default rather than crashing.
        getLogger("ui").warning(f"Settings field {fieldName} defines no upper bound")
        maximum = 99
    return minimum, maximum


# ******************************************************************************
class PreferencesDialog(QDialog):
    """Edits the application's settings; OK writes back and saves."""

    # **************************************************************************
    def __init__(self, settings: RSettings, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("preferencesDialog")
        self.setWindowTitle("Preferences")
        self._settings = settings
        self._build()
        self._seed()

    # **************************************************************************
    def _build(self) -> None:
        """Lay out the sections and the buttons."""
        layout = QVBoxLayout(self)

        application = QGroupBox("Application", self)
        applicationForm = QFormLayout(application)
        self._theme = QComboBox(application)
        self._theme.setObjectName("fieldTheme")
        self._theme.addItems([theme.value for theme in Themes])
        self._logLevel = QComboBox(application)
        self._logLevel.setObjectName("fieldLogLevel")
        self._logLevel.addItems([level.value for level in LogLevels])
        self._recentMaxCount = QSpinBox(application)
        self._recentMaxCount.setObjectName("fieldRecentMaxCount")
        self._recentMaxCount.setRange(*_settingLimits(MainConfig, "RecentMaxCount"))
        self._recentFoldersMaxCount = QSpinBox(application)
        self._recentFoldersMaxCount.setObjectName("fieldRecentFoldersMaxCount")
        self._recentFoldersMaxCount.setRange(*_settingLimits(MainConfig, "RecentFoldersMaxCount"))
        self._autoSaveInterval = QSpinBox(application)
        self._autoSaveInterval.setObjectName("fieldAutoSaveInterval")
        self._autoSaveInterval.setRange(*_settingLimits(MainConfig, "AutoSaveInterval"))
        self._autoSaveInterval.setSuffix(" min")
        self._learnDlgKeyboard = QCheckBox(application)
        self._learnDlgKeyboard.setObjectName("fieldLearnDlgKeyboard")
        self._learnDlgKeyboard.setText("Show the on-screen keyboard in the Add Word dialog")
        applicationForm.addRow("Theme", self._theme)
        applicationForm.addRow("Log level", self._logLevel)
        applicationForm.addRow("Recent Files Limit", self._recentMaxCount)
        applicationForm.addRow("Recent Folders Limit", self._recentFoldersMaxCount)
        applicationForm.addRow("Autosave Interval", self._autoSaveInterval)
        applicationForm.addRow(self._learnDlgKeyboard)
        layout.addWidget(application)

        editor = QGroupBox("Editor", self)
        editorForm = QFormLayout(editor)
        self._editorStyle = QComboBox(editor)
        self._editorStyle.setObjectName("fieldEditorStyle")
        self._editorStyle.addItems([style.value for style in EditorStyles])
        editorForm.addRow("Style", self._editorStyle)
        self._fontFamily = QComboBox(editor)
        self._fontFamily.setObjectName("fieldFontFamily")
        self._fontFamily.addItems(sorted(set(QFontDatabase.families())))
        editorForm.addRow("Font Family", self._fontFamily)
        self._fontSize = QSpinBox(editor)
        self._fontSize.setObjectName("fieldFontSize")
        self._fontSize.setRange(4, 72)
        self._fontSize.setSuffix(" pt")
        editorForm.addRow("Font Size", self._fontSize)
        self._lineNumbers = QCheckBox(editor)
        self._lineNumbers.setObjectName("fieldLineNumbers")
        self._lineNumbers.setText("Show the line-number gutter")
        editorForm.addRow(self._lineNumbers)
        self._regionWash = QCheckBox(editor)
        self._regionWash.setObjectName("fieldRegionWash")
        self._regionWash.setText("Show the region highlight")
        editorForm.addRow(self._regionWash)
        self._autoEnveloping = QCheckBox(editor)
        self._autoEnveloping.setObjectName("fieldAutoEnveloping")
        self._autoEnveloping.setText("Envelope a selection by typing its surrounding character")
        editorForm.addRow(self._autoEnveloping)
        self._wordWrap = QCheckBox(editor)
        self._wordWrap.setObjectName("fieldWordWrap")
        self._wordWrap.setText("Wrap long lines at the window edge")
        editorForm.addRow(self._wordWrap)
        self._whitespace = QCheckBox(editor)
        self._whitespace.setObjectName("fieldWhitespace")
        self._whitespace.setText("Show whitespace marks")
        editorForm.addRow(self._whitespace)
        self._assistMode = QCheckBox(editor)
        self._assistMode.setObjectName("fieldAssistMode")
        self._assistMode.setText("Enable Assist Mode (real-time roman substitution)")
        editorForm.addRow(self._assistMode)
        layout.addWidget(editor)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # **************************************************************************
    def _seed(self) -> None:
        """Fill the fields from the settled preferences."""
        settings = self._settings
        self._theme.setCurrentText(settings.Main.Theme.value)

        family, size = resolveTypeface(settings.Editor)
        if self._fontFamily.findText(family) < 0:
            self._fontFamily.insertItem(0, family)
        self._fontFamily.setCurrentText(family)
        self._fontSize.setValue(int(size))

        self._editorStyle.setCurrentText(settings.Editor.Style.value)
        self._lineNumbers.setChecked(settings.Editor.LineNumbers)
        self._regionWash.setChecked(settings.Editor.RegionWash)
        self._autoEnveloping.setChecked(settings.Editor.AutoEnveloping)
        self._wordWrap.setChecked(settings.Editor.WordWrap)
        self._whitespace.setChecked(settings.Editor.Whitespace)
        self._assistMode.setChecked(settings.Editor.AssistMode)

        self._logLevel.setCurrentText(settings.Main.LogLevel.value)
        self._recentMaxCount.setValue(settings.Main.RecentMaxCount)
        self._recentFoldersMaxCount.setValue(settings.Main.RecentFoldersMaxCount)
        self._autoSaveInterval.setValue(settings.Main.AutoSaveInterval)
        self._learnDlgKeyboard.setChecked(settings.Keyboard.LearnDlgKbdAlwaysOn)

    # **************************************************************************
    def accept(self) -> None:
        """Write the fields back and save."""
        settings = self._settings
        settings.Main.Theme = Themes(self._theme.currentText())
        settings.Main.LogLevel = LogLevels(self._logLevel.currentText())
        settings.Main.RecentMaxCount = self._recentMaxCount.value()
        settings.Main.RecentFoldersMaxCount = self._recentFoldersMaxCount.value()
        settings.Main.AutoSaveInterval = self._autoSaveInterval.value()
        settings.Editor.FontFamily = self._fontFamily.currentText()
        settings.Editor.FontSize = float(self._fontSize.value())
        settings.Editor.Style = EditorStyles(self._editorStyle.currentText())
        settings.Editor.LineNumbers = self._lineNumbers.isChecked()
        settings.Editor.RegionWash = self._regionWash.isChecked()
        settings.Editor.AutoEnveloping = self._autoEnveloping.isChecked()
        settings.Editor.WordWrap = self._wordWrap.isChecked()
        settings.Editor.Whitespace = self._whitespace.isChecked()
        settings.Editor.AssistMode = self._assistMode.isChecked()
        settings.Keyboard.LearnDlgKbdAlwaysOn = self._learnDlgKeyboard.isChecked()
        try:
            settings.save()
        except OSError as error:
            getLogger("ui").warning("Cannot save preferences: %s", error)
        super().accept()
