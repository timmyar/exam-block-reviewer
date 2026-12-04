# Changelog

## 1.1.1 (2026-12-04)
- **Anki 26.09.5 support.** 1.1.0 was limited to Anki 26.09.4, so AnkiWeb refused to install it on Anki 26.09.5 ("Add-on not available for your Anki version"). The supported range is now 26.09.4–26.09.5. The 26.09.5 security fix (plain-text JavaScript dialogs) needs no add-on change and is not weakened.
- **Scrolling with the keyboard or a page-turner remote:** ↓ ↑ Page Down, Page Up, Home and End now scroll the card (for example after revealing a long answer). Previously they did nothing unless you clicked the card first.
- **Fixed: endless confirmation popups** when resetting settings (#2). Every redraw of a Study Analytics page added another copy of its click handlers, so one click on *Reset* could open dozens of confirmations. Each page now starts fresh, and *Reset* asks exactly once.
- **Fixed: Theme → Follow Anki / system** (#3). In dark mode the card no longer loses Anki's dark-mode styling: AnKing's Extra field and other note-type colours now match the dark canvas. Switching the device's appearance while reviewing updates immediately.
- **Rating colours** (#4). The setting is now called *Sidebar rating colours*. A new option, *Colour-code rating buttons* (off by default), colours Again/Hard/Good/Easy with the selected palette (standard, colour-blind or custom) and keeps the labels readable. With it off, the buttons look exactly as before.
- Scheduling, FSRS, ratings and the collection are untouched, as before.

## 1.1.0 (2026-12-02)
First public release: free and open source. Includes everything below.

### 1.1.0-rc.2
- **Free and open source:** every feature is free. Restored the optional, click-only **☕ Support this project** item (bottom of the reviewer's Settings menu) and a Buy Me a Coffee link in Help & About. There are no automatic donation prompts anywhere.
- Help & About: support email (examblockreview@gmail.com), GitHub Issues link and creator credit.

### 1.1.0-rc.1
- **Simpler by default:**
  - three study modes (**Standard**, **Exam**, **Focus**) replace the five overlapping study presets, the three progress presets and the two layout presets as the main choice; a mode changes presentation only;
  - new installs start in Standard (centered card at a comfortable width, sidebar coloured by rating); existing settings are kept on upgrade.
- **Reviewer Settings menu** cut to everyday items: Study mode, Hide/Show progress (one click), Appearance (text size, light/dark, card position), Timer, Full Screen, card actions, Study Analytics, All Settings, Help, and "Use normal Anki reviewer". Detailed options moved to All Settings.
- **Settings page** layered: Study mode and Everyday on top; Advanced and "Data, backup & reset" collapsed; search opens them. "Restore default settings" keeps notes, bookmarks and history.
- **First run:** a one-time note on the deck screen offers "Turn on Exam Block mode" (or "Not now"). While the mode is on, a quiet line offers "Use normal Anki reviewer".
- Progress presets no longer change the rating buttons' next-review times.

## 1.1.0-beta.1 (unreleased)
- **Study Analytics window**:
  - Overview, Topics, Weaknesses, Mistake Review (read-only), Notebook, Planner, Last Session, searchable Settings, Help & About, optional welcome tour;
  - all read-only over Anki's review log and computed in the background.
- **Tag analytics**:
  - hierarchical tag picker from your own tags;
  - parent tags include all descendants; AND/OR matching, exclusions, per-deck scope;
  - saved, reorderable groups with drill-down to cards;
  - first-attempt vs repeat stats, trends, small-sample labels;
  - overlap-safe totals; CSV export.
- **Session summary** on Anki's own deck screen (deck / session / daily / block / manual / never). No interruptions between blocks.
- **Focus & Progress Visibility**: ten show/hide toggles, three presets, and temporary reveal (Alt+R).
- **Reviewer additions**:
  - time remaining, daily goal and per-card timer;
  - bookmarks, optional confidence prompts, persistent card notes, scratchpad;
  - image viewer; scientific calculator with history and unit conversions; lab favorites and recently viewed;
  - custom Alt shortcuts with conflict detection;
  - sidebar width, collapse and compact mode; colour-blind and custom rating colours; accent colour, system theme, reduced motion;
  - auto-pause, optional break notes, toolbar button visibility, block sizes 1–100, reference-site lookups.
- **Study-mode presets**: five built-in plus your own (save, rename, duplicate, import, export, reset). Presets never touch scheduling.
- **Local per-profile data store** with versioned migrations, backup/restore and clear/delete controls. No network.
- **Anki's native marked star and coloured flag** stay visible in the card area, in all colours, with independent show/hide settings and optional sidebar minis. The dashboard can filter by flag colour and marked status.
- **Analytics** now include reviews of cards deleted since; earlier builds left them out.
- **Undo** is detected from Anki's review log, so the session stays correct even when Anki shows a different card after an undo.
- **Narrow windows:** toolbars adapt and no longer overlap.
- **Card Layout & Readability**: position (original, left, centered, right, full width), reading width, side padding, text alignment independent of position, centered rating buttons, a "Comfortable Centered" preset, live preview. The rating panel now has its own footer, so long cards scroll fully above it.
- **Help & support** section in About: how to get help and updates; licence and included source code.

## 1.0.1-beta (unreleased)
- Sidebar status dots and the Sidebar Appearance modes (Classic, Colored dots, Colored numbers, Colored rows).
- Exact block totals ("Block 1 of 5").

## 1.0.0-beta.1 (unreleased, private beta)
- Exam-style block layout for Anki's reviewer: card sidebar, flag-for-review, highlight/strikeout, notes, calculator, Labs panel (CSV import + NBME link), pause, display-only timers, end session.
- Runtime-only: no writes to notes, cards, decks, tags, scheduling or review history.
- Keyboard access (F6/Tab, Alt shortcuts, Enter/Space routing to focused controls, calculator digits never grade), ARIA roles/labels, dialog focus trap.
- Highlights/strikeouts carry over to the answer side where the same text is still present (not across cards).
- Bundled reference ranges: 48 analytes, CC BY-SA 4.0 (Wikipedia rev 1374126566), per-bound citation verification; CSV import override.
- Linux-safe default toggle shortcut (Ctrl+Alt+U).
- Supported: Anki 26.09.4 (tested on macOS).
