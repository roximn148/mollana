# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""The preferences dialog: seeding, write-back, and the window's live apply."""

# ******************************************************************************
import logging
import tomllib
from pathlib import Path

import pytest
from pyraya import EditorStyle
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QSpinBox,
    QStyleFactory,
)

from mollana.editor.dictionaries import DictionaryStore
from mollana.editor.session import Session
from mollana.infra import logging as appLogging
from mollana.infra.settings import EditorStyles, LogLevels, RSettings, Themes, TomlSource
from mollana.ui.fonts import EDITOR_FONT_SIZE, resolveTypeface
from mollana.ui.mainwindow import MainWindow
from mollana.ui.preferences_dialog import PreferencesDialog
from mollana.ui.theme import THEMES


# ******************************************************************************
class FakePreferencesDialog:
    """Stands in for the dialog: accepts (or not) like the real one."""

    created: list["FakePreferencesDialog"] = []
    accepted: bool = True

    def __init__(self, settings: RSettings, parent: object = None) -> None:
        self.settings = settings
        FakePreferencesDialog.created.append(self)

    def exec(self) -> int:  # noqa: A003 - mirrors QDialog.exec
        if type(self).accepted:
            return QDialog.DialogCode.Accepted
        return QDialog.DialogCode.Rejected


# ******************************************************************************
@pytest.fixture(autouse=True)
def fakePreferencesDialog(monkeypatch: pytest.MonkeyPatch) -> None:
    """No modal dialog offscreen: the preferences action gets a stand-in."""
    import mollana.ui.mainwindow as mainwindow

    FakePreferencesDialog.created.clear()
    FakePreferencesDialog.accepted = True
    monkeypatch.setattr(mainwindow, "PreferencesDialog", FakePreferencesDialog)


# ******************************************************************************
def _window(tmp_path: Path, settings: RSettings) -> MainWindow:
    """Build a window against the test store and the given preferences."""
    store = DictionaryStore(tmp_path / "dictionaries")
    store.ensureDefault()
    return MainWindow(Session(), store, settings)


# ******************************************************************************
def test_dialogGroupsItsFields(qapp: QApplication, tmp_path: Path) -> None:
    """Application carries theme, log level, and the keyboard option; the
    Editor group carries the typeface, size, style, and every editor
    toggle, assist mode included."""
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        dialog = PreferencesDialog(settings)
        try:
            groups = {group.title(): group for group in dialog.findChildren(QGroupBox)}
            assert set(groups) == {"Application", "Editor"}
            application = groups["Application"]
            assert application.findChild(QComboBox, "fieldTheme") is not None
            assert application.findChild(QComboBox, "fieldLogLevel") is not None
            assert application.findChild(QSpinBox, "fieldRecentMaxCount") is not None
            assert application.findChild(QSpinBox, "fieldRecentFoldersMaxCount") is not None
            assert application.findChild(QSpinBox, "fieldAutoSaveInterval") is not None
            assert application.findChild(QCheckBox, "fieldLearnDlgKeyboard") is not None
            editor = groups["Editor"]
            assert editor.findChild(QComboBox, "fieldEditorStyle") is not None
            assert editor.findChild(QComboBox, "fieldFontFamily") is not None
            assert editor.findChild(QSpinBox, "fieldFontSize") is not None
            for name in (
                "fieldLineNumbers",
                "fieldRegionWash",
                "fieldAutoEnveloping",
                "fieldWordWrap",
                "fieldWhitespace",
                "fieldAssistMode",
            ):
                assert editor.findChild(QCheckBox, name) is not None, name
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_dialogSeedsFromSettings(qapp: QApplication, tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Main.Theme = Themes.Dark
        settings.Main.LogLevel = LogLevels.WARNING
        settings.Editor.FontFamily = "Noto Nastaliq Urdu"
        settings.Editor.FontSize = 18.0
        settings.Keyboard.LearnDlgKbdAlwaysOn = False
        settings.Main.RecentMaxCount = 7
        settings.Main.RecentFoldersMaxCount = 3
        settings.Main.AutoSaveInterval = 15
        settings.Editor.LineNumbers = False
        settings.Editor.AutoEnveloping = False
        settings.Editor.WordWrap = False
        settings.Editor.Whitespace = True
        settings.Editor.RegionWash = False
        settings.Editor.AssistMode = False
        settings.Editor.Style = EditorStyles.Notebook

        dialog = PreferencesDialog(settings)
        try:
            assert dialog.windowTitle() == "Preferences"
            themeCombo = dialog.findChild(QComboBox, "fieldTheme")
            assert themeCombo is not None
            assert themeCombo.currentText() == "Dark"
            logCombo = dialog.findChild(QComboBox, "fieldLogLevel")
            assert logCombo is not None
            assert logCombo.currentText() == "WARNING"
            familyCombo = dialog.findChild(QComboBox, "fieldFontFamily")
            assert familyCombo is not None
            assert familyCombo.currentText() == resolveTypeface(settings.Editor)[0]
            sizeSpin = dialog.findChild(QSpinBox, "fieldFontSize")
            assert sizeSpin is not None
            assert sizeSpin.value() == 18
            learnCheck = dialog.findChild(QCheckBox, "fieldLearnDlgKeyboard")
            assert learnCheck is not None
            assert learnCheck.isChecked() is False
            # The spins take their ranges from the settings model's limits.
            recentMaxSpin = dialog.findChild(QSpinBox, "fieldRecentMaxCount")
            assert recentMaxSpin is not None
            assert recentMaxSpin.value() == 7
            assert (recentMaxSpin.minimum(), recentMaxSpin.maximum()) == (1, 25)
            recentFoldersSpin = dialog.findChild(QSpinBox, "fieldRecentFoldersMaxCount")
            assert recentFoldersSpin is not None
            assert recentFoldersSpin.value() == 3
            assert (recentFoldersSpin.minimum(), recentFoldersSpin.maximum()) == (1, 25)
            autoSaveSpin = dialog.findChild(QSpinBox, "fieldAutoSaveInterval")
            assert autoSaveSpin is not None
            assert autoSaveSpin.value() == 15
            assert (autoSaveSpin.minimum(), autoSaveSpin.maximum()) == (0, 60)
            assert autoSaveSpin.suffix() == " min"
            lineNumbersCheck = dialog.findChild(QCheckBox, "fieldLineNumbers")
            assert lineNumbersCheck is not None
            assert lineNumbersCheck.isChecked() is False
            regionWashCheck = dialog.findChild(QCheckBox, "fieldRegionWash")
            assert regionWashCheck is not None
            assert regionWashCheck.isChecked() is False
            styleCombo = dialog.findChild(QComboBox, "fieldEditorStyle")
            assert styleCombo is not None
            assert [styleCombo.itemText(i) for i in range(styleCombo.count())] == [
                "Plain",
                "Notebook",
            ]
            assert styleCombo.currentText() == "Notebook"
            autoEnvelopingCheck = dialog.findChild(QCheckBox, "fieldAutoEnveloping")
            assert autoEnvelopingCheck is not None
            assert autoEnvelopingCheck.isChecked() is False
            wordWrapCheck = dialog.findChild(QCheckBox, "fieldWordWrap")
            assert wordWrapCheck is not None
            assert wordWrapCheck.isChecked() is False
            whitespaceCheck = dialog.findChild(QCheckBox, "fieldWhitespace")
            assert whitespaceCheck is not None
            assert whitespaceCheck.isChecked() is True
            assistCheck = dialog.findChild(QCheckBox, "fieldAssistMode")
            assert assistCheck is not None
            assert assistCheck.isChecked() is False
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_dialogSeedsAutomaticSize(qapp: QApplication, tmp_path: Path) -> None:
    """A zero size means automatic: the spin shows PyRaya's default."""
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        dialog = PreferencesDialog(settings)
        try:
            sizeSpin = dialog.findChild(QSpinBox, "fieldFontSize")
            assert sizeSpin is not None
            assert sizeSpin.value() == int(EDITOR_FONT_SIZE)
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_dialogSeedsTheEffectiveTypeface(qapp: QApplication, tmp_path: Path) -> None:
    """An empty family means automatic: the field shows the resolved family."""
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        dialog = PreferencesDialog(settings)
        try:
            familyCombo = dialog.findChild(QComboBox, "fieldFontFamily")
            assert familyCombo is not None
            assert familyCombo.currentText() == resolveTypeface(settings.Editor)[0]
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_okWritesBackAndSaves(qapp: QApplication, tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        dialog = PreferencesDialog(settings)
        try:
            themeCombo = dialog.findChild(QComboBox, "fieldTheme")
            assert themeCombo is not None
            themeCombo.setCurrentText("HighContrast")
            logCombo = dialog.findChild(QComboBox, "fieldLogLevel")
            assert logCombo is not None
            logCombo.setCurrentText("CRITICAL")
            familyCombo = dialog.findChild(QComboBox, "fieldFontFamily")
            assert familyCombo is not None
            family = familyCombo.currentText()
            sizeSpin = dialog.findChild(QSpinBox, "fieldFontSize")
            assert sizeSpin is not None
            sizeSpin.setValue(30)
            learnCheck = dialog.findChild(QCheckBox, "fieldLearnDlgKeyboard")
            assert learnCheck is not None
            learnCheck.setChecked(False)
            recentMaxSpin = dialog.findChild(QSpinBox, "fieldRecentMaxCount")
            assert recentMaxSpin is not None
            recentMaxSpin.setValue(20)
            recentFoldersSpin = dialog.findChild(QSpinBox, "fieldRecentFoldersMaxCount")
            assert recentFoldersSpin is not None
            recentFoldersSpin.setValue(5)
            autoSaveSpin = dialog.findChild(QSpinBox, "fieldAutoSaveInterval")
            assert autoSaveSpin is not None
            autoSaveSpin.setValue(30)
            lineNumbersCheck = dialog.findChild(QCheckBox, "fieldLineNumbers")
            assert lineNumbersCheck is not None
            lineNumbersCheck.setChecked(False)
            regionWashCheck = dialog.findChild(QCheckBox, "fieldRegionWash")
            assert regionWashCheck is not None
            regionWashCheck.setChecked(False)
            styleCombo = dialog.findChild(QComboBox, "fieldEditorStyle")
            assert styleCombo is not None
            styleCombo.setCurrentText("Notebook")
            autoEnvelopingCheck = dialog.findChild(QCheckBox, "fieldAutoEnveloping")
            assert autoEnvelopingCheck is not None
            autoEnvelopingCheck.setChecked(False)
            wordWrapCheck = dialog.findChild(QCheckBox, "fieldWordWrap")
            assert wordWrapCheck is not None
            wordWrapCheck.setChecked(False)
            whitespaceCheck = dialog.findChild(QCheckBox, "fieldWhitespace")
            assert whitespaceCheck is not None
            whitespaceCheck.setChecked(True)
            assistCheck = dialog.findChild(QCheckBox, "fieldAssistMode")
            assert assistCheck is not None
            assistCheck.setChecked(False)

            dialog.accept()

            assert dialog.result() == QDialog.DialogCode.Accepted
            assert settings.Main.Theme is Themes.HighContrast
            assert settings.Main.LogLevel is LogLevels.CRITICAL
            assert settings.Editor.FontFamily == family
            assert settings.Editor.FontSize == 30.0
            assert settings.Keyboard.LearnDlgKbdAlwaysOn is False
            assert settings.Main.RecentMaxCount == 20
            assert settings.Main.RecentFoldersMaxCount == 5
            assert settings.Main.AutoSaveInterval == 30
            assert settings.Editor.LineNumbers is False
            assert settings.Editor.AutoEnveloping is False
            assert settings.Editor.WordWrap is False
            assert settings.Editor.Whitespace is True
            assert settings.Editor.RegionWash is False
            assert settings.Editor.AssistMode is False
            assert settings.Editor.Style is EditorStyles.Notebook
            data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
            assert data["Main"]["Theme"] == "HighContrast"
            assert data["Main"]["RecentMaxCount"] == 20
            assert data["Main"]["RecentFoldersMaxCount"] == 5
            assert data["Main"]["AutoSaveInterval"] == 30
            assert data["Editor"]["LineNumbers"] is False
            assert data["Editor"]["AutoEnveloping"] is False
            assert data["Editor"]["WordWrap"] is False
            assert data["Editor"]["Whitespace"] is True
            assert data["Editor"]["RegionWash"] is False
            assert data["Editor"]["AssistMode"] is False
            assert data["Editor"]["Style"] == "Notebook"
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_okCapsTheRecentListsBeforeSaving(qapp: QApplication, tmp_path: Path) -> None:
    """Settling a smaller recent limit caps the persisted list in the same save."""
    for i in range(5):
        (tmp_path / f"recent-{i}").write_text("x", encoding="utf-8")

    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Main.RecentFiles = [tmp_path / f"recent-{i}" for i in range(5)]
        dialog = PreferencesDialog(settings)
        try:
            recentMaxSpin = dialog.findChild(QSpinBox, "fieldRecentMaxCount")
            assert recentMaxSpin is not None
            recentMaxSpin.setValue(2)
            dialog.accept()

            data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
            assert data["Main"]["RecentMaxCount"] == 2
            assert data["Main"]["RecentFiles"] == [
                str(tmp_path / "recent-0"),
                str(tmp_path / "recent-1"),
            ]
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_cancelLeavesSettingsUntouched(qapp: QApplication, tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        dialog = PreferencesDialog(settings)
        try:
            themeCombo = dialog.findChild(QComboBox, "fieldTheme")
            assert themeCombo is not None
            themeCombo.setCurrentText("HighContrast")
            dialog.reject()
            assert dialog.result() == QDialog.DialogCode.Rejected
            assert settings.Main.Theme is Themes.Light
            data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
            assert data["Main"]["Theme"] == "Light"
        finally:
            dialog.deleteLater()


# ******************************************************************************
def test_preferencesActionOpensTheDialog(qapp: QApplication, tmp_path: Path) -> None:
    # Rejected on purpose: this test watches the open, not the apply — an
    # accepted stand-in would repaint the session's palette and leak it.
    FakePreferencesDialog.accepted = False
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        window = _window(tmp_path, settings)
        try:
            window.ui.actionPreferences.trigger()
            assert len(FakePreferencesDialog.created) == 1
            assert FakePreferencesDialog.created[0].settings is window.settings
        finally:
            window.close()
            window.deleteLater()


# ******************************************************************************
def test_startupSeedsTheEditorView(qapp: QApplication, tmp_path: Path) -> None:
    """A new editor opens on what the file says: the region wash and the
    editor style seed the widget, like the line numbers."""
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Editor.RegionWash = False
        settings.Editor.WordWrap = False
        settings.Editor.Style = EditorStyles.Notebook
        window = _window(tmp_path, settings)
        try:
            window.onNew()
            editor = window.ui.tbwEditors.activeEditor()
            assert editor is not None
            assert editor.isRegionWashEnabled() is False
            assert editor.editorStyle() is EditorStyle.Notebook
            assert editor.isGutterEnabled() is True
            assert editor.isAutoWrapEnabled() is True
            assert editor.isLineWrapEnabled() is False
        finally:
            window.close()
            window.deleteLater()


# ******************************************************************************
def test_acceptedPreferencesApplyLive(qapp: QApplication, tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        window = _window(tmp_path, settings)
        originalPalette = qapp.palette()
        originalStyle = qapp.style().objectName()
        originalLevel = appLogging.getLogger().level
        try:
            window.onNew()
            settings.Main.Theme = Themes.Dark
            settings.Main.LogLevel = LogLevels.WARNING
            settings.Editor.FontSize = 24.0
            settings.Editor.LineNumbers = False
            settings.Editor.AutoEnveloping = False
            settings.Editor.WordWrap = False
            settings.Editor.RegionWash = False
            settings.Editor.AssistMode = False
            settings.Editor.Style = EditorStyles.Notebook
            settings.Main.RecentMaxCount = 3
            settings.Main.RecentFoldersMaxCount = 2
            settings.Main.AutoSaveInterval = 10
            window.ui.actionPreferences.trigger()

            assert (
                qapp.palette().color(QPalette.ColorRole.Window)
                == THEMES[Themes.Dark].colors[QPalette.ColorRole.Window]
            )
            assert appLogging.getLogger().level == logging.WARNING
            editor = window.ui.tbwEditors.activeEditor()
            assert editor is not None
            assert editor.font().pointSizeF() == 24.0
            # The line-number and auto-enveloping preferences apply live too:
            # the editors follow the settled setting without a restart.
            assert not editor.isGutterEnabled()
            assert not editor.isAutoWrapEnabled()
            # Word wrap settles live through its action, like its siblings.
            assert not editor.isLineWrapEnabled()
            assert not window.ui.actionWordWrap.isChecked()
            # The region wash and the editor style apply live as well — both
            # are view-only switches PyRaya settles without an undo step.
            # The region wash settles through its action, like word wrap.
            assert editor.isRegionWashEnabled() is False
            assert not window.ui.actionRegionHighlight.isChecked()
            assert editor.editorStyle() is EditorStyle.Notebook
            assert not window.ui.actionLineNumbers.isChecked()
            assert not window.ui.actionAutoEnveloping.isChecked()
            # Assist mode settles through its action, like its siblings.
            assert not window.ui.actionAssistMode.isChecked()
            assert not editor.isAssistEnabled()
            # The autosave timer reschedules, and the recent lists take the
            # new limits without a restart.
            assert window.autoSaveTimer.interval() == 10 * 60_000
            assert window.recent.limit == 3
            assert window.recentFolders.limit == 2
            # An interval of 0 turns autosave off: the timer stops.
            settings.Main.AutoSaveInterval = 0
            window.ui.actionPreferences.trigger()
            assert not window.autoSaveTimer.isActive()
        finally:
            qapp.setPalette(originalPalette)
            qapp.setStyle(QStyleFactory.create(originalStyle))
            appLogging.getLogger().setLevel(originalLevel)
            window.close()
            window.deleteLater()


# ******************************************************************************
def test_rejectedPreferencesDoNotApply(qapp: QApplication, tmp_path: Path) -> None:
    FakePreferencesDialog.accepted = False
    source = TomlSource(tomlFile=tmp_path / "preferences.toml")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        window = _window(tmp_path, settings)
        originalLevel = appLogging.getLogger().level
        try:
            settings.Main.LogLevel = LogLevels.CRITICAL
            window.ui.actionPreferences.trigger()
            assert appLogging.getLogger().level != logging.CRITICAL
        finally:
            appLogging.getLogger().setLevel(originalLevel)
            window.close()
            window.deleteLater()
