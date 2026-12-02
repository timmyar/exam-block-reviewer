# Licensing and content audit (updated 2026-11-30)

"PASS" means no known blocker in the evidence reviewed. It is not a legal guarantee; professional legal review is recommended before public release.

| Gate | Status | Evidence |
|---|---|---|
| Project license | PASS | `LICENSE` = GNU AGPLv3 text from gnu.org (sha256 0d96a4ff…abcb0). Anki itself declares `AGPL-3.0-or-later` (aqt/anki dist-info METADATA), so the licenses are compatible. SPDX headers are in `__init__.py`, `main.py`, `ebr.js` and `ebr.css`. |
| Third-party notices | PASS | `THIRD_PARTY_NOTICES.md` lists the exact Bootstrap Icons glyphs used and the full MIT text (copyright "2019-2024 The Bootstrap Authors"). Both files are shipped inside the package. |
| Exam-derived lab data | PASS | None bundled. The builder rejects exam-specific terms. |
| Public lab dataset | PASS (license) / PENDING (clinical review) | 48 analytes adapted from Wikipedia rev 1374126566 under CC BY-SA 4.0 (`LICENSE-DATA.md`). Every bound is verified against a non-exam-prep citation; 48/48 automated checks and 47/48 independent consensus checks pass. Clinical reviewer sign-off is pending. |
| Name, branding, interface wording | PASS for beta; legal review before public | New name, palette, original prev/next/end/flag/flask glyphs, rewritten strings, no gradient replicas. The workflow remains exam-style by design. |
| Trademark mentions | PASS (nominative) | "NBME" appears only as a link label and in the non-affiliation notice. |
| Proprietary or personal content in package | PASS | The allowlist builder scans every packaged file for exam text, tokens/JWTs, local paths, e-mail addresses, collection references and personal names: 0 hits. |
| Screenshots and fixtures | PASS | Synthetic-only cards and generated images (`tests/build_synthetic_env.py`). No third-party media. |
| Reproducible build | PASS | `python3 tools/build.py --verify` rerun 2026-11-30: identical sha256 across clean copies with randomized mtimes (`ea542a271d3084a8a25726bae6060a27dc0a1ca9676aa9d29bce428b3ff322a7`). |
| Distribution model | Owner decision (2026-12-02) | Free and open source on AnkiWeb and GitHub under AGPL-3.0-or-later; complete source public; optional Buy Me a Coffee donations; no DRM, ads or paywalls | OK |
| Telemetry and privacy | PASS | No network APIs in the code (docs/PRIVACY_AND_RESEARCH.md). |
| Research framing | PASS | Future study described only as a separate IRB/consent/preregistered project. No outcome claims. |
