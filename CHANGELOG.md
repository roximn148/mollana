# Changelog

All notable changes to Mollana's user-facing behavior are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The on-screen keyboard is now tabbed: the Urdu alphabet stays on the
  first tab, and a second tab holds 25 marks and signs - harakat and
  tanween, Quranic and orthographic marks, and the numeral and honorific
  signs. Each tab is a colour swatch that names itself on hover, and the
  editing keys (Del, Bksp, Home, End, and the arrows) never move.
- The Preferences dialog's Application group gains three fields: the
  recent-files and recent-folders limits (1 – 25 entries each) and the
  autosave interval (0 – 60 minutes, 0 turning autosave off). The spins
  take their ranges from the settings' defined limits; the settled values
  apply without a restart, and an autosave interval outside 0 – 60 in
  `preferences.toml` resets to the default.
- Clicking a roman-input suggestion commits that suggestion — the row you
  clicked, not only the highlighted one — including the Learn row.
- Pressing Shift on the on-screen keyboard flips between the alphabet and
  the marks and signs page, and clicking a marks key reverts it to the
  alphabet as well - the marks are one press away without touching the tab
  strip.
- The `+ [word]` Learn row now appears for every non-empty typed word, not
  only words without an exact match.
- The View menu gains a Whitespace toggle that shows or hides whitespace
  marks in every editor; its state is saved in preferences.
- The View menu gains a Region Highlight toggle that shows or hides the
  region highlight in every editor; its state is saved in preferences
  alongside the existing option.
- The status bar shows the caret's position as Row:Column. Clicking the
  label opens the Goto Line/Character dialog, which moves the caret to
  the line, the column, or both you enter — `12`, `12:5`, or `:5` —
  clamped to the document's bounds.
- The Edit menu gains a Goto Line/Character entry (Ctrl+G) that opens
  the same dialog.
- The Edit menu gains Next Error (F4) and Previous Error (Shift+F4)
  entries that walk the active document's spell-check errors, wrapping at
  either end and parking the caret at each error's start; they are
  enabled only while the document's spell check is on.

### Changed

- The on-screen keyboard's character keys now show glyph artwork generated
  from an open-licensed font instead of system-font text, so every key
  looks the same on every machine. Combining marks sit on a tatweel stroke
  that shows whether the mark rides above or below the line.
- The Add Word dialog opens at the smallest size its content allows: the
  keyboard hugs the window instead of floating centred in extra space, and
  the F2 keyboard toggle keeps that size.
- The marks and signs tab is arranged for reading: the harakat stand in
  five right-to-left columns, each family stacked down its column, with
  the honorific and numeral signs in a block to their left - all within
  three rows.
- Fresh preferences now start with different editor defaults: word wrap
  off, whitespace marks on, region highlight off, and assist mode off.
  Existing files keep their saved values.
- Saving preferences now checks the recent lists against their max counts
  and caps them first: lowering the recent-files or recent-folders limit
  shrinks the saved list in the same save, so `preferences.toml` never
  holds more entries than the limit allows.
- Word Wrap moved from the Format menu and toolbar to the View menu and
  toolbar, joining the other view toggles.
- The proofread dialog is no longer modal: Mollana stays usable while it is
  open — the on-screen keyboard keeps working — its suggestion row scrolls
  when the suggestions overflow, and its label carries the live suggestion
  count.
- The editor typeface and size settings moved in `preferences.toml`:
  `FontFamily` and `FontSize` now live in the `[Editor]` table. The
  `[Appearances]` table is retired — its values carry over automatically on
  the next launch, and the old table leaves the file on the next save.
- The Word Wrap and Proofread actions wear refreshed glyphs: Word Wrap the
  Energy Icons wrap-text mark, Proofread the Fluent UI System Icons grammar
  wand. Both sets are MIT-licensed; the About box credits them alongside
  Phosphor Icons.
- Every menu and toolbar action now carries a two-line tooltip: the action
  name with its shortcut in brackets on the first line, a short description
  on the second.
- The Word Wrap toggle now persists across sessions: its state is saved in
  preferences, restored on the next launch, and applied live when settled
  in Preferences.
- The Assist Mode toggle now persists across sessions: its state is saved
  in preferences and seeds the menu action and the toolbar button at the
  next launch.
- In the Preferences dialog, the Editor group leads with the editor style
  and the toggle checkboxes follow it; their labels no longer repeat
  "in the editor".
- The Preferences dialog is regrouped: the Appearance, Logging, and Keyboard
  groups give way to an Application group — theme, log level, and the
  on-screen keyboard option — and an Editor group — typeface, size, style,
  every editor toggle, and a new Assist Mode checkbox.
- A new View toolbar carries the Line Numbers, Whitespace, and Region
  Highlight buttons — the View menu's toggles — and the Format toolbar
  keeps only the Format menu's actions, so each toolbar mirrors its menu.
- Menu items no longer touch the menu's border: every menu keeps 2px of
  spacing above the first item and below the last.

### Fixed

- Word wrap off (Format > Word Wrap): the view now anchors to the right
  edge — the first characters stay on screen — and right-aligned or
  centered overflowing lines stay inside the document instead of being
  pushed past its left edge.
- Word wrap is now application-wide: newly opened documents follow the
  Word Wrap action's state instead of always starting wrapped, and
  toggling the action reaches every open document.
- The roman-input suggestion list no longer loses rows or collapses to
  nothing.
- Replacing a document's whole text (opening or clearing a file) dismisses
  an open roman-input suggestion overlay, so a stale suggestion can no
  longer write the old word into the new document.
- Keys the app inserts into an existing `preferences.toml` — settings new
  to the file after an upgrade, or font values migrated from the retired
  `[Appearances]` table — now carry the same description comment as freshly
  generated ones.

## [0.2.0a3] - 2026-12-28

### Added

- The explorer dock now names the folder it shows: a read-only field above
  the tree carries the full path, ready to select and copy.
- F8 shows or hides the explorer dock; the View menu's File Explorer entry
  carries the shortcut.
- The Add Word dialog's keyboard can be pinned on: a new `preferences.toml`
  setting (`[Keyboard] LearnDlgKbdAlwaysOn`, on by default) shows the
  on-screen keyboard whenever the dialog opens, whatever state the main
  window's keyboard dock is in; with it off, the dialog follows the dock's
  visibility as before.
- The editor can now proofread: with spell check on, right-click offers
  **Proofread word** for the unknown word under the cursor and
  **Proofread document** for the whole text, and the Format menu and toolbar
  carry **Proofread**, disabled while there are no errors. The review dialog
  walks the unknown words one at a time, segments run-together words,
  suggests corrections, and can learn a word into the dictionary without
  leaving the review.
- A Preferences dialog (File > Preferences, Ctrl+,) gathers the settings in
  one place: theme, editor typeface and size, line-number gutter, region
  highlight, editor style, auto enveloping, log level, and the Add Word
  dialog's keyboard. OK saves the choices and applies them immediately,
  without a restart.
- Two new editor preferences in `preferences.toml`: `[Editor] RegionWash`
  shows or hides the region highlight, and `[Editor] Style` chooses between
  Plain and Notebook editing.
- The Format toolbar now also carries **Line Numbers** next to the Format
  actions.

### Changed

- Learning a word no longer stalls the editor: each learned word applies to
  the live dictionary as a small increment instead of rebuilding the whole
  lookup index, so suggestions and spell-check keep up as the dictionary
  grows.
- The Add Word dialog's controls are now centered: the word field and the
  romanized preview keep their full width but center their text, and the
  OK/Cancel buttons sit as a centered pair instead of flush right.
- Opening a folder whose session has no files to restore now shows the file
  explorer; a folder with restored files leaves it as you left it.
- The line-number gutter's digits now follow the editor's typeface from
  `preferences.toml`, instead of the fixed Noto Naskh Arabic.
- The recommended editor typeface is now Jalebi Mono instead of Kawkab Mono:
  when `FontFamily` is empty in `preferences.toml`, automatic resolution picks
  Jalebi Mono if it is installed, then Kawkab Mono and the rest of the
  preferred list when it is not.
- The editor no longer applies its localized letter forms (the 'locl' OpenType
  feature) to the typeface, undoing the 0.2.0a2 change that paired the font's
  Urdu forms with the Urdu locale.
- Diacritical marks (harakat) no longer receive their own italic highlighting.

### Fixed

- A tab's unsaved-changes mark and the close-time save prompt now also cover
  edits made after the first save: previously, once a file had been saved, any
  further edits left the tab looking clean, and closing the application
  discarded them without a word.
- The window title no longer names the application twice: Mollana used to
  appear at both ends (`Mollana - note.txt - Mollana`); the platform already
  appends the name to the caption, so the title now reads `note.txt - Mollana`
  — and with no folder or file open, simply `Mollana`.

## [0.2.0a2] - 2026-11-20

### Added

- Line numbers: a gutter of Eastern Arabic digits beside the text, shown by
  default and toggled from the View menu. Its digits are set in Noto Naskh
  Arabic at the editor's point size, and the choice is remembered in
  `preferences.toml` (`[Editor] LineNumbers`) for the next run.
- Auto Enveloping: typing a quote, bracket, or guillemet around a selection
  envelopes the selection with that pair, on by default and toggled from the
  Format menu. The choice is remembered in `preferences.toml`
  (`[Editor] AutoEnveloping`) for the next run.
- Find and replace: a find bar over the active editor (Ctrl+F) with a match
  count, case and whole-word toggles, find next and previous (F3 / Shift+F3 in
  the Edit menu), and a replace row (Ctrl+H) with Replace and Replace All. The
  bar hangs from the editor's top-left corner beside the left-edge scrollbar,
  stays above the line-number gutter when the window resizes or the gutter
  moves, and widens its margin while on screen. It has rounded corners, a
  reddish close button, borders drawn in full, a match count pinned at four
  digits (0/0 with no matches) so the bar never reflows, interface-font
  controls and editor-typeface fields. It stays hidden until an action opens
  it, and an active selection seeds the query on every trigger — open or not —
  and is searched immediately; a search with no matches clears the previous
  highlight. While a find field has focus, the on-screen keyboard types into
  it rather than the document. Ctrl+H opens the replace row, expanding the bar
  to its full two-row height; the whole-word toggle is labelled "Word", the
  Replace buttons are as tall as the field and use the Edit menu's replace
  glyph, and Replace steps to the next match after the replaced text, wrapping
  past the end. Assist hints pause while the bar is open.
- Edit and Format toolbars above the document, mirroring their menus: the
  Edit toolbar carries Undo, Redo, Cut, Copy, Paste, and Select All; the
  Format toolbar carries Word Wrap, Spell Checker, Assist Mode, and Auto
  Enveloping, whose buttons show the on/off state of each service the way
  the menu entries do.
- A dockable on-screen Urdu alphabet keyboard (bottom dock, hidden at start;
  toggled from the View menu or with F2) whose keys type into whatever field
  or editor holds the caret, including past the transliteration overlay.
- The Add Word dialog borrows that keyboard when it was open and hides it
  otherwise, with F2 toggling it there. Inside the dialog the keyboard is
  compact (smaller keys, tighter spacing, symbol control keys whose tooltips
  name them) and the dialog stays centered as the keyboard appears or
  disappears. Its word field and roman preview use the editor's typeface, the
  preview spans the dialog right-aligned, and OK/Cancel stand as tall as the
  keyboard's keys.
- Learned words are saved to the active dictionary every `AutoSaveInterval`
  minutes (default 5) while the app runs, as well as on close.
- The status bar shows a spell check icon and an assist mode icon at its
  right edge, each with a tooltip naming the service. Clicking one toggles
  that service, the same way the Format menu entries do. Each icon is dimmed
  while that service is off for the active document, and both are dimmed
  while no document is open.
- The Format menu has an Assist Mode entry (F6) that shows roman hints under
  the word being edited, checked by default.
- The editor's typeface is now configurable in `preferences.toml`: the
  `[Appearances]` section's `FontFamily` takes any installed font family
  (empty uses the recommended font) and `FontSize` any point size (zero uses
  the recommended size); the choice applies to every document.
- Open a folder as a work unit (File menu: Open Folder, Close Folder, Recent
  Folders), and Mollana remembers your workspace inside it: the files you had
  open, in their tab order, the file you were working in, and the position of
  your caret. Closing the folder — or the app — saves the session, and
  reopening the folder puts you back where you left off. On a read-only folder
  where the session cannot be saved, Mollana warns once instead of failing
  silently.
- Work that was never saved survives: a document you started without saving is
  written into the folder's private `.mollana` folder as you go, and comes
  back when you reopen it. Saving it under a real name keeps the file and
  drops the private copy.

### Changed

- The Standard toolbar's buttons are now icons only.
- The file explorer is now a dock panel that can sit on the left or right edge,
  be closed, and be reopened from the new View menu, where it stays hidden
  until opened; the document tabs fill the central area.
- The File menu separates the file and folder workflows into two sections:
  New, Open, and Recent Files come first, followed by Open Folder, Close
  Folder, and Recent Folders. The Close Tab entry is gone — tabs still close
  with their × button — and Close Folder now carries the × icon.
- Every menu entry now shows an icon, including the recent files list. The
  spell checker and assist mode entries use the same icons as their status bar
  indicators, recent file entries use a document icon, Clear Recent a clear
  icon, and the View menu's Urdu Keyboard entry a keyboard icon.
- The menu, toolbar, and status-bar icons are now vector icons drawn in the
  active theme's colours, so they pick up the theme instead of carrying a
  fixed palette.
- The Light and HighContrast themes now have palettes of their own, and every
  theme is drawn by the same style: the whole window follows the theme chosen
  in `preferences.toml`, including the on-screen keyboard and the tooltips,
  instead of inheriting the Windows look. The editor's text, region tint,
  spell-check underline, and suggestion list follow the active theme too, so
  the Dark and HighContrast themes render the document with their own colours
  instead of the fixed light palette.
- The editor's typeface now applies its localized letter forms (the 'locl'
  OpenType feature), pairing the font's Urdu forms with the Urdu locale.
- The application now runs with Urdu (Pakistan) as its default locale, so
  dates, numbers, and text sorting follow Urdu conventions throughout.

### Fixed

- The Recent Files menu keeps its order between sessions instead of shuffling
  on every restart.
- Turning the spell checker off (F5) now applies to documents opened
  afterwards too; a new document used to come back with spell check on while
  the Format menu still showed it off.
- Opening a file is fast: the dictionary restored at startup is installed in
  one step, so the first open no longer stalls while the lookup index is
  rebuilt for every stored word.
- Learned words now survive closing the app: the active dictionary is loaded at
  startup, and closing merges this session's words into the file instead of
  replacing it with only the new ones.
- Cancelling the Add Word dialog from the `+ [..]` row leaves the document
  exactly as it was: no roman text, no separator, no undo step.
- The right-click menu now acts on the word you clicked rather than wherever
  the caret was last left.
- Dictionary suggestions for `ملیں` and `شاید` are corrected, and the
  misspelling `شائد` is no longer treated as a known word.
- The About box now credits Phosphor Icons under the MIT License instead of
  Oxygen Icons under the LGPL, linking to the Phosphor project rather than the
  old KDE repository.

## [0.2.0a1] - 2026-11-06

### Added

- The app now runs from any working directory.
- Ad-hoc multi-document editing, and projects: a folder becomes a project only
  when you deliberately convert it.
- User dictionaries: named vocabularies stored in your application data, one
  active dictionary at a time, and two merge policies (keep the larger on save,
  sum on explicit merge).
- Recent-files list, with a submenu rebuilt from preferences.
- Preferences, dictionaries, and logs now live in the platform-standard data
  and configuration folders.
- The Windows executable and installer carry the real version number.
- Per-user Windows installer: installs Mollana into `%LOCALAPPDATA%\Mollana`
  without administrator rights, with an optional all-users install offered
  from the wizard.
- The uninstaller now offers to remove Mollana's user data (preferences,
  dictionaries, and logs), via a checkbox that is unchecked by default, and
  warns that the saved dictionaries cannot be recovered afterwards.

### Changed

- Each open document now has its own editor tab.
- The main window is a splitter of a file explorer and editor tabs, with
  project, folder, and tab actions; the Unicode View dock, font dialogs, and
  goto-line action are gone.
- Re-licensed from Creative Commons Attribution to MIT.

### Removed

- The pilot editor and its old transliteration path.
- The standalone vocabulary tool (`lafz-shanaas.py`).
- The bundled baseline vocabularies (`RomanizedUrduWords150k.dict`,
  `RomanizedUrduWords150k.csv`, and `UrduVocab5k.sym`); the baseline vocabulary
  now ships with the transliteration engine, and Mollana manages only user
  dictionaries.
- The C++-era NSIS installer; Windows installs now come from the Inno Setup
  installer.

### Fixed

- Preferences now survive a missing, unreadable, or corrupt `preferences.toml`:
  the document is recreated, a missing `[Main]` table is rebuilt, invalid
  values are reset to their defaults, and recent files that no longer exist
  are dropped.
- Settings are saved to the same file they were loaded from, and the file is
  recreated if it was deleted.
- File paths containing an apostrophe now round-trip correctly.
- Incorrect copyright year in the application metadata and README.

## [0.2.0a0] - 2026-11-03

### Added

- A PySide6 rewrite of Mollana, re-centred on the same idea as the original —
  type in Roman, read in Urdu. It pairs RTL Urdu editing with real-time Roman
  transliteration and predictive word suggestions, and adds a dockable
  on-screen keyboard, a vocabulary editor, basic spell checking, and themes.

## [0.1.2a] - 2013-06-18

### Added

- The original Qt implementation of Mollana, which converted Roman
  transliteration to Urdu Unicode. It offered a dual-pane editor with Roman
  input beside synchronized Unicode output, current-line highlighting, line
  numbering, Hunspell spell-check integration, and an NSIS installer.

Copyright (C) 2026 RoXimn <roximn148@gmail.com>. All rights reserved.
Licensed under the [MIT License](LICENSE.txt).
