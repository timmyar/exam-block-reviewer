# Compatibility

| Environment | Status | Evidence |
|---|---|---|
| Anki 26.09.4 (point version 260904), macOS | **Supported** | Automated headless suites (`full`, `v11`, `overlay_proof`) and on-screen acceptance tests |
| Anki 26.09.4, Windows | **Supported (automated)** | GitHub Actions `windows-latest` runs the same headless suites |
| Anki 26.09.4, Linux | **Supported (automated)** | GitHub Actions `ubuntu-24.04` runs the same headless suites |
| Other Anki versions | **Not supported yet** | `manifest.json` restricts installs to 260904. The add-on uses reviewer internals that change between releases, so broader support will be added only once tested |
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
The 1.0 beta was tested alongside a large real-world add-on set (50/50 compatibility checks), including AnkiHub, AMBOSS, image-occlusion and dock-panel add-ons. That check is being repeated for 1.1. Side panels that other add-ons attach to the main window are hidden while the exam layout is active, and restored afterwards. Turn this off with *Hide other add-ons' side panels*.

## Private Anki interfaces
The add-on wraps `Reviewer._answerCard`, `Reviewer.onEnterKey`, the toolbar `show` methods and the reviewer's `_showQuestion` / `_showAnswer` JavaScript hooks. All other integration uses public `gui_hooks`. Every wrapper passes straight through to Anki when the mode is off, and errors inside the add-on are caught so Anki keeps working.
