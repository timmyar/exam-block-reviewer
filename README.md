<img src="assets/icon.svg" width="72" alt="" align="left">

# Exam Block Reviewer

**A free, open-source exam mode for Anki: review the cards you already have in timed, exam-style blocks, with a focus mode and tag-based study analytics. Built for medical students (USMLE Step 1 / Step 2 CK, COMLEX, shelf exams) and anyone preparing for a high-stakes test.**

**Install:** in Anki, *Tools → Add-ons → Get Add-ons…* → code **`1892738469`** ([AnkiWeb page](https://ankiweb.net/shared/info/1892738469)) · [GitHub release](https://github.com/timmyar/exam-block-reviewer/releases/latest) · [Website](https://timmyar.github.io/exam-block-reviewer/)

Works with any deck, including AnKing and your own cards. Exam Block Reviewer shows your **existing** Anki cards inside a focused exam-style block layout. It adds study analytics built from your own Anki review history, so you can see exactly which topics need work. Anki still does everything that matters: it renders your cards, reveals answers and grades with its own Again / Hard / Good / Easy, your shortcuts, FSRS/SM-2 scheduling and undo.

> **Version 1.1.1.** Not affiliated with or endorsed by any exam board, question bank, deck author or resource company (including NBME, FSMB, UWorld, AMBOSS, AnKing, AnkiHub or Ankitects).

![Demo: exam-style block, focus mode and tag analytics (original sample cards)](assets/demo.gif)

## Highlights

### Exam-style reviewer
- Sidebar of the cards in the current block, with status dots and optional rating colours (Again red, Hard amber, Good green, Easy blue). Each rating also shows a letter, so you never have to rely on colour alone.
- Blocks roll over seamlessly, with no interruptions. Accurate "Block 2 of 7" counts.
- Flag, bookmark, highlight and strikeout. Persistent card notes and a scratchpad.
- Calculator with scientific keys, history and common lab-unit conversions.
- Labs panel: search, SI units, favorites, recently viewed and your own imported ranges.
- Image viewer: double-click an image to zoom, pan, rotate and adjust brightness/contrast.
- Pause screen, optional display-only timers, auto-pause, gentle break notes. Timers never reveal or rate a card.
- Read-only review of earlier cards in the block.
- Anki's own yellow marked star (upper left) and coloured flag (upper right) stay visible, in every colour, on both sides of the card. Show or hide each one; hiding never changes the mark or flag.

### Study modes and focus
It works well with no setup. The reviewer's **Settings** menu holds only the everyday choices:
- **Study mode:** **Standard** (centered card, progress shown, sidebar coloured by rating), **Exam** (block countdown, plain sidebar, no interval hints) or **Focus** (just the card). A mode changes presentation only, never scheduling.
- **Hide progress / Show progress:** one click hides counts, timers and totals. Press **Alt+R**, or click the eye button, to reveal them for a few seconds.
- **Appearance:** text size, light/dark, card position.

Everything else (individual progress items, sidebar and layout details, block size, timers, shortcuts, data) is under **All Settings**, in a collapsed *Advanced* section with search.

### Study Analytics (Tools → Exam Block Study Analytics)
- **Topics:** choose any of your own tags, from a whole tag family down to a single subtopic. Get Again / Hard / Good / Easy breakdowns for everything beneath it, drill down to individual cards, and use AND/OR matching, exclusions and per-deck scopes. Overlapping tags never inflate totals.
- **Filters:** range, deck, Anki flag colour and marked status. They combine with any tag group.
- **Overview:**
  - daily reviews, unique cards and study time;
  - first-attempt vs same-day repeat performance;
  - review-card retention;
  - per-deck tables and study consistency.
- **Weaknesses:** topics and cards that need attention, each with the plain-language reason it was listed.
- **Mistake Review:** revisit missed, flagged, bookmarked or slow cards **read-only**. Revealing answers never records a review. You can optionally classify the mistake, explain it, and write a teach-back.
- **Notebook:** searchable personal notes with folders and bookmarks. Export to CSV or Markdown.
- **Planner:** exam countdowns, daily and weekly goals, streak, and Anki's own 60-day review forecast with time estimates.
- **Session summary:** a small card on Anki's own deck screen when you finish a deck (configurable). Never shown between blocks.
- **Settings:**
  - searchable;
  - study modes (Standard, Exam, Focus) plus your own saved settings;
  - rating palettes, including colour-blind friendly;
  - custom shortcuts with conflict detection;
  - data backup and restore.

Analytics come from Anki's native review log, so your history from before installing is included. Ratings are your own subjective button presses, not exam scores. Nothing here predicts exam readiness.

## Screenshots (original sample cards)

| | |
|---|---|
| ![Exam-style block with sidebar](screenshots/listing/02_answer.png) | ![Focus mode: just the card](screenshots/listing/03_focus.png) |
| ![Study Analytics overview](screenshots/listing/04_analytics_overview.png) | ![Topic analytics by tag](screenshots/listing/05_topics.png) |
| ![Mistake Review (read-only)](screenshots/listing/06_mistake_review.png) | ![Settings menu: study modes](screenshots/listing/07_settings_menu.png) |

## Privacy

- No telemetry, accounts, tracking, AI services or network requests.
- The add-on's own data (notebook, groups, goals, timings) lives on your computer, per Anki profile, in the add-on's `user_files` folder. It does not sync through AnkiWeb. Use *Settings → Privacy & data → Back up*.
- It stores card IDs, timings, your settings and the text you write. It does not store card content or media.

See [PRIVACY.md](PRIVACY.md).

## Your collection is never modified

The add-on never creates, edits or deletes notes, cards, decks, note types, tags, scheduling data, review history, FSRS parameters or media.

Automated tests prove that the collection is byte-identical after using the add-on without rating a card, and that turning the mode off leaves Anki's reviewer HTML untouched. See [docs/TESTING.md](docs/TESTING.md).

## Install

1. *File → Create Backup* in Anki.
2. **AnkiWeb:** *Tools → Add-ons → Get Add-ons…* and paste the code **`1892738469`** ([AnkiWeb page](https://ankiweb.net/shared/info/1892738469)). **Or GitHub:** download `exam_block_reviewer-<version>.ankiaddon` from [Releases](https://github.com/timmyar/exam-block-reviewer/releases), check its SHA-256 against `SHA256SUMS.txt`, and double-click it (or *Tools → Add-ons → Install from file…*).
3. Restart Anki, open a deck and click **Turn on Exam Block mode** (or *Tools → Exam Block mode*: ⌘⇧U on macOS, Ctrl+Shift+U on Windows, Ctrl+Alt+U on Linux).

No setup is required. An optional welcome tour appears the first time you open Study Analytics.

## Remove / roll back

- **Off:** click **Use normal Anki reviewer** on the deck screen, or untick *Tools → Exam Block mode*. Takes effect immediately.
- **Disable:** *Tools → Add-ons* → select → *Toggle Enabled* → restart.
- **Uninstall:** *Tools → Add-ons* → select → *Delete* → restart. Your collection needs no clean-up.

## Compatibility

See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md). In short: Anki **26.09.4 and 26.09.5** (desktop); the package refuses to install on other versions until they are tested. 1.1.1 passes the automated suites on Anki 26.09.5 (macOS, plus Windows and Linux in CI); 1.1.0 was tested on screen on macOS. One known Linux layout issue in very narrow windows ([#1](https://github.com/timmyar/exam-block-reviewer/issues/1)).

## Free, open source, and optional support

Every feature is free for everyone: no ads, paywalls, subscriptions, accounts or activation.

Exam Block Reviewer is completely free and open source. If it helps you study, you can optionally support its continued development:

**[☕ Buy Me a Coffee → buymeacoffee.com/examblockreviewer](https://www.buymeacoffee.com/examblockreviewer)**

Inside Anki, the same link sits behind the yellow **☕ Support this project** item at the bottom of the reviewer's Settings menu and in *Study Analytics → Help & About*. It only appears when you open those menus; there are never automatic donation prompts.

## Help and feedback

- Email: **examblockreview@gmail.com**
- Bug reports and feature ideas: [GitHub Issues](https://github.com/timmyar/exam-block-reviewer/issues)

Please include your Anki version, operating system and what you were doing. Never send card content or collection files.

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Reference-range data](docs/LAB_DATA.md)
- [Testing](docs/TESTING.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Changelog](CHANGELOG.md)

## License

- Code: AGPL-3.0-or-later (`LICENSE`).
- Optional bundled reference-range dataset: CC BY-SA 4.0 (`LICENSE-DATA.md`), off by default until clinically reviewed.
- Third-party components: `THIRD_PARTY_NOTICES.md`.

## Building and testing

```bash
python3 tools/build.py --verify             # allowlisted, deterministic .ankiaddon (+ reproducibility check)
python tests/ci_run.py full v11 overlay_proof # headless suites on any OS (needs aqt[qt]==26.9.5)
python tests/manual_test_env.py              # isolated on-screen Anki with the built package
```

---

Created by Timothy Reiad.
