# Contributing

Thanks for helping medical students study better.

## Ground rules
1. **Never write to the user's collection.** Notes, cards, decks, tags, scheduling, review history, FSRS and media are read-only for this add-on. Supplemental data goes in the local store (`storage.py`).
2. **Never grade twice, and never grade by accident.** All grading goes through Anki's own `Reviewer._answerCard`, triggered by the user.
3. **Presentation only.** Settings and presets must not change Anki scheduling, limits or deck options.
4. **No network, telemetry, external services, ads or licence-activation checks.**
5. **No proprietary content.** Don't add copyrighted exam material, resource text, or competitors' code or assets. Use synthetic cards in tests and screenshots.
6. **Accessibility.** Keyboard reachable, labelled controls, and never colour alone.

## Development
- Code layout:
  - `main.py`: reviewer integration;
  - `analytics.py`: read-only analytics;
  - `dashboard.py` + `web/dash.*`: the Study Analytics window;
  - `storage.py`: the local store;
  - `web/ebr.*`: the reviewer UI.
- Run the headless suites: `python tests/ci_run.py full v11 overlay_proof`. You need `aqt[qt]` at the supported Anki version.
- Build: `python3 tools/build.py --verify`. The package must be reproducible, and new files must be added to the allowlist.
- Add a regression check in `tests/driver_addon/` for every behaviour you add or fix.

## Licensing
By contributing you agree that your contribution is licensed under AGPL-3.0-or-later.
