# Privacy policy

Exam Block Reviewer is an Anki add-on that runs entirely on your computer.

## What it does not do
- No telemetry, analytics beacons, crash reporting, accounts, advertising or tracking.
- No network requests. The only exception is a link that **you** click: the official lab-values page or a reference website you configured. These open in your default web browser.
- No AI or cloud services.
- It never writes to your Anki collection.

## What it stores, and where
The add-on keeps its own small data files in Anki's add-on folder, separately for each Anki profile:
`addons21/<add-on folder>/user_files/profiles/<profile>/`

| File | Contents |
|---|---|
| `store.json` | Your analytics groups, notebook entries and scratchpad, bookmarks (card IDs), mistake classifications, goals and exam dates, presets, lab favorites, and session summaries (counts and Anki review-log IDs) |
| `reviews.jsonl` | Per review, only if enabled: time to reveal, time on the answer, and your optional confidence, keyed by Anki's review-log ID |
| `labs.json` | Reference ranges you imported (optional) |

It stores identifiers, numbers and the text you write. It does not store card content or media. Card text appears on screen only, rendered from your collection when needed.

## Sync and backups
These files do **not** sync through AnkiWeb, AnkiHub or any other service. To move them to another computer, use *Study Analytics → Settings → Privacy & data → Back up all add-on data*, then *Restore* on the other computer. Anki's own backups do not include them.

## Deleting your data
*Study Analytics → Settings → Privacy & data* lets you clear timings, session history, mistake classifications or bookmarks, or delete everything for a profile. Uninstalling the add-on removes its folder, including `user_files`. None of this affects your collection.

## Optional support link
The **☕ Support this project** button opens buymeacoffee.com in your browser only when you click it. Nothing is sent from Anki. Payments are handled entirely by Buy Me a Coffee under its own terms.
