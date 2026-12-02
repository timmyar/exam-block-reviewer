# Security policy

## Reporting a vulnerability
Please report security issues **privately** using GitHub's *Report a vulnerability* button (Security tab → Advisories) on this repository, or email examblockreview@gmail.com with the subject "Security". Do not open a public issue.

Include the Anki version, operating system, add-on version and steps to reproduce. Please do **not** include real card content, collection files or credentials.

We aim to acknowledge reports within 7 days.

## Design notes
- The add-on never writes to the Anki collection. The only things it saves are local files in its own `user_files` folder.
- It makes no network requests. External links open only after an explicit click, and only for allow-listed `https://` URLs.
- Card HTML shown in read-only views runs in a sandboxed frame with remote scripts removed.
- Packages are built from an explicit file allowlist and scanned for secrets and personal paths before release. Each release lists its SHA-256 checksum.
