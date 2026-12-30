<p align="center">
  <img src="src/mollana/ui/resources/images/mollana64.png" alt="Mollana" width="64">
</p>

<p align="center">
  <a href="https://github.com/roximn148/mollana/blob/main/LICENSE.txt" alt="MIT License">
    <img src="https://img.shields.io/github/license/roximn148/mollana" alt="MIT License" /></a>
  <a href="https://github.com/roximn148/mollana/blob/main/pyproject.toml" alt="Python 3.13">
    <img src="https://img.shields.io/badge/python-3.13-3776ab" alt="Python 3.13" /></a>
  <a href="https://github.com/roximn148/mollana/releases" alt="Version 0.2.0a3">
    <img src="https://img.shields.io/badge/version-0.2.0a3-orange" alt="Version 0.2.0a3" /></a>
  <a href="https://github.com/roximn148/mollana/releases" alt="Status: Alpha">
    <img src="https://img.shields.io/badge/status-alpha-orange" alt="Status: Alpha" /></a>
  <a href="https://github.com/roximn148/mollana/releases" alt="Platform: Windows">
    <img src="https://img.shields.io/badge/platform-Windows-blue" alt="Platform: Windows" /></a>
  <a href="https://github.com/roximn148/mollana/blob/main/AGENTS.md" alt="AGENTS.md">
    <img src="https://img.shields.io/badge/AGENTS.md-%E2%9C%93-3776ab" alt="AGENTS.md" /></a>
  <a href="https://ai-level.dev/level-3" alt="AI Level 3">
    <img src="https://ai-level.dev/badge/standard/3.svg" alt="AI Level 3" /></a>
</p>

Mollana
=======

Mollana is a desktop, Urdu-first, plain text editor. It streamlines Arabic-script Urdu text entry by using per-word Roman-script input and seamless conversion via a ranked prediction list of the intended word. The conversion is integrated into the natural typing flow to be least intrusive, thanks to automatic word boundary detection.

<p align="center">
  <img src="docs/img/app-screenshot.jpg" alt="The Mollana window: the Roman word ardo typed into an Urdu document, a candidate list of Urdu words, right-to-left Nastaliq text, Eastern Arabic line numbers" width="720">
</p>

Status
------

Open source under the MIT license, alpha phase (version 0.2.0a3). The
per-user Windows installer needs no administrator rights. Download it from
[GitHub Releases](https://github.com/roximn148/mollana/releases).

Rationale
---------

Entering and editing Urdu Unicode text requires installing a dedicated keyboard layout, learning it and constantly switching between the English and Urdu layouts for typing and UI navigation. This is a big hassle and disruptive to the creative process. Mollana bridges this by using the existing English keyboard (no installation, no new layout to learn, no constant shuffling). It provides real-time Roman-to-Arabic script conversion in a single editor space, achieving Urdu's natural right-to-left order, backed by built-in spell checking.


Why the name `Mollana`
----------------------

Mollana stands for مولانا; the spelling is my personal transliteration choice to make it unique. It is an honorific title of a well-educated scholar, leader or thinker. The application is intended to be an  _educated companion_ for Urdu text editing, which can assist in producing semantically correct "standardized" Unicode text with an Urdu-first approach.

Features
--------

### Urdu-first editing

* Type Roman on an English keyboard; Mollana converts each word at natural boundaries and commits it on space or punctuation.
* Text flows right-to-left in a Nastaliq/Naskh typeface under the Urdu locale.
* Assist Mode (F6) shows roman hints under the word being edited.
* A dockable on-screen Urdu keyboard (F2) types into any field.

### Writing aids

* Spell check underlines misspelled words against a built-in Urdu dictionary.
* Proofread a word or document: the review dialog suggests corrections, splits run-together words, and learns words.
* Learned words save automatically and survive restarts.

### Editing and navigation

* Find and replace with match counts, case and whole-word options (F3 / Shift+F3, Ctrl+H).
* Goto Line/Character (Ctrl+G) from the Edit menu, or by clicking the status-bar position label.
* Auto enveloping wraps a selection in matching quotes, brackets or guillemets.
* Line numbers in Eastern Arabic digits, and word wrap.

### Files and sessions

* Tabs with a file explorer that docks on either edge (F8).
* A folder's session remembers open files, tab order, active tab and caret position.
* Unsaved drafts survive a crash in the folder's private `.mollana` folder.
* Recent-files and recent-folders lists.

### Interface and preferences

* Light, Dark and HighContrast themes.
* The status bar shows shortcuts to toggle spell checking and Assist Mode.
* The Preferences dialog (Ctrl+,) sets theme, typeface, size, editor style and more; choices apply live and save to `preferences.toml`.

Developer Section
-----------------

The editor widget and the transliteration engine are separate packages,
[`pyraya`](https://pypi.org/project/pyraya/) and
[`romanalfaz`](https://pypi.org/project/romanalfaz/). This repository is
the application shell: window, file tree, folder sessions, preferences,
and dictionaries.

### Requirements

* Python 3.13
* [uv](https://docs.astral.sh/uv/)

### Running

```bash
uv sync
uv run mollana
# or
uv run python -m mollana
```

Either form works from any directory. Development commands:

| Action          | Command               |
| --------------- | --------------------- |
| Lint            | `uv run ruff check .` |
| Type-check      | `uv run pyrefly check`|
| Layer contracts | `uv run lint-imports` |
| Tests           | `uv run pytest`       |

### Packaging

`scripts\generate-win-setup.bat` freezes the app with PyInstaller (onedir)
and compiles `installer/mollana.iss` with Inno Setup 6. The frozen app lands
in `dist\Mollana\`, the installer in `dist\Mollana-<version>-win64-setup.exe`.

License
-------

MIT. See `LICENSE.txt`.

(c) Copyright RoXimn 2026. All rights reserved.