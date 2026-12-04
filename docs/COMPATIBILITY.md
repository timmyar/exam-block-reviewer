# Compatibility

| Environment | Status | Evidence |
|---|---|---|
| Anki 26.09.5 (point version 260905), macOS | **Supported** | 1.1.1: all headless suites pass with the official 26.09.5 app and with the official PyPI wheels (Anki 26.09.5 only changed how JavaScript alert/confirm dialogs are shown) |
| Anki 26.09.4 (point version 260904), macOS | **Supported** | Automated headless suites (`full`, `v11`, `overlay_proof`) and on-screen acceptance tests (1.1.0) |
| Anki 26.09.4 / 26.09.5, Windows | **Supported (automated tests)** | GitHub Actions `windows-latest`: all headless suites pass. Anki draws no card flags on CI runners, so the 8 flag-display checks (and the scroll-key checks) are verified on macOS only. Not yet tested on screen by the developer |
| Anki 26.09.4 / 26.09.5, Linux | **Supported (automated tests)** | GitHub Actions `ubuntu-24.04`: all suites pass except one layout check: with every progress indicator on, the counts can overlap Previous/Next in a ~700 px-wide window ([#1](https://github.com/timmyar/exam-block-reviewer/issues/1), fix planned for a later update). Not yet tested on screen by the developer |
| Other Anki versions | **Not supported yet** | `manifest.json` restricts installs to 260904–260905. The add-on uses reviewer internals that change between releases, so broader support will be added only once tested |
| Retina / HiDPI, full screen, window resizing | Verified on macOS | On-screen acceptance A9 |
| Screen readers | Partially verified | Controls carry ARIA roles and labels; not yet tested with VoiceOver or NVDA |

## Anki features
| Feature | Status |
|---|---|
| Again / Hard / Good / Easy, custom answer keys, FSRS and SM-2 scheduling, undo | Unchanged: grading is always Anki's own |
| Cloze, typed answers, image occlusion, audio, hint fields | Native behaviour kept (image occlusion images are excluded from the image viewer) |
| Filtered decks, learning/relearning cards that come back in a session | Handled; each occurrence gets its own slot in the sidebar |
| Profiles | Add-on data is stored per profile |
| AnkiWeb sync | Unaffected; add-on data is local and does not sync |

## Other add-ons
The 1.0 beta was tested alongside a large real-world add-on set (50/50 compatibility checks), including AnkiHub, AMBOSS, image-occlusion and dock-panel add-ons. 1.1 has not been re-checked against that set, so no compatibility claim is made for specific add-ons; please report any conflict as an issue. Side panels that other add-ons attach to the main window are hidden while the exam layout is active, and restored afterwards. Turn this off with *Hide other add-ons' side panels*.

## Private Anki interfaces
The add-on wraps `Reviewer._answerCard`, `Reviewer.onEnterKey`, the toolbar `show` methods and the reviewer's `_showQuestion` / `_showAnswer` JavaScript hooks. All other integration uses public `gui_hooks`. Every wrapper passes straight through to Anki when the mode is off, and errors inside the add-on are caught so Anki keeps working.
