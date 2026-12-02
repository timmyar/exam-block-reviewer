# Test results: 1.1.0-beta.1 (Anki 26.09.4)

All suites run headless against **synthetic** collections (`tests/build_synthetic_env.py`), except the compatibility run, which uses an isolated copy of a real collection with a real add-on set. Run them with `python tests/ci_run.py <suite …>`.

| Suite | Checks | What it proves |
|---|---|---|
| `test_analytics_unit.py` | 21 | Fast, no GUI. DST and rollover day boundaries (New York), labels east of UTC+12 (Auckland), half-hour zones (Kolkata), custom ranges, forecast with filtered decks, deck filter by home deck, deleted-card handling, range-independent trends, tag prefix matching |
| `full` | 67 | Reviewer behaviour: native rating through Anki, undo, block rollover and exact totals, sidebar dots and modes, read-only previous cards, keyboard routing, labs, timers, toolbar restore |
| `v11` | 70 | Analytics against independent SQL:<br>• counts, first-attempt vs repeat, descendants, overlap, drill-down, AND/OR, exclusions, weaknesses, tag tree<br>• benchmark on 150k reviews<br>Store: migration, profile isolation, corruption recovery, undo tombstones, backup round trip<br>Focus & Progress: presets, reveal<br>Reviewer: bookmarks, confidence, timing, persistent notes, calculator, unit conversions, lab favorites<br>Support popup only on click; session summary; all dashboard pages; read-only Mistake Review; CSV formula guard<br>Presets never touch deck options; dashboard leaves the collection unchanged |
| `native` | 18 | Anki's own marked star / flag:<br>• position and no-overlap geometry; all 7 colours; answer side<br>• display-only hiding; dark mode; sidebar minis<br>• separation from exam flags and bookmarks; analytics filters<br>• card transitions; undo |
| `focus` | 16 | Each of the 10 Focus & Progress toggles hides only its own element; no leftover whitespace; repeated dashboard open/close memory check |
| `overlay_proof` | 13 | Collection byte-identical without a rating; reviewer HTML/DOM identical with the mode off vs on |
| `soak` | 4 | 500+ ratings in one session: each recorded once, timings stored, no latency drift |
| `realdash` | owner-only | Isolated copy of a real collection with the owner's add-ons: real-history analytics vs SQL, timings, all dashboard pages, ratings + undo, collection fingerprint unchanged (not in CI; needs private data) |

## Cross-platform status
- macOS (local, Apple Silicon): all suites pass.
- GitHub Actions (ubuntu-24.04, windows-latest, macos-latest), on build `160ef05` before the native-indicator work: `full`, `v11`, `overlay_proof` and `soak` passed on Linux and macOS. On Windows, `full`, `v11` and `overlay_proof` passed; `soak` failed on a Unix-only import in the test, which has since been fixed.
- **Still to do:** cross-platform runs of the newest commits, including the `native` and `focus` suites. They are pending until Actions runs again.

## Performance
| Measure | Result |
|---|---|
| Analytics over 150,646 synthetic reviews | load 122–154 ms; overview 280–314 ms; group report 355–382 ms (background thread) |
| Reviewer, 500+ ratings | median show-answer + rate cycle 105–126 ms; no drift between the first and last 100 |
| Memory | soak peak RSS growth 0–19 MB |

The review path's added cost per answer is one primary-key query plus one small file append. Analytics never run while you review.

## On-screen acceptance notes

- **Passed on screen:**
  - Retina 2× rendering on the built-in display;
  - audio autoplay and replay;
  - Space and 3 rating identical to an unmodified-reviewer control, with deck changes limited to native counters (`mod`, `newToday`, `timeToday`);
  - flags, highlights and notes, with notes unchanged;
  - read-only guard;
  - Labs: bundled data, import, SI column, NBME link, clear;
  - calculator, pause, end and settings;
  - keyboard: F6/Tab, Enter on sidebar, Alt+S menu with arrows, digits routed to the calculator, dialog role / aria-modal / label / focus trap;
  - turning the mode off;
  - disable and uninstall;
  - install via the `.ankiaddon`.
- **Fullscreen:** passed in on-screen runs where macOS granted window activation. In the final run macOS didn't activate the window, so Anki's own fullscreen toggle couldn't act.
- **Not passed on screen (A3 undo, A8 100-card session, rating after the keyboard walkthrough):** macOS refused to activate the test window, so most keys had to be delivered as Anki shortcut signals. The add-on-off control shows the same undo outcome with that delivery method, so these come from the harness. The same behaviours pass headless.
- **Manual confirmation recommended:** the owner should do a 5-minute manual check of undo and a long session in a normal Anki window.

## Not tested

- Windows and Linux on screen (headless CI only).
- Anki versions other than 26.09.4.
- Screen readers (VoiceOver/NVDA).
- Live AnkiWeb or AnkiHub sync.
- The AMBOSS add-on.
