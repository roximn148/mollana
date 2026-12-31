# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""Preferences: creation, repair, and persistence."""

# ******************************************************************************
import tomllib
from pathlib import Path

from mollana.infra.settings import (
    CONFIG_FILENAME,
    EditorConfig,
    EditorStyles,
    KeyboardConfig,
    LogLevels,
    MainConfig,
    RSettings,
    Themes,
    TomlLoader,
    TomlSource,
    _createConfigToml,
)


# ******************************************************************************
def test_createdDocumentCarriesEveryField() -> None:
    tdoc = _createConfigToml()
    assert set(tdoc["Main"].keys()) == set(MainConfig.model_fields)
    assert set(tdoc["Editor"].keys()) == set(EditorConfig.model_fields)
    assert set(tdoc["Keyboard"].keys()) == set(KeyboardConfig.model_fields)
    assert "Appearances" not in tdoc
    assert "RecentFolders = []" in tdoc.as_string()
    assert "ProjectBaseDirectory" not in tdoc.as_string()


# ******************************************************************************
def test_loaderCreatesMissingFile(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert source.tomlFile.is_file()
    assert isinstance(config["Main"], MainConfig)
    assert config["Main"].RecentMaxCount == 10
    assert config["Main"].RecentFoldersMaxCount == 10
    assert config["Main"].AutoSaveInterval == 5


# ******************************************************************************
def test_loaderRecoversFromCorruptToml(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text("[Main\n", encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].LogLevel is LogLevels.DEBUG
    assert config["Main"].RecentMaxCount == 10


# ******************************************************************************
def test_loaderDropsRecentFilesThatNoLongerExist(tmp_path: Path) -> None:
    present = tmp_path / "present.txt"
    present.write_text("x", encoding="utf-8")
    missing = tmp_path / "missing.txt"

    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        f'[Main]\nRecentFiles = ["{missing.as_posix()}", "{present.as_posix()}"]\n',
        encoding="utf-8",
    )
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].RecentFiles == [present]


# ******************************************************************************
def test_loaderDropsRecentFoldersThatNoLongerExist(tmp_path: Path) -> None:
    present = tmp_path / "present"
    present.mkdir()
    missing = tmp_path / "missing"

    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        f'[Main]\nRecentFolders = ["{missing.as_posix()}", "{present.as_posix()}"]\n',
        encoding="utf-8",
    )
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].RecentFolders == [present]


# ******************************************************************************
def test_saveWritesTheRecentFolders(tmp_path: Path) -> None:
    folder = tmp_path / "recent"
    folder.mkdir()

    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Main.RecentFolders = [folder]
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert data["Main"]["RecentFolders"] == [str(folder)]


# ******************************************************************************
def test_loaderResetsAnInvalidValueToItsDefault(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text('[Main]\nLogLevel = "LOUD"\n', encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].LogLevel is LogLevels.DEBUG


# ******************************************************************************
def test_loaderResetsAnOutOfRangeAutosaveInterval(tmp_path: Path) -> None:
    """The autosave interval caps at 60 minutes: a larger value resets to the default."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text("[Main]\nAutoSaveInterval = 90\n", encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].AutoSaveInterval == 5


# ******************************************************************************
def test_loaderAcceptsZeroAutosaveInterval(tmp_path: Path) -> None:
    """An autosave interval of 0 is valid: it turns the feature off."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text("[Main]\nAutoSaveInterval = 0\n", encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].AutoSaveInterval == 0


# ******************************************************************************
def test_loaderResetsANegativeAutosaveInterval(tmp_path: Path) -> None:
    """The autosave interval floors at 0: a negative value resets to the default."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text("[Main]\nAutoSaveInterval = -1\n", encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Main"].AutoSaveInterval == 5


# ******************************************************************************
def test_settingsLoadTheTomlValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        '[Main]\nRecentMaxCount = 7\nAutoSaveInterval = 15\nTheme = "Dark"\n',
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        assert settings.Main.RecentMaxCount == 7
        assert settings.Main.AutoSaveInterval == 15
        assert settings.Main.Theme is Themes.Dark


# ******************************************************************************
def test_saveWritesTheCurrentValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Main.RecentMaxCount = 5
        settings.Main.AutoSaveInterval = 15
        settings.Main.Theme = Themes.Dark
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert data["Main"]["RecentMaxCount"] == 5
    assert data["Main"]["AutoSaveInterval"] == 15
    assert data["Main"]["Theme"] == "Dark"


# ******************************************************************************
def test_saveCapsTheRecentListsToTheirMaxCounts(tmp_path: Path) -> None:
    """A save checks the recent lists against their max counts and caps them."""
    for i in range(5):
        (tmp_path / f"recent-{i}").write_text("x", encoding="utf-8")
    for i in range(3):
        (tmp_path / f"folder-{i}").mkdir()

    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Main.RecentMaxCount = 3
        settings.Main.RecentFiles = [tmp_path / f"recent-{i}" for i in range(5)]
        settings.Main.RecentFoldersMaxCount = 1
        settings.Main.RecentFolders = [tmp_path / f"folder-{i}" for i in range(3)]
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert data["Main"]["RecentFiles"] == [str(tmp_path / f"recent-{i}") for i in range(3)]
    assert data["Main"]["RecentFolders"] == [str(tmp_path / "folder-0")]
    # The in-memory lists are capped too, so memory and the file agree.
    assert len(settings.Main.RecentFiles) == 3
    assert len(settings.Main.RecentFolders) == 1


# ******************************************************************************
def test_saveRecreatesADeletedFile(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        source.tomlFile.unlink()
        settings.save()

    assert source.tomlFile.is_file()
    assert "Main" in tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))


# ******************************************************************************
def test_loaderResetsAnInvalidEditorFontValue(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text('[Editor]\nFontSize = "big"\n', encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Editor"].FontSize == 0.0
    assert config["Editor"].FontFamily == ""


# ******************************************************************************
def test_settingsLoadTheEditorFontValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        '[Editor]\nFontFamily = "Noto Naskh Arabic"\nFontSize = 18.0\n',
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        assert settings.Editor.FontFamily == "Noto Naskh Arabic"
        assert settings.Editor.FontSize == 18.0


# ******************************************************************************
def test_saveWritesTheEditorFontValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Editor.FontFamily = "Noto Naskh Arabic"
        settings.Editor.FontSize = 16.0
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert data["Editor"]["FontFamily"] == "Noto Naskh Arabic"
    assert data["Editor"]["FontSize"] == 16.0


# ******************************************************************************
def test_editorDefaults() -> None:
    config = EditorConfig()
    assert config.LineNumbers is True
    assert config.AutoEnveloping is True
    assert config.WordWrap is False
    assert config.Whitespace is True
    assert config.RegionWash is False
    assert config.AssistMode is False
    assert config.Style is EditorStyles.Plain


# ******************************************************************************
def test_settingsLoadTheEditorValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        "[Editor]\nLineNumbers = false\nAutoEnveloping = false\n"
        'WordWrap = false\nWhitespace = true\nRegionWash = false\n'
        'AssistMode = false\nStyle = "Notebook"\n',
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        assert settings.Editor.LineNumbers is False
        assert settings.Editor.AutoEnveloping is False
        assert settings.Editor.WordWrap is False
        assert settings.Editor.Whitespace is True
        assert settings.Editor.RegionWash is False
        assert settings.Editor.AssistMode is False
        assert settings.Editor.Style is EditorStyles.Notebook


# ******************************************************************************
def test_saveWritesTheEditorValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Editor.LineNumbers = False
        settings.Editor.AutoEnveloping = False
        settings.Editor.WordWrap = False
        settings.Editor.Whitespace = True
        settings.Editor.RegionWash = False
        settings.Editor.AssistMode = False
        settings.Editor.Style = EditorStyles.Notebook
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert data["Editor"]["LineNumbers"] is False
    assert data["Editor"]["AutoEnveloping"] is False
    assert data["Editor"]["WordWrap"] is False
    assert data["Editor"]["Whitespace"] is True
    assert data["Editor"]["RegionWash"] is False
    assert data["Editor"]["AssistMode"] is False
    assert data["Editor"]["Style"] == "Notebook"


# ******************************************************************************
def test_saveCommentsKeysMissingFromAnExistingFile(tmp_path: Path) -> None:
    """A key the file has never seen lands with its description comment, like a generated one."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text("[Editor]\nLineNumbers = true\n", encoding="utf-8")
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.save()
        settings.save()  # the second save must not duplicate what the first inserted

    lines = source.tomlFile.read_text(encoding="utf-8").splitlines()
    wrapLine = next(i for i, line in enumerate(lines) if line.startswith("WordWrap"))
    assert lines[wrapLine - 1] == (
        "# Wrap long lines at the window edge in every editor. Default is false"
    )
    assert lines[wrapLine] == "WordWrap = false"
    assert sum(1 for line in lines if line.startswith("# Wrap long lines")) == 1
    assert sum(1 for line in lines if line.startswith("WordWrap")) == 1


# ******************************************************************************
def test_loaderResetsAnInvalidEditorValue(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text('[Editor]\nLineNumbers = "yes"\nStyle = "Fancy"\n', encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Editor"].LineNumbers is True
    assert config["Editor"].AutoEnveloping is True
    assert config["Editor"].WordWrap is False
    assert config["Editor"].Style is EditorStyles.Plain


# ******************************************************************************
def test_loaderMigratesAppearancesFontValues(tmp_path: Path) -> None:
    """An old ``[Appearances]`` table's font choice lands in ``[Editor]`` on load."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        '[Appearances]\nFontFamily = "Noto Naskh Arabic"\nFontSize = 18.0\n',
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        assert settings.Editor.FontFamily == "Noto Naskh Arabic"
        assert settings.Editor.FontSize == 18.0


# ******************************************************************************
def test_migratedFontKeysLandCommentedInAnExistingEditorTable(tmp_path: Path) -> None:
    """Keys the migration inserts into an existing ``[Editor]`` carry their description."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        '[Appearances]\nFontFamily = "Noto Naskh Arabic"\nFontSize = 18.0\n'
        "[Editor]\nLineNumbers = true\n",
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.save()

    lines = source.tomlFile.read_text(encoding="utf-8").splitlines()
    familyLine = next(i for i, line in enumerate(lines) if line.startswith("FontFamily"))
    assert lines[familyLine - 1].startswith("# Editor typeface family")
    assert lines[familyLine] == 'FontFamily = "Noto Naskh Arabic"'
    sizeLine = next(i for i, line in enumerate(lines) if line.startswith("FontSize"))
    assert lines[sizeLine - 1].startswith("# Editor point size")
    assert lines[sizeLine] == "FontSize = 18.0"


# ******************************************************************************
def test_editorFontValuesWinOverAppearances(tmp_path: Path) -> None:
    """A hand-edited ``[Editor]`` keeps its own font values; migration never overrides."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        '[Appearances]\nFontFamily = "Old Font"\nFontSize = 30.0\n'
        '[Editor]\nFontFamily = "Editor Font"\nFontSize = 12.0\n',
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        assert settings.Editor.FontFamily == "Editor Font"
        assert settings.Editor.FontSize == 12.0


# ******************************************************************************
def test_saveDropsTheOldAppearancesTable(tmp_path: Path) -> None:
    """The migrated-away ``[Appearances]`` table leaves the file on the next save."""
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        '[Appearances]\nFontFamily = "Noto Naskh Arabic"\nFontSize = 16.0\n',
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert "Appearances" not in data
    assert data["Editor"]["FontFamily"] == "Noto Naskh Arabic"


# ******************************************************************************
def test_keyboardDefaultsToAlwaysOn() -> None:
    config = KeyboardConfig()
    assert config.LearnDlgKbdAlwaysOn is True


# ******************************************************************************
def test_settingsLoadTheKeyboardValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text(
        "[Keyboard]\nLearnDlgKbdAlwaysOn = false\n",
        encoding="utf-8",
    )
    with RSettings.change_config_sources(source):
        settings = RSettings()
        assert settings.Keyboard.LearnDlgKbdAlwaysOn is False


# ******************************************************************************
def test_saveWritesTheKeyboardValues(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    with RSettings.change_config_sources(source):
        settings = RSettings()
        settings.Keyboard.LearnDlgKbdAlwaysOn = False
        settings.save()

    data = tomllib.loads(source.tomlFile.read_text(encoding="utf-8"))
    assert data["Keyboard"]["LearnDlgKbdAlwaysOn"] is False


# ******************************************************************************
def test_loaderResetsAnInvalidKeyboardValue(tmp_path: Path) -> None:
    source = TomlSource(tomlFile=tmp_path / CONFIG_FILENAME)
    source.tomlFile.write_text('[Keyboard]\nLearnDlgKbdAlwaysOn = "big"\n', encoding="utf-8")
    config: dict = {}

    TomlLoader.populate_config(config, source)

    assert config["Keyboard"].LearnDlgKbdAlwaysOn is True


# ******************************************************************************
