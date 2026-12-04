**Exam Block Reviewer — settings**

Most people never need this file. Use the **Settings** menu in the exam toolbar (Study mode, Hide progress, Appearance) or **Tools → Exam Block Study Analytics → Settings** (searchable, with descriptions). Every setting is presentation-only: none changes Anki scheduling, FSRS, review counts, deck options or daily limits.

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `false` | Whether Exam Block mode is on. Toggle with **Tools → Exam Block mode** or the shortcut. |
| `toggle_shortcut` | `auto` | Shortcut for the toggle. `auto` = ⌘⇧U on macOS, Ctrl+Shift+U on Windows, **Ctrl+Alt+U on Linux** (avoids the desktop Unicode-entry key). Any Qt key sequence works. Restart Anki after changing. |
| `block_size` | `20` | Cards per block in the sidebar counter (1–100). Blocks roll over automatically; reviewing is continuous. |
| `timer_mode` | `"untimed"` | `"untimed"` or `"timed"`. Timers are display-only and never grade, bury, suspend or end anything. |
| `block_minutes` | `30` | Block timer length when timed. |
| `day_hours` | `8` | Session timer length when timed. |
| `text_scale` | `100` | Card text size in percent (100 / 125 / 150 / 200). |
| `color_theme` | `"default"` | `"default"` (dark text on white) or `"dark"`. |
| `show_strikeout` | `true` | Show or hide strikeouts. |
| `highlight_on_select` | `true` | Drag-selecting card text highlights it. Hold **Alt/⌥** while selecting to strike out instead. |
| `pin_rating_buttons` | `true` | Keep Show Answer / rating buttons visible at the bottom when a card is long. |
| `show_intervals` | `true` | Show Anki's next-interval text on the rating buttons. |
| `show_remaining_counts` | `true` | Show Anki's new / learning / review counts next to the block info. |
| `hide_template_timer` | `true` | Hide a countdown-timer element (`.timer`) that some popular note types include. |
| `force_light_card_theme` | `true` | Show cards dark-on-light even when Anki is in night mode. |
| `question_max_width` | `760` | Maximum width (px) of the card column. `0` = no limit. |
| `card_position` | `"center"` | `center`, `original` (left, as in Anki), `left`, `right` or `full`. Moves the add-on's container only; card templates are untouched. |
| `text_align` | `"left"` | `left`, `template` (as the note type defines) or `center`. Independent of `card_position`. |
| `card_padding` | `30` | Side padding in px. |
| `center_rating_buttons` | `true` | Center the rating buttons under the card. |
| `hide_side_panels` | `true` | While the mode is on, temporarily hide side/top panels that other add-ons dock into the main window. They are restored when you leave the reviewer or turn the mode off. |
| `use_bundled_lab_data` | `false` | Show the bundled 48 general reference ranges (CC BY-SA 4.0). Off by default until they have been clinically reviewed; the Labs panel offers a button to turn them on. |
| `sidebar_mode` | `"dots"` | Sidebar appearance: `classic` (monochrome dots), `dots` (dot coloured by your Anki rating), `numbers` (number coloured), `rows` (subtle row tint). Again = red, Hard = amber, Good = green, Easy = blue, not yet rated = gray. Also under Settings → Sidebar Appearance. Display only. |
| `show_official_lab_link` | `true` | Show a link in the Labs panel that opens NBME's official laboratory-values page in your browser. |
| `debug_timing` | `false` | Write render timings to `user_files/timing.log` on your computer. Nothing is ever sent anywhere. |

**Labs panel.** Bundled: 48 general reference ranges (CC BY-SA 4.0, see `LICENSE-DATA.md`), **off by default** until clinically reviewed. **Labs → Import CSV…** loads your own (`category,test,conventional,si`; see `labs_template.csv`), stored only in this add-on's `user_files` folder; *Clear* returns to the bundled data.

**Keyboard:** F6 moves focus into the exam toolbar (Shift+F6: sidebar); Tab/Shift+Tab move between controls; Enter or Space activates the focused control; Esc returns focus to the card. Alt/⌥ shortcuts: L Labs, N Notes, C Calculator, S Settings, P Pause, E End, F Flag, [ / ] Previous/Next, H highlight selection, X strike out selection.

Highlights, strikeouts, flags and notes are session-only and are never written to your notes, cards, tags or scheduling.

**Focus & Progress Visibility** (presentation only; hidden values are still calculated; Alt+R reveals them briefly)

| Key | Default | Meaning |
|---|---|---|
| `progress_preset` | `"full"` | `full` (show everything), `block` (only progress within the current block), `onecard` (no numbers or timers), `custom` (set automatically when you change a toggle). |
| `show_remaining_counts`, `show_block_total`, `show_block_number`, `show_card_position`, `show_sidebar_numbers`, `show_block_timer`, `show_session_timer`, `show_eta`, `show_goal_progress`, `show_intervals` | `true` | Individual show/hide toggles. Progress presets never change `show_intervals` (the rating buttons' next-review times). |
| `show_card_timer` | `false` | Per-card question/answer timer in the footer. |

**Appearance**

| Key | Default | Meaning |
|---|---|---|
| `rating_palette` | `"standard"` | `standard`, `colorblind` or `custom` (uses `rating_colors`). |
| `rating_colors` | `{}` | Custom colours, e.g. `{"again": "#b42318"}` (hex). |
| `color_rating_buttons` | `false` | Colour the Again/Hard/Good/Easy buttons with the rating colours above. Off: exam-style teal buttons. |
| `sidebar_width` | `105` | Sidebar width in pixels (70–260). |
| `sidebar_compact`, `sidebar_collapsed` | `false` | Compact rows / collapse the sidebar. |
| `accent_color` | `""` | Toolbar accent colour (hex); empty = default. |
| `reduced_motion` | `false` | Turn off animations. |
| `show_labs_button`, `show_notes_button`, `show_calc_button` | `true` | Toolbar buttons. |
| `toolbar_link` | `true` | "Analytics" link in Anki's top toolbar (restart to apply). |

**Study tools & reports**

| Key | Default | Meaning |
|---|---|---|
| `persist_notes` | `true` | Keep card notes between sessions (local Notebook). |
| `confidence_prompt` | `false` | Optional Low/Medium/High confidence buttons before revealing. Never required. |
| `record_review_times` | `true` | Store time-to-reveal and confidence per review, locally, for analytics. |
| `auto_pause_minutes` | `0` | Pause after this many minutes without input (0 = off). Never reveals or rates. |
| `image_viewer` | `true` | Double-click a card image to zoom, pan, rotate and adjust brightness/contrast. Media files are never changed. |
| `summary_trigger` | `"deck"` | When to show the session summary on Anki's deck screen: `deck`, `session`, `daily`, `block` (short note only), `manual`, `never`. |
| `study_preset` | `"standard"` | Current study mode: `standard`, `exam`, `focus`, or `custom` (set automatically when your settings no longer match a mode). A mode changes presentation only. |
| `intro_dismissed` | `false` | Hide the one-time "turn on Exam Block mode" note on the deck screen. |
| `shortcuts` | `{}` | Alt+key overrides, e.g. `{"labs": "L"}`. Conflicting keys are refused. |
| `reference_links` | Wikipedia, PubMed, MedlinePlus | `[{"name", "url"}]`; `https://` only; `{q}` = selected text. |

Add-on data (notebook, groups, goals, timings) is stored per profile in this add-on's `user_files/profiles/` folder, never in your collection, and does not sync through AnkiWeb.
