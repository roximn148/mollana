# ******************************************************************************
# Copyright (c) 2026 RoXimn <roximn148@gmail.com>
# This source code is licensed under the MIT license found in the
# LICENSE.txt file in the root directory of this source tree.
# ******************************************************************************

"""Application-wide settings, persisted as a TOML file.

Preferences are modelled with pydantic through confz. Every field has a default:
a missing or corrupt file is recreated, and individual invalid values are reset
to their defaults on load.
"""

# ******************************************************************************
import logging
from dataclasses import dataclass
from enum import auto
from pathlib import Path, PurePath
from typing import Any, cast

import tomlkit
from confz import BaseConfig, ConfigSource
from confz.loaders import Loader, register_loader
from pydantic import BaseModel, DirectoryPath, Field, FilePath, PositiveInt, ValidationError
from pydantic.fields import FieldInfo
from strenum import StrEnum
from tomlkit.exceptions import ConvertError, TOMLKitError
from tomlkit.items import String, Table

from mollana.infra import paths
from mollana.infra.meta import Rx


# ******************************************************************************
class LogLevels(StrEnum):
    """Python log levels."""

    CRITICAL = auto()
    WARNING = auto()
    INFO = auto()
    DEBUG = auto()


# ******************************************************************************
class Themes(StrEnum):
    """Application themes."""

    Light = auto()
    Dark = auto()
    HighContrast = auto()


# ******************************************************************************
class EditorStyles(StrEnum):
    """Editor style options, persisted in the ``[Editor]`` table.

    A mirror of PyRaya's ``EditorStyle``, which the settings layer must not
    import (infra stays Qt-free); the UI reaches PyRaya's enum by member name.
    Both are closed sets fixed at PyRaya design time.
    """

    Plain = auto()
    Notebook = auto()


# ******************************************************************************
class MainConfig(BaseModel):
    """Main configuration options."""

    LogLevel: LogLevels = Field(
        default=LogLevels.DEBUG,
        description=f"Verbosity of the log output ({'|'.join(LogLevels)}). Default is DEBUG",
    )
    Theme: Themes = Field(
        default=Themes.Light,
        description=f"Application theme ({'|'.join(Themes)}). Default is Light",
    )
    RecentMaxCount: PositiveInt = Field(
        default=10,
        le=25,
        description="Maximum number of recent files to keep track of [1 - 25]. Default is 10",
    )
    RecentFiles: list[FilePath] = Field(
        default_factory=list,
        description="List of recent files",
    )
    RecentFoldersMaxCount: PositiveInt = Field(
        default=10,
        le=25,
        description="Maximum number of recent folders to keep track of [1 - 25]. Default is 10",
    )
    RecentFolders: list[DirectoryPath] = Field(
        default_factory=list,
        description="List of recent folders",
    )
    AutoSaveInterval: int = Field(
        default=5,
        ge=0,
        le=60,
        description=(
            "Interval in minutes for autosave [0 - 60]; 0 turns off autosave. Default is 5"
        ),
    )


# ******************************************************************************
class EditorConfig(BaseModel):
    """Editor options, persisted in the ``[Editor]`` table."""

    FontFamily: str = Field(
        default="",
        description=(
            "Editor typeface family; empty for the recommended font "
            "(the first installed of PyRaya's preferred stack, led by Jalebi Mono)"
        ),
    )
    FontSize: float = Field(
        default=0.0,
        description="Editor point size; zero for the recommended size (14 pt)",
    )
    LineNumbers: bool = Field(
        default=True,
        description="Show the line-number gutter in every editor. Default is true",
    )
    AutoEnveloping: bool = Field(
        default=True,
        description=(
            "Envelope a selection by typing its surrounding character "
            "(a quote, bracket, or guillemet). Default is true"
        ),
    )
    WordWrap: bool = Field(
        default=False,
        description="Wrap long lines at the window edge in every editor. Default is false",
    )
    Whitespace: bool = Field(
        default=True,
        description="Show whitespace marks in every editor. Default is true",
    )
    RegionWash: bool = Field(
        default=False,
        description="Show the region highlight in the editor. Default is false",
    )
    AssistMode: bool = Field(
        default=False,
        description=(
            "Enable real-time roman substitution (assist mode) in every editor. Default is false"
        ),
    )
    Style: EditorStyles = Field(
        default=EditorStyles.Plain,
        description=f"Editor style ({'|'.join(EditorStyles)}). Default is Plain",
    )


# ******************************************************************************
class KeyboardConfig(BaseModel):
    """On-screen keyboard options, persisted in the ``[Keyboard]`` table."""

    LearnDlgKbdAlwaysOn: bool = Field(
        default=True,
        description=(
            "Show the on-screen keyboard whenever the Add Word dialog opens, "
            "whatever state the main window's keyboard dock is in. Default is true"
        ),
    )


# ******************************************************************************
CONFIG_FILENAME: str = "preferences.toml"
"""Filename of the configurations file."""


# ******************************************************************************
def _writeField(table: dict[str, Any], fieldName: str, fieldInfo: FieldInfo, value: Any) -> None:
    """Write one preference key into ``table``: the single insertion path.

    A key the table already holds is replaced in place, keeping the comment
    above it; a key the table has never seen is appended with the field's
    description as its comment and a blank line after it, matching the layout
    of a generated table.
    """
    if fieldName in table:
        table[fieldName] = value
        return
    tomlTable = cast(Table, table)
    tomlTable.add(tomlkit.comment(fieldInfo.description or ""))
    tomlTable.add(fieldName, value)
    tomlTable.add(tomlkit.nl())


# ******************************************************************************
def _defaultTable(model: type[BaseModel]) -> Table:
    """Build a table holding every field of ``model`` as a commented default."""
    table = tomlkit.table()
    for fieldName, fieldInfo in model.model_fields.items():
        default = fieldInfo.get_default(call_default_factory=True)
        _writeField(table, fieldName, fieldInfo, default)
    return table


# ******************************************************************************
def _createConfigToml() -> tomlkit.TOMLDocument:
    """Create a preference document populated with defaults."""
    tdoc = tomlkit.TOMLDocument()
    separator = tomlkit.comment("*" * 78)

    tdoc.add(separator)
    tdoc.add(tomlkit.comment(f"{Rx.ApplicationName} Preferences"))
    tdoc.add(tomlkit.comment(f"Application version: {Rx.ApplicationVersion!s}"))
    tdoc.add(tomlkit.nl())
    tdoc["Main"] = _defaultTable(MainConfig)
    tdoc["Editor"] = _defaultTable(EditorConfig)
    tdoc["Keyboard"] = _defaultTable(KeyboardConfig)
    tdoc.add(separator)

    return tdoc


# ******************************************************************************
def _mainTable(tdoc: tomlkit.TOMLDocument) -> dict[str, Any]:
    """Return ``tdoc``'s ``[Main]`` table, creating it when absent."""
    if "Main" not in tdoc:
        tdoc["Main"] = _defaultTable(MainConfig)
    return cast(dict[str, Any], tdoc["Main"])


# ******************************************************************************
def _editorTable(tdoc: tomlkit.TOMLDocument) -> dict[str, Any]:
    """Return ``tdoc``'s ``[Editor]`` table, creating it when absent."""
    if "Editor" not in tdoc:
        tdoc["Editor"] = _defaultTable(EditorConfig)
    return cast(dict[str, Any], tdoc["Editor"])


# ******************************************************************************
def _keyboardTable(tdoc: tomlkit.TOMLDocument) -> dict[str, Any]:
    """Return ``tdoc``'s ``[Keyboard]`` table, creating it when absent."""
    if "Keyboard" not in tdoc:
        tdoc["Keyboard"] = _defaultTable(KeyboardConfig)
    return cast(dict[str, Any], tdoc["Keyboard"])


# ******************************************************************************
@dataclass
class TomlSource(ConfigSource):
    """A TOML file used as a configuration source."""

    tomlFile: Path


# ******************************************************************************
class TomlLoader(Loader):
    """Load preferences from a TOML file, repairing it when necessary."""

    # **************************************************************************
    @classmethod
    def populate_config(cls, config: dict, config_source: TomlSource) -> None:
        """Populate ``config`` from ``config_source``."""
        log = logging.getLogger(Rx.ApplicationName)
        tomlFile = config_source.tomlFile

        if not tomlFile.is_file():
            log.debug(f"{tomlFile} not found. Creating de novo config file...")
            tomlFile.parent.mkdir(parents=True, exist_ok=True)
            tomlFile.write_text(tomlkit.dumps(_createConfigToml()), encoding="utf-8")

        try:
            tdoc: tomlkit.TOMLDocument = tomlkit.loads(tomlFile.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, TOMLKitError) as error:
            log.warning(f"Cannot read {tomlFile}: {error}")
            log.debug("Resetting the toml document...")
            tdoc = _createConfigToml()

        if "Main" not in tdoc:
            log.warning('"Main" section missing from config TOML')
        mainTable = _mainTable(tdoc)

        try:
            mainConfig = MainConfig.model_validate(mainTable)
        except ValidationError as error:
            mainConfig = cls._repairMainSection(mainTable, error, log)

        if "Editor" not in tdoc:
            log.warning('"Editor" section missing from config TOML')
        editorInFile = "Editor" in tdoc
        editorTable = _editorTable(tdoc)

        if "Appearances" in tdoc and isinstance(tdoc["Appearances"], Table):
            appearancesTable = tdoc["Appearances"]
            for fieldName in ("FontFamily", "FontSize"):
                if fieldName in appearancesTable and (
                    not editorInFile or fieldName not in editorTable
                ):
                    fieldInfo = EditorConfig.model_fields[fieldName]
                    _writeField(editorTable, fieldName, fieldInfo, appearancesTable[fieldName])
            log.debug('Migrating the retired "Appearances" table into "Editor"...')

        try:
            editorConfig = EditorConfig.model_validate(editorTable)
        except ValidationError as error:
            editorConfig = cls._repairEditorSection(editorTable, error, log)

        if "Keyboard" not in tdoc:
            log.warning('"Keyboard" section missing from config TOML')
        keyboardTable = _keyboardTable(tdoc)

        try:
            keyboardConfig = KeyboardConfig.model_validate(keyboardTable)
        except ValidationError as error:
            keyboardConfig = cls._repairKeyboardSection(keyboardTable, error, log)

        configUpdate: dict[str, Any] = {
            "Main": mainConfig,
            "Editor": editorConfig,
            "Keyboard": keyboardConfig,
        }
        cls.update_dict_recursively(config, configUpdate)

    # **************************************************************************
    @classmethod
    def _repairMainSection(
        cls, mainTable: dict[str, Any], error: ValidationError, log: logging.Logger
    ) -> MainConfig:
        """Reset invalid values, drop stale recent paths, and validate again."""
        log.warning(f'{error.error_count()} error(s) found in preferences "Main" section')

        recentLists: dict[str, dict[int, object]] = {}
        for fieldName in ("RecentFiles", "RecentFolders"):
            values = mainTable.get(fieldName, [])
            recentLists[fieldName] = dict(enumerate(values)) if isinstance(values, list) else {}
        recentChanged: set[str] = set()

        for detail in error.errors():
            location = detail["loc"]
            field = str(location[0]) if location else ""
            log.warning(f'{field}="{detail["input"]}": {detail["msg"]}')

            if field in recentLists:
                recentChanged.add(field)
                index = location[1] if len(location) > 1 else None
                stale = detail["type"] in {"path_not_file", "path_not_directory"}
                if stale and isinstance(index, int):
                    log.debug(f"Removing {field}[{index}]: {detail['input']}")
                    recentLists[field].pop(index, None)
                else:
                    recentLists[field] = {}
            elif field in MainConfig.model_fields:
                log.debug(f'Resetting {field}="{detail["input"]}" to default')
                fieldInfo = MainConfig.model_fields[field]
                mainTable[field] = fieldInfo.get_default(call_default_factory=True)

        for fieldName in recentChanged:
            mainTable[fieldName] = list(recentLists[fieldName].values())

        return MainConfig.model_validate(mainTable)

    # **************************************************************************
    @classmethod
    def _repairEditorSection(
        cls, editorTable: dict[str, Any], error: ValidationError, log: logging.Logger
    ) -> EditorConfig:
        """Reset invalid values to their defaults, and validate again."""
        log.warning(f'{error.error_count()} error(s) found in preferences "Editor" section')

        for detail in error.errors():
            location = detail["loc"]
            field = str(location[0]) if location else ""
            log.warning(f'{field}="{detail["input"]}": {detail["msg"]}')
            if field in EditorConfig.model_fields:
                log.debug(f'Resetting {field}="{detail["input"]}" to default')
                fieldInfo = EditorConfig.model_fields[field]
                editorTable[field] = fieldInfo.get_default(call_default_factory=True)

        return EditorConfig.model_validate(editorTable)

    # **************************************************************************
    @classmethod
    def _repairKeyboardSection(
        cls, keyboardTable: dict[str, Any], error: ValidationError, log: logging.Logger
    ) -> KeyboardConfig:
        """Reset invalid values to their defaults, and validate again."""
        log.warning(f'{error.error_count()} error(s) found in preferences "Keyboard" section')

        for detail in error.errors():
            location = detail["loc"]
            field = str(location[0]) if location else ""
            log.warning(f'{field}="{detail["input"]}": {detail["msg"]}')
            if field in KeyboardConfig.model_fields:
                log.debug(f'Resetting {field}="{detail["input"]}" to default')
                fieldInfo = KeyboardConfig.model_fields[field]
                keyboardTable[field] = fieldInfo.get_default(call_default_factory=True)

        return KeyboardConfig.model_validate(keyboardTable)


# ******************************************************************************
register_loader(TomlSource, TomlLoader)


# ******************************************************************************
def _encodePath(value: Any) -> String:
    """Encode a filesystem path as a TOML string for tomlkit."""
    if isinstance(value, PurePath):
        return tomlkit.string(str(value))
    raise ConvertError(f"Cannot encode {type(value).__name__} as a TOML item")


# ******************************************************************************
tomlkit.register_encoder(_encodePath)


# ******************************************************************************
class RSettings(BaseConfig):
    """Application preferences, loaded from ``preferences.toml``."""

    Main: MainConfig = Field(default_factory=MainConfig)
    Editor: EditorConfig = Field(default_factory=EditorConfig)
    Keyboard: KeyboardConfig = Field(default_factory=KeyboardConfig)

    CONFIG_SOURCES = TomlSource(tomlFile=paths.configDir() / CONFIG_FILENAME)

    # **************************************************************************
    @classmethod
    def _configPath(cls) -> Path:
        """Return the preferences file backing this configuration."""
        sources = cls.CONFIG_SOURCES
        if isinstance(sources, TomlSource):
            return sources.tomlFile
        if isinstance(sources, list):
            for source in sources:
                if isinstance(source, TomlSource):
                    return source.tomlFile
        return paths.configDir() / CONFIG_FILENAME

    # **************************************************************************
    def save(self) -> None:
        """Write the current configuration to the backing TOML file.

        The file is re-read first so that comments and unknown keys survive. A
        missing or unreadable file is recreated from defaults. Before the
        write, each recent list is capped to its max count — the file never
        holds more entries than the limits allow, and the in-memory lists
        shrink with it.

        Raises:
            OSError: the preferences file cannot be written.
        """
        log = logging.getLogger(Rx.ApplicationName)
        filePath = self._configPath()

        try:
            tdoc = tomlkit.loads(filePath.read_text(encoding="utf-8"))
        except FileNotFoundError:
            tdoc = _createConfigToml()
        except (OSError, UnicodeDecodeError, TOMLKitError) as error:
            log.warning(f"Cannot read {filePath}: {error}")
            log.debug("Resetting the toml document...")
            tdoc = _createConfigToml()

        if "Appearances" in tdoc:
            del tdoc["Appearances"]
            log.debug('Dropping the retired "Appearances" table...')

        self.Main.RecentFiles = self.Main.RecentFiles[: self.Main.RecentMaxCount]
        self.Main.RecentFolders = self.Main.RecentFolders[: self.Main.RecentFoldersMaxCount]

        mainTable = _mainTable(tdoc)
        for fieldName, fieldInfo in MainConfig.model_fields.items():
            _writeField(mainTable, fieldName, fieldInfo, getattr(self.Main, fieldName))

        editorTable = _editorTable(tdoc)
        for fieldName, fieldInfo in EditorConfig.model_fields.items():
            _writeField(editorTable, fieldName, fieldInfo, getattr(self.Editor, fieldName))

        keyboardTable = _keyboardTable(tdoc)
        for fieldName, fieldInfo in KeyboardConfig.model_fields.items():
            _writeField(keyboardTable, fieldName, fieldInfo, getattr(self.Keyboard, fieldName))

        filePath.parent.mkdir(parents=True, exist_ok=True)
        filePath.write_text(tomlkit.dumps(tdoc), encoding="utf-8")
        log.debug(f"Preferences saved. ({filePath.resolve()!s})")


# ******************************************************************************
