# Privacy, and possible future research

## Privacy (applies to every build)

- **No network access by the add-on.** No telemetry, analytics, crash reporting or update checks. The code contains no `fetch`, `XMLHttpRequest`, `WebSocket`, `urllib` or `requests` calls. The only outbound action is opening a link in your browser when *you* click it: the NBME page, or the optional support URL.
- **No collection access beyond reading.** It reads card HTML through Anki and reads Anki's interval labels. It writes nothing to the collection.
- **Local files only:**
  - the add-on's own settings (`meta.json`, managed by Anki);
  - optionally `user_files/labs.json` (your imported ranges);
  - optionally `user_files/timing.log` (local render timings, only when `debug_timing` is on).
- Card content is never transmitted. Remote scripts that *your own* note templates load still run, exactly as they do in Anki's normal reviewer. In the read-only "previous card" view they are deliberately not re-run.

## Possible future educational research

Any study of this tool (for example a randomized comparison at a university) would be a **separate future project**. It is not evidence for this release, and this release makes no learning-outcome claims. Before any data collection, such a study would need:

1. Institutional Review Board (IRB) review and approval.
2. Informed consent, with voluntary participation and the right to withdraw.
3. A preregistered protocol and analysis plan.
4. A separate, clearly labelled research build or companion tool with **opt-in** data collection limited to the protocol, de-identification, secure storage, and a data-retention and deletion policy.

The public add-on will keep **no telemetry by default**. Nothing in the current code collects or transmits study data.
