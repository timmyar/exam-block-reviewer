# Copyright (C) 2026 Exam Block Reviewer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local, profile-specific supplemental data (never stored in the Anki collection).

Layout: addons21/exam_block_reviewer/user_files/profiles/<profile>/
  store.json     settings-like data (groups, notebook, bookmarks, goals, presets, session summaries)
  reviews.jsonl  append-only per-review extras keyed by Anki's revlog id (reveal time, confidence)
Contents are ids, numbers and user-written text only (no card text, no media).
store.json writes are atomic (temp file + replace) and versioned with forward migrations.
Nothing here syncs: it lives on this computer only (copy it with Export / Backup).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from typing import Any

SCHEMA_VERSION = 2

EMPTY: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "groups": [],          # analytics tag groups
    "notebook": [],        # persistent personal notes
    "bookmarks": {},       # cid(str) -> {"t": ts, "nid": nid}
    "mistakes": {},        # cid(str) -> {"type": str, "why": str, "t": ts}
    "exams": [],           # planner: {"name","date"}
    "goals": {"reviews": 0, "new": 0, "minutes": 0},
    "presets": [],         # user-defined study-mode presets
    "sessions": [],        # session summaries (aggregates only)
    "last_session": {},    # most recent session incl. revlog ids, for its report
    "onboarded": False,
}

MAX_SESSIONS = 400


def _migrate(data: dict) -> dict:
    v = int(data.get("schema_version", 1))
    if v < 2:
        # v1 had no "sessions"/"presets"; v2 adds them (and normalises bookmarks to dicts)
        data.setdefault("sessions", [])
        data.setdefault("presets", [])
        data.pop("reviews", None)
        bm = data.get("bookmarks", {})
        if isinstance(bm, list):
            data["bookmarks"] = {str(c): {"t": 0, "nid": 0} for c in bm}
        v = 2
    data["schema_version"] = v
    for k, default in EMPTY.items():
        data.setdefault(k, json.loads(json.dumps(default)))
    return data


class Store:
    def __init__(self, root: str, profile: str):
        self.profile = profile
        safe = re.sub(r"[^A-Za-z0-9._ -]", "_", profile or "default")[:80]
        self.dir = os.path.join(root, "profiles", safe)
        self.path = os.path.join(self.dir, "store.json")
        self.rpath = os.path.join(self.dir, "reviews.jsonl")
        self._extras: dict[int, dict] | None = None
        self.data = self._load()

    def _load(self) -> dict:
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                raise ValueError("not an object")
            return _migrate(raw)
        except FileNotFoundError:
            return _migrate(json.loads(json.dumps(EMPTY)))
        except (OSError, ValueError):
            # keep the unreadable file for inspection; start fresh rather than crash the reviewer
            try:
                shutil.copy2(self.path, self.path + f".corrupt-{int(time.time())}")
            except OSError:
                pass
            return _migrate(json.loads(json.dumps(EMPTY)))

    def save(self) -> None:
        os.makedirs(self.dir, exist_ok=True)
        if len(self.data["sessions"]) > MAX_SESSIONS:
            self.data["sessions"] = self.data["sessions"][-MAX_SESSIONS:]
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, self.path)

    # ---- per-review extras (append-only; an undo appends a tombstone)
    def append_review(self, rec: dict) -> None:
        os.makedirs(self.dir, exist_ok=True)
        with open(self.rpath, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        if self._extras is not None:
            if "undo" in rec:
                self._extras.pop(int(rec["undo"]), None)
            elif "rid" in rec:
                self._extras[int(rec["rid"])] = rec

    def review_extras(self) -> dict[int, dict]:
        if self._extras is None:
            out: dict[int, dict] = {}
            try:
                with open(self.rpath, encoding="utf-8") as f:
                    for line in f:
                        try:
                            rec = json.loads(line)
                        except ValueError:
                            continue
                        if "undo" in rec:
                            out.pop(int(rec["undo"]), None)
                        elif "rid" in rec:
                            out[int(rec["rid"])] = rec
            except OSError:
                pass
            self._extras = out
        return self._extras

    def clear_reviews(self) -> None:
        try:
            os.remove(self.rpath)
        except OSError:
            pass
        self._extras = {}

    def delete_all(self) -> None:
        for p in (self.path, self.rpath):
            try:
                os.remove(p)
            except OSError:
                pass
        self._extras = {}
        self.data = _migrate(json.loads(json.dumps(EMPTY)))

    # ---- convenience
    def export_json(self) -> str:
        return json.dumps({"exam_block_reviewer_backup": 1, "store": self.data,
                           "review_extras": list(self.review_extras().values())}, ensure_ascii=False, indent=1)

    def import_json(self, text: str) -> None:
        raw = json.loads(text)
        if not isinstance(raw, dict):
            raise ValueError("backup must be a JSON object")
        data = raw.get("store", raw) if raw.get("exam_block_reviewer_backup") else raw
        if not isinstance(data, dict):
            raise ValueError("backup has no data section")
        self.data = _migrate(data)
        self.save()
        extras = raw.get("review_extras")
        if isinstance(extras, list):
            self.clear_reviews()
            for rec in extras:
                if isinstance(rec, dict) and "rid" in rec:
                    self.append_review(rec)

    def clear(self, section: str | None = None) -> None:
        if section is None:
            self.data = _migrate(json.loads(json.dumps(EMPTY)))
        elif section == "reviews":
            self.clear_reviews()
            return
        elif section in EMPTY:
            self.data[section] = json.loads(json.dumps(EMPTY[section]))
        self.save()
