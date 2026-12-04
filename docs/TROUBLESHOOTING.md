# Troubleshooting

| Problem | Fix |
|---|---|
| "Incompatible" / won't install | Exam Block Reviewer 1.1.1 supports **Anki 26.09.4 and 26.09.5** (*Help → About*). If AnkiWeb says the add-on is "not available for your Anki version", check for an update of the add-on (*Tools → Add-ons → Check for Updates*) or of Anki, or wait for a build that lists your version. |
| Nothing changes when studying | Turn on *Tools → Exam Block mode* (⌘⇧U; Ctrl+Shift+U on Windows; Ctrl+Alt+U on Linux), then start a review. |
| Anki's top/bottom bars or another add-on's side panel disappeared | That's expected while the mode is on in the reviewer. They return when you leave the reviewer or turn the mode off. To keep other add-ons' panels visible, set `hide_side_panels` to `false` (*Tools → Add-ons → Exam Block Reviewer → Config*). |
| Space or Enter doesn't reveal the answer | A toolbar control has keyboard focus (after F6/Tab). Press **Esc** or click the card, then Space. |
| Shortcut conflicts with another add-on | Change `toggle_shortcut` in the config, then restart Anki. |
| Labs panel is empty | The bundled ranges are off until clinically reviewed. Click *Show bundled ranges (not clinically reviewed)*, or *Import CSV…* your own. |
| Highlights vanished | Highlights and strikeouts last for the session only. They carry over to the answer side only where the same text still appears. Card notes and bookmarks are kept between sessions. |
| Numbers or timers disappeared | Focus & Progress Visibility may be hiding them. Use *Settings → Focus & Progress → Full Progress*, or press Alt+R (eye button) to reveal them briefly. |
| Study Analytics looks empty | Check the Range and Deck filters at the top. Analytics read Anki's own review log. |
| Topics grouped oddly | Groups use each note's current tags. Edit the group to include or exclude tags, or limit it to one deck. |
| My notebook isn't on my other computer | Add-on data doesn't sync through AnkiWeb. Use *Settings → Privacy & data → Back up* and then *Restore*. |
| Card looks different from normal | The mode shows cards dark-on-light and left-aligned. For the original look, set `force_light_card_theme` to `false`, or turn the mode off. Card content itself is never changed. |
| Error dialog mentioning `exam_block_reviewer` | Turn the mode off, copy the error text into the feedback form, and send it. The add-on catches its own errors so Anki keeps working. |

## Roll back

1. Untick *Tools → Exam Block mode*. This takes effect immediately.
2. Or *Tools → Add-ons* → select **Exam Block Reviewer** → *Delete*, then restart Anki.
3. The add-on never writes to your collection, so nothing else needs undoing. If you made a backup before installing (*File → Create Backup*), it's there as a safety net: *File → Switch Profile → Open Backup…*.
