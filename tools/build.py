#!/usr/bin/env python3
"""Deterministic, allowlist-based builder for the .ankiaddon package.

    python3 tools/build.py            # builds dist/exam_block_reviewer-<version>.ankiaddon
    python3 tools/build.py --verify   # builds twice from temp copies with scrambled mtimes; hashes must match

Only files listed in ALLOWLIST are packaged. Every packaged file is scanned for forbidden content.
Zip entries are sorted, timestamps fixed to 1980-01-01, permissions normalised -> byte-identical output.
"""
from __future__ import annotations

import hashlib, json, os, random, re, shutil, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "exam_block_reviewer")
# archive path -> source path (relative to ROOT)
ALLOWLIST = {
    "__init__.py": "src/exam_block_reviewer/__init__.py",
    "main.py": "src/exam_block_reviewer/main.py",
    "storage.py": "src/exam_block_reviewer/storage.py",
    "analytics.py": "src/exam_block_reviewer/analytics.py",
    "reports.py": "src/exam_block_reviewer/reports.py",
    "dashboard.py": "src/exam_block_reviewer/dashboard.py",
    "manifest.json": "src/exam_block_reviewer/manifest.json",
    "config.json": "src/exam_block_reviewer/config.json",
    "config.md": "src/exam_block_reviewer/config.md",
    "labs_dataset.json": "src/exam_block_reviewer/labs_dataset.json",
    "labs_template.csv": "src/exam_block_reviewer/labs_template.csv",
    "web/ebr.js": "src/exam_block_reviewer/web/ebr.js",
    "web/ebr.css": "src/exam_block_reviewer/web/ebr.css",
    "web/dash.js": "src/exam_block_reviewer/web/dash.js",
    "web/dash.css": "src/exam_block_reviewer/web/dash.css",
    "LICENSE": "LICENSE",
    "THIRD_PARTY_NOTICES.md": "THIRD_PARTY_NOTICES.md",
    "LICENSE-DATA.md": "LICENSE-DATA.md",
}
IGNORED_IN_SRC = {"__pycache__", ".DS_Store", "meta.json", "user_files"}
FORBIDDEN = [
    (r"(?i)usmle", "exam trademark / legacy name"),
    (r"(?i)step\s*1", "exam-specific wording"),
    (r"data-addon=\"eyJ|eyJhbGciOi", "embedded token / JWT"),
    (r"(?i)ankihub-user-id", "AnkiHub user identifier"),
    (r"/Users/[A-Za-z0-9._-]+|C:\\\\Users\\\\", "local user path"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "e-mail address"),
    (r"(?i)\.anki2|\.colpkg|collection\.media", "collection data reference"),
    (r"(?i)year-old (man|woman)", "exam-style vignette text"),
]
# Personal terms (names, IDs) to block are kept OUT of the repository: one per line in the
# git-ignored file tools/private_terms.txt (optional).
_pt = os.path.join(ROOT, "tools", "private_terms.txt")
if os.path.isfile(_pt):
    for _t in open(_pt, encoding="utf-8"):
        _t = _t.strip()
        if _t and not _t.startswith("#"):
            FORBIDDEN.append((r"(?i)" + re.escape(_t), "private term"))
ALLOWED_EXCEPTIONS = {  # file -> patterns allowed in it (with reason)
    "LICENSE": {r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"},          # FSF address text in GPL boilerplate
    "THIRD_PARTY_NOTICES.md": {r"(?i)usmle"},                                # non-affiliation statement
}

# Public identity the owner approved for release (2026-12-02): these exact strings are masked
# before scanning, so the e-mail and private-term rules still catch anything else.
APPROVED_PUBLIC = ("Created by Timothy Reiad", "examblockreview@gmail.com")


def check_tree() -> list[str]:
    problems = []
    wanted = {v for v in ALLOWLIST.values() if v.startswith("src/")}
    for dirpath, dirnames, filenames in os.walk(SRC):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_IN_SRC]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            if fn not in IGNORED_IN_SRC and rel not in wanted:
                problems.append(f"not in allowlist (excluded, please review): {rel}")
    for arc, rel in ALLOWLIST.items():
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p) or os.path.islink(p):
            problems.append(f"missing or symlinked: {rel}")
    return problems


def scan(root: str) -> list[str]:
    hits = []
    for arc, rel in sorted(ALLOWLIST.items()):
        text = open(os.path.join(root, rel), encoding="utf-8", errors="replace").read()
        for ok in APPROVED_PUBLIC:
            text = text.replace(ok, "#" * len(ok))
        for pat, why in FORBIDDEN:
            if pat in ALLOWED_EXCEPTIONS.get(arc, set()):
                continue
            for m in re.finditer(pat, text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{arc}:{line}: {why}: {m.group(0)[:40]!r}")
    return hits


def build(root: str, out_path: str) -> str:
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for arc in sorted(ALLOWLIST):
            data = open(os.path.join(root, ALLOWLIST[arc]), "rb").read()
            zi = zipfile.ZipInfo(arc, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 3
            zi.external_attr = 0o100644 << 16
            z.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return hashlib.sha256(open(out_path, "rb").read()).hexdigest()


def main() -> int:
    problems = check_tree()
    for p in problems:
        print("TREE:", p)
    hits = scan(ROOT)
    for h in hits:
        print("SCAN:", h)
    if any(p.startswith("missing") for p in problems) or hits:
        print("BUILD REFUSED")
        return 1
    version = json.load(open(os.path.join(SRC, "manifest.json")))["human_version"]
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", f"exam_block_reviewer-{version}.ankiaddon")
    digest = build(ROOT, out)
    with open(out + ".sha256", "w") as f:
        f.write(f"{digest}  {os.path.basename(out)}\n")
    print(f"built {os.path.relpath(out, ROOT)}  sha256={digest}  files={len(ALLOWLIST)}")
    if "--verify" in sys.argv:
        digests = set()
        for i in range(2):
            tmp = tempfile.mkdtemp(prefix="ebr_clean_")
            for rel in ALLOWLIST.values():
                dst = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(os.path.join(ROOT, rel), dst)
                t = random.randint(10**9, 2 * 10**9)
                os.utime(dst, (t, t))  # simulate a fresh checkout with different mtimes
            digests.add(build(tmp, os.path.join(tmp, "out.ankiaddon")))
        digests.add(digest)
        print("reproducible:", len(digests) == 1, sorted(d[:16] for d in digests))
        return 0 if len(digests) == 1 else 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
