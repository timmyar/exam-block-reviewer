# Copyright (C) 2026 Exam Block Reviewer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exam Block Reviewer — reviewer integration.

Design rules (see README):
* Runtime only. No note, card, template, tag, deck, scheduling or config data in the
  collection is written by this add-on. Grading only ever happens through Anki's own
  Reviewer._answerCard, triggered by the user.
* When the mode is off nothing is injected into the reviewer and every wrapper below
  passes straight through to Anki's original code.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any

import aqt
from anki.hooks import wrap
from aqt import gui_hooks, mw
from aqt.qt import QAction, QKeySequence, QTimer, QWidget, qconnect
from aqt.reviewer import Reviewer
from aqt.toolbar import BottomWebView, TopWebView
from aqt.utils import tooltip

from . import storage

ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
ADDON_FOLDER = mw.addonManager.addonFromModule(__name__)
WEB_BASE = f"/_addons/{ADDON_FOLDER}/web"
USER_FILES = os.path.join(ADDON_DIR, "user_files")

DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "toggle_shortcut": "auto",
    "block_size": 20,
    "timer_mode": "untimed",
    "block_minutes": 30,
    "day_hours": 8,
    "text_scale": 100,
    "color_theme": "default",
    "show_strikeout": True,
    "highlight_on_select": True,
    "pin_rating_buttons": True,
    "show_intervals": True,
    "show_remaining_counts": True,
    "hide_template_timer": True,
    "force_light_card_theme": True,
    "question_max_width": 760,
    # Card layout & readability (add-on containers only). Defaults = the Standard study mode;
    # "original" (left, 700 px) is one click away under Appearance.
    "card_position": "center",
    "text_align": "left",
    "card_padding": 30,
    "center_rating_buttons": True,
    "hide_side_panels": True,
    "show_official_lab_link": True,
    "use_bundled_lab_data": False,
    "sidebar_mode": "dots",
    # Focus & Progress Visibility (presentation only)
    "progress_preset": "full",
    "show_block_number": True,
    "show_block_total": True,
    "show_card_position": True,
    "show_sidebar_numbers": True,
    "show_block_timer": True,
    "show_session_timer": True,
    "show_eta": True,
    "show_goal_progress": True,
    "show_card_timer": False,
    # Anki's own marked star / coloured flag (display only; never changes the mark or flag)
    "show_native_mark": True,
    "show_native_flag": True,
    "sidebar_native_indicators": False,
    # appearance
    "rating_palette": "standard",
    "rating_colors": {},
    "color_rating_buttons": False,
    "sidebar_width": 105,
    "sidebar_collapsed": False,
    "sidebar_compact": False,
    "accent_color": "",
    "reduced_motion": False,
    "show_labs_button": True,
    "show_notes_button": True,
    "show_calc_button": True,
    # study tools
    "persist_notes": True,
    "confidence_prompt": False,
    "record_review_times": True,
    "auto_pause_minutes": 0,
    "break_minutes": 0,
    "image_viewer": True,
    "summary_trigger": "deck",
    "study_preset": "standard",
    "intro_dismissed": False,
    "shortcuts": {},
    "reference_links": [
        {"name": "Wikipedia", "url": "https://en.wikipedia.org/w/index.php?search={q}"},
        {"name": "PubMed", "url": "https://pubmed.ncbi.nlm.nih.gov/?term={q}"},
        {"name": "MedlinePlus", "url": "https://vsearch.nlm.nih.gov/vivisimo/cgi-bin/query-meta?v%3Aproject=medlineplus&query={q}"},
    ],
    "toolbar_link": True,
    "debug_timing": False,
}
VIS_KEYS = ["show_remaining_counts", "show_block_total", "show_block_number", "show_card_position", "show_sidebar_numbers",
            "show_block_timer", "show_session_timer", "show_eta", "show_goal_progress", "show_intervals"]
# Progress-visibility presets. Rating interval labels (show_intervals) belong to the rating
# buttons, not to progress, so no progress preset changes them.
_PROGRESS_KEYS = [k for k in VIS_KEYS if k != "show_intervals"]
PROGRESS_PRESETS: dict[str, dict[str, bool]] = {
    "full": {k: True for k in _PROGRESS_KEYS},
    # only progress inside the current block; overall workload hidden
    "block": {**{k: True for k in _PROGRESS_KEYS}, "show_remaining_counts": False, "show_block_total": False,
              "show_session_timer": False, "show_eta": False, "show_goal_progress": False},
    # no numbers or timers at all
    "onecard": {k: False for k in _PROGRESS_KEYS},
}
# The single user-facing "Study mode" concept. A mode changes presentation and optional tools
# only: never Anki scheduling, deck options, FSRS, review order or grading.
_LAYOUT_CENTERED = {"card_position": "center", "question_max_width": 760, "center_rating_buttons": True}
STUDY_MODES: dict[str, dict] = {
    "standard": {"name": "Standard", "desc": "Comfortable everyday reviewing: centered card, progress shown, sidebar coloured by your ratings, no countdown.",
                 "values": {"progress_preset": "full", "show_intervals": True, "sidebar_mode": "dots", "sidebar_collapsed": False,
                            "timer_mode": "untimed", **_LAYOUT_CENTERED, "confidence_prompt": False}},
    "exam": {"name": "Exam", "desc": "Exam-style blocks: block countdown timer, plain sidebar, no interval hints on the rating buttons.",
             "values": {"progress_preset": "full", "show_intervals": False, "sidebar_mode": "classic", "sidebar_collapsed": False,
                        "timer_mode": "timed", **_LAYOUT_CENTERED, "confidence_prompt": False}},
    "focus": {"name": "Focus", "desc": "Just the card: no numbers or timers, sidebar collapsed. Press Alt+R to peek at progress.",
              "values": {"progress_preset": "onecard", "show_intervals": True, "sidebar_mode": "dots", "sidebar_collapsed": True,
                         "timer_mode": "untimed", **_LAYOUT_CENTERED, "confidence_prompt": False}},
}


def _mode_values(mid: str) -> dict:
    vals = dict(STUDY_MODES[mid]["values"])
    return {**PROGRESS_PRESETS.get(vals.get("progress_preset"), {}), **vals}


def detect_mode(c: dict) -> str:
    """The built-in mode the current settings match exactly, else "custom" (honest check marks)."""
    return next((m for m in STUDY_MODES if all(c.get(k) == v for k, v in _mode_values(m).items())), "custom")


def apply_mode(mid: str) -> None:
    if mid not in STUDY_MODES:
        return
    set_many(STUDY_MODES[mid]["values"])
    _set_live("study_preset", mid)
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _valid_colors(v: Any) -> dict:
    if not isinstance(v, dict):
        raise ValueError
    return {k: str(v[k]) for k in ("again", "hard", "good", "easy") if k in v and _HEX.match(str(v[k]))}


SHORTCUT_ACTIONS = ("labs", "notes", "calc", "settings", "pause", "end", "flag", "bookmark", "highlight", "strike", "reveal",
                    "image", "prev", "next", "sidebar", "conf1", "conf2", "conf3")


def _valid_shortcuts(v: Any) -> dict:
    if not isinstance(v, dict):
        raise ValueError
    out = {k: str(v[k]).upper() for k in SHORTCUT_ACTIONS if k in v and re.match(r"^[A-Za-z0-9\[\]]$", str(v[k]))}
    if len(set(out.values())) != len(out):
        raise ValueError  # conflicting keys are refused as a whole
    return out


def _valid_links(v: Any) -> list:
    if not isinstance(v, list):
        raise ValueError
    out = []
    for x in v[:12]:
        if isinstance(x, dict) and str(x.get("url", "")).startswith("https://") and str(x.get("name", "")).strip():
            out.append({"name": str(x["name"]).strip()[:40], "url": str(x["url"]).strip()[:500]})
    return out


# keys the in-exam Settings menu / dashboard may change: (type, allowed set | range | validator)
LIVE_KEYS: dict[str, tuple] = {
    "text_scale": (int, {90, 100, 115, 125, 150, 175, 200}),
    "card_position": (str, {"original", "left", "center", "right", "full"}),
    "text_align": (str, {"left", "template", "center"}),
    "card_padding": (int, range(0, 201)),
    "center_rating_buttons": (bool, None),
    "color_theme": (str, {"default", "dark", "system"}),
    "show_strikeout": (bool, None),
    "timer_mode": (str, {"untimed", "timed"}),
    "block_minutes": (int, range(1, 601)),
    "block_size": (int, range(1, 101)),
    "use_bundled_lab_data": (bool, None),
    "sidebar_mode": (str, {"classic", "dots", "numbers", "rows"}),
    "progress_preset": (str, {"full", "block", "onecard", "custom"}),
    **{k: (bool, None) for k in VIS_KEYS},
    "show_card_timer": (bool, None),
    "show_native_mark": (bool, None),
    "show_native_flag": (bool, None),
    "sidebar_native_indicators": (bool, None),
    "rating_palette": (str, {"standard", "colorblind", "custom"}),
    "rating_colors": (_valid_colors, None),
    "color_rating_buttons": (bool, None),
    "sidebar_width": (int, range(70, 261)),
    "sidebar_collapsed": (bool, None),
    "sidebar_compact": (bool, None),
    "accent_color": (str, None),
    "reduced_motion": (bool, None),
    "question_max_width": (int, range(0, 2001)),
    "show_labs_button": (bool, None),
    "show_notes_button": (bool, None),
    "show_calc_button": (bool, None),
    "persist_notes": (bool, None),
    "confidence_prompt": (bool, None),
    "record_review_times": (bool, None),
    "auto_pause_minutes": (int, range(0, 241)),
    "break_minutes": (int, range(0, 241)),
    "image_viewer": (bool, None),
    "summary_trigger": (str, {"deck", "session", "daily", "block", "manual", "never"}),
    "study_preset": (str, None),
    "hide_side_panels": (bool, None),
    "pin_rating_buttons": (bool, None),
    "toolbar_link": (bool, None),
    "shortcuts": (_valid_shortcuts, None),
    "reference_links": (_valid_links, None),
}

_cfg_cache: dict[str, Any] | None = None


def cfg() -> dict[str, Any]:
    global _cfg_cache
    if _cfg_cache is None:
        c = dict(DEFAULTS)
        c.update(mw.addonManager.getConfig(__name__) or {})
        _cfg_cache = c
    return _cfg_cache


def save_cfg(c: dict[str, Any]) -> None:
    global _cfg_cache
    _cfg_cache = dict(c)
    mw.addonManager.writeConfig(__name__, dict(c))


def _on_config_updated(new_conf: dict) -> None:
    global _cfg_cache
    _cfg_cache = None
    _sync_action()
    if mw.state == "review":
        _reload_reviewer()


def enabled() -> bool:
    return bool(cfg().get("enabled"))


def active() -> bool:
    """Exam chrome is live: mode on *and* the reviewer is the current screen."""
    return enabled() and mw.state == "review" and mw.col is not None


# --------------------------------------------------------------------------- session


@dataclass
class Item:
    cid: int
    ease: int | None = None
    marked: bool = False
    note: str = ""
    conf: int = 0          # optional pre-answer confidence 1..3


@dataclass
class Session:
    block_no: int = 1
    items: list[Item] = field(default_factory=list)
    session_done: int = 0
    started: float = field(default_factory=time.monotonic)
    block_started: float = field(default_factory=time.monotonic)
    paused_total: float = 0.0
    block_paused: float = 0.0
    locked_at: float | None = None
    readonly_idx: int | None = None
    chrome_focus: str = ""  # "" | "control" | "calc" — keyboard focus is on an exam control
    log: list = field(default_factory=list)   # this session's ratings: {cid, nid, rid, ease, q_ms, a_ms, conf, marked}
    q_shown: float = 0.0
    a_shown: float = 0.0
    today_base: int | None = None              # reviews done today before this session started
    pace_ms: int = 0                            # recent typical time per card (from Anki's review log)
    deck_id: int = 0

    def block_size(self) -> int:
        try:
            n = int(cfg().get("block_size") or 20)
        except (TypeError, ValueError):
            n = 20
        return max(1, min(n, 100))

    def new_block(self) -> None:
        self.block_no += 1
        self.items = []
        self.block_started = time.monotonic()
        self.block_paused = 0.0

    def _paused_now(self) -> float:
        return (time.monotonic() - self.locked_at) if self.locked_at else 0.0

    def block_ms_left(self) -> int:
        el = time.monotonic() - self.block_started - self.block_paused - self._paused_now()
        return int((float(cfg().get("block_minutes") or 30) * 60 - el) * 1000)

    def day_ms_left(self) -> int:
        el = time.monotonic() - self.started - self.paused_total - self._paused_now()
        return int((float(cfg().get("day_hours") or 8) * 3600 - el) * 1000)


SESSION = Session()
_LABELS = {1: "Again", 2: "Hard", 3: "Good", 4: "Easy"}
_REMOTE_SCRIPT = re.compile(r"<script\b[^>]*\bsrc\s*=\s*[\"']?(?:https?:)?//[^>]*>\s*</script>", re.I)


def reset_session() -> None:
    global SESSION
    SESSION = Session()


# --------------------------------------------------------------------------- local store

_store: storage.Store | None = None


def store() -> storage.Store:
    """This profile's supplemental data (outside the collection)."""
    global _store
    prof = (mw.pm.name if getattr(mw, "pm", None) else None) or "default"
    if _store is None or _store.profile != prof:
        _store = storage.Store(USER_FILES, prof)
    return _store


def _session_baselines() -> None:
    s = SESSION
    if s.today_base is not None or mw.col is None:
        return
    try:
        cutoff_ms = (mw.col.sched.day_cutoff - 86400) * 1000
        s.today_base = int(mw.col.db.scalar("select count() from revlog where id > ? and ease between 1 and 4 and type != 4", cutoff_ms) or 0)
        recent = [t for (t,) in mw.col.db.execute("select time from revlog where ease between 1 and 4 and type != 4 order by id desc limit 200") if t > 0]
        recent.sort()
        s.pace_ms = recent[len(recent) // 2] if recent else 0
        s.deck_id = int(mw.col.decks.get_current_id())
    except Exception:
        s.today_base = 0


def _pace_ms() -> int:
    """Typical time per card: this session's recent cards, else Anki's recent review log."""
    xs = sorted(e["q_ms"] + e["a_ms"] for e in SESSION.log[-30:] if e.get("q_ms") is not None)
    if len(xs) >= 5 or (xs and not SESSION.pace_ms):
        return xs[len(xs) // 2]
    return SESSION.pace_ms  # 0 = no timing data yet: no estimate is shown


# --------------------------------------------------------------------------- state push


def _counts() -> dict | None:
    """Anki's remaining due counts for the current deck (new, learning, review)."""
    try:
        v3 = mw.reviewer._v3
        if not v3:
            return None
        a, b = v3.counts()  # Anki returns (counts, idx) or (idx, counts) depending on version
        counts, idx = (a, b) if isinstance(a, (list, tuple)) else (b, a)
        return {"n": int(counts[0]), "l": int(counts[1]), "r": int(counts[2]), "idx": idx}
    except Exception:
        return None


def _buttons() -> list[dict]:
    r = mw.reviewer
    out: list[dict] = []
    try:
        labels: list[str] = []
        if True:  # always computed; hidden by presentation settings only (allows temporary reveal)
            try:
                labels = list(mw.col.sched.describe_next_states(r._v3.states))
            except Exception:
                labels = []
        default = r._defaultEase()
        for ease, label in r._answerButtonList():
            try:
                key = mw.pm.get_answer_key(ease) or str(ease)
            except Exception:
                key = str(ease)
            out.append(
                {
                    "ease": ease,
                    "label": label,
                    "ivl": labels[ease - 1] if len(labels) >= ease else "",
                    "key": key,
                    "def": ease == default,
                }
            )
    except Exception as e:  # pragma: no cover - defensive
        print("exam_block_reviewer: buttons failed", e)
    return out


def _state(side: str) -> dict:
    s = SESSION
    n = s.block_size()
    items = []
    bookmarks = store().data.get("bookmarks", {})
    native = _native_status([it.cid for it in s.items])
    for i in range(max(n, len(s.items))):
        if i < len(s.items):
            it = s.items[i]
            st = "done" if it.ease is not None else "cur"
            items.append(
                {"s": st, "m": 1 if it.marked else 0, "nt": 1 if it.note else 0, "r": _LABELS.get(it.ease or 0, ""), "e": it.ease or 0,
                 "b": 1 if str(it.cid) in bookmarks else 0, "cf": it.conf,
                 "nf": native.get(it.cid, (0, 0))[0], "nm": native.get(it.cid, (0, 0))[1]}
            )
        else:
            items.append({"s": "todo", "m": 0, "nt": 0})
    counts = _counts()
    # Total blocks = ceil((cards already rated in earlier blocks + cards in this block + cards still
    # due after the current one) / block size). 100 due cards with blocks of 20 -> "Block 1 of 5".
    # Grows automatically if Again/learning cards come back later in the session.
    blocks = s.block_no
    if counts:
        remaining_after_current = max(0, counts["n"] + counts["l"] + counts["r"] - 1)
        seen = (s.block_no - 1) * n + len(s.items)
        blocks = max(s.block_no, math.ceil((seen + remaining_after_current) / n))
    c = cfg()
    return {
        "side": side,
        "idx": max(0, len(s.items) - 1),
        "n": max(n, len(s.items)),
        "block": s.block_no,
        "blocks": blocks,
        "items": items,
        "notes": {str(i): it.note for i, it in enumerate(s.items) if it.note},
        "session_done": s.session_done,
        "counts": counts,  # always sent; hidden by presentation settings only
        "eta_ms": (_pace_ms() * (counts["n"] + counts["l"] + counts["r"])) if counts else None,
        "pace_ms": _pace_ms(),
        "today": (s.today_base or 0) + s.session_done,
        "goal": int((store().data.get("goals") or {}).get("reviews") or 0),
        "active_ms": int((time.monotonic() - s.started - s.paused_total - s._paused_now()) * 1000),
        "buttons": _buttons() if side == "answer" else [],
        "timer": {
            "mode": c.get("timer_mode", "untimed"),
            "block_ms": s.block_ms_left(),
            "day_ms": s.day_ms_left(),
            "paused": s.locked_at is not None,
        },
        "cfg": {k: c.get(k) for k in DEFAULTS},
        "scratch": store().data.get("scratchpad", ""),
    }


def _native_status(cids: list[int]) -> dict[int, tuple[int, int]]:
    """Anki's own flag colour (0-7) and marked status for the cards in this block (read-only)."""
    if not cids or mw.col is None:
        return {}
    try:
        rows = mw.col.db.all(
            f"select c.id, c.flags & 7, n.tags from cards c join notes n on n.id = c.nid where c.id in ({','.join('?' * len(cids))})", *cids)
    except Exception:
        return {}
    return {cid: (int(fl), 1 if " marked " in f" {tags.lower()} " else 0) for cid, fl, tags in rows}


def _on_theme_change() -> None:
    """Anki's light/dark appearance changed (e.g. the device switched). Runs after Anki has updated the
    page's night-mode classes, so "Follow Anki / system" and the card's colours stay in step (#3)."""
    from aqt.theme import theme_manager

    night = bool(theme_manager.night_mode)
    QTimer.singleShot(100, _safe(lambda: mw.reviewer.web.eval(f"window.ExamBlock && ExamBlock.setNight({json.dumps(night)});")))


def push_state(side: str | None = None) -> None:
    if not active():
        return
    if side is None:
        side = "answer" if mw.reviewer.state == "answer" else "question"
    mw.reviewer.web.eval(f"window.ExamBlock && ExamBlock.update({json.dumps(_state(side))});")


# --------------------------------------------------------------------------- reviewer hooks


def on_show_question(card) -> None:
    if not active():
        return
    s = SESSION
    s.readonly_idx = None
    s.chrome_focus = ""
    s.q_shown = time.monotonic()
    s.a_shown = 0.0
    _session_baselines()
    _hide_side_panels()  # in case another add-on re-showed its panel
    _reconcile_undo(card)
    cur = s.items[-1] if s.items else None
    if cur is not None and cur.cid == card.id and cur.ease is None:
        pass  # same card redrawn (edit, refresh, theme change) or the card restored by an undo
    elif cur is not None and cur.ease is None:
        # Current card left without a rating (buried / suspended / deleted): reuse its slot.
        s.items[-1] = Item(cid=card.id, note=_saved_note(card.id))
    else:
        if len(s.items) >= s.block_size():
            if cfg().get("summary_trigger") == "block":
                _block_toast()
            s.new_block()
        s.items.append(Item(cid=card.id, note=_saved_note(card.id)))
    push_state("question")


def _reconcile_undo(card) -> None:
    """Undo detection from Anki's own review log: a review this session recorded that no longer
    exists was undone. Works whichever card Anki shows next (it is not always the undone one)."""
    s = SESSION
    while s.log and s.log[-1].get("rid"):
        try:
            gone = not mw.col.db.scalar("select 1 from revlog where id = ?", s.log[-1]["rid"])
        except Exception:
            return
        if not gone:
            return
        e = s.log.pop()
        try:
            store().append_review({"undo": e["rid"]})
        except OSError:
            pass
        s.session_done = max(0, s.session_done - 1)
        slot = next((i for i in range(len(s.items) - 1, -1, -1) if s.items[i].cid == e["cid"] and s.items[i].ease is not None), None)
        if slot is None:
            continue  # rated in an earlier block
        if e["cid"] == card.id and slot == len(s.items) - 2 and s.items[-1].ease is None:
            s.items.pop()                 # usual case: the undone card is back on screen
            s.items[slot].ease = None
        elif e["cid"] == card.id and slot == len(s.items) - 1:
            s.items[slot].ease = None
        else:
            s.items.pop(slot)             # Anki showed another card: the undone one will return later


def _on_operation(changes, handler) -> None:
    """After any collection operation (notably Undo): Anki doesn't always redraw the reviewer
    after an undo, so reconcile shortly afterwards if no new question was shown meanwhile."""
    if not active() or not SESSION.log:
        return

    def later() -> None:
        if not active() or mw.reviewer.card is None or not SESSION.log:
            return
        n = len(SESSION.log)
        _reconcile_undo(mw.reviewer.card)
        if len(SESSION.log) != n:
            push_state()

    mw.progress.single_shot(300, later)


def _saved_note(cid: int) -> str:
    if not cfg().get("persist_notes", True):
        return ""
    for e in store().data.get("notebook", []):
        if e.get("cid") == cid and e.get("kind") == "card":
            return str(e.get("text") or "")
    return ""


def _save_card_note(cid: int, text: str) -> None:
    if not cfg().get("persist_notes", True):
        return
    st = store()
    nb = st.data.setdefault("notebook", [])
    entry = next((e for e in nb if e.get("cid") == cid and e.get("kind") == "card"), None)
    if not text.strip():
        if entry is not None:
            nb.remove(entry)
    else:
        try:
            nid = mw.col.get_card(cid).nid
        except Exception:
            nid = 0
        now = int(time.time())
        if entry is None:
            entry = {"id": f"c{cid}", "kind": "card", "cid": cid, "nid": nid, "folder": "Card notes", "created": now}
            nb.append(entry)
        entry.update({"text": text, "updated": now})
    st.save()


def _block_toast() -> None:
    its = [it for it in SESSION.items if it.ease]
    c = [sum(1 for it in its if it.ease == e) for e in (1, 2, 3, 4)]
    tooltip(f"Block {SESSION.block_no} done: {len(its)} cards · Again {c[0]} · Hard {c[1]} · Good {c[2]} · Easy {c[3]}", period=3000)


def on_show_answer(card) -> None:
    SESSION.chrome_focus = ""
    SESSION.a_shown = time.monotonic()
    if active():
        push_state("answer")


def on_did_answer(reviewer, card, ease) -> None:
    if not enabled():
        return
    s = SESSION
    if s.items and s.items[-1].cid == card.id and s.items[-1].ease is None:
        it = s.items[-1]
        it.ease = ease
        s.session_done += 1
        now = time.monotonic()
        q_ms = int(((s.a_shown or now) - s.q_shown) * 1000) if s.q_shown else None
        a_ms = int((now - s.a_shown) * 1000) if s.a_shown else 0
        try:
            rid = int(mw.col.db.scalar("select max(id) from revlog where cid = ?", card.id) or 0)
        except Exception:
            rid = 0
        entry = {"cid": card.id, "nid": card.nid, "rid": rid, "ease": int(ease), "q_ms": q_ms, "a_ms": a_ms,
                 "conf": it.conf, "marked": it.marked}
        s.log.append(entry)
        if rid and cfg().get("record_review_times", True):
            try:
                store().append_review({"rid": rid, "cid": card.id, "q_ms": q_ms, "a_ms": a_ms, "conf": it.conf or 0})
            except OSError:
                pass


def on_state_will_change(new_state: str, old_state: str) -> None:
    # Must run *before* the reviewer shows its first card (state_did_change fires after).
    if old_state == "review" and new_state != "review":
        _finish_session()
    if new_state == "review" and old_state != "review":
        reset_session()


_pending_report: dict | None = None


def _finish_session() -> None:
    """Record a summary of the session that just ended (aggregates + revlog ids, all local)."""
    global _pending_report
    s = SESSION
    if not s.log or mw.col is None:
        return
    from . import reports

    try:
        summary = reports.session_summary(mw.col, s, store())
    except Exception as e:  # pragma: no cover - never block leaving the reviewer
        print("exam_block_reviewer: session summary failed", e)
        return
    st = store()
    st.data["last_session"] = summary
    st.data.setdefault("sessions", []).append({k: v for k, v in summary.items() if k not in ("rids", "groups", "difficult")})
    st.save()
    s.log = []
    trig = cfg().get("summary_trigger", "deck")
    _pending_report = summary if trig in ("deck", "session", "daily") else None


def on_state_change(new_state: str, old_state: str) -> None:
    apply_chrome()


def _report_due(summary: dict) -> bool:
    trig = cfg().get("summary_trigger", "deck")
    if trig == "session":
        return True
    try:
        if trig == "deck":
            return sum(mw.col.sched.counts()) == 0
        if trig == "daily":
            tree = mw.col.sched.deck_due_tree()
            return sum(ch.new_count + ch.learn_count + ch.review_count for ch in tree.children) == 0
    except Exception:
        return False
    return False


_BTN = "padding:3px 10px;margin:0 3px;font-size:12px"


def _overview_notice() -> str:
    """One small line on the deck screen: a one-time "turn on" invitation after install, then a quiet
    status line with a one-click way back to the normal reviewer. Nothing is shown during review."""
    c = cfg()
    if enabled():
        return (f'<div id="ebr-mode-line" style="margin:10px auto 0;font-size:12px;opacity:.75">Exam Block mode is on: Study Now opens the '
                f'exam-style reviewer. <button style="{_BTN}" onclick="pycmd(\'ebr:mode_off\')">Use normal Anki reviewer</button></div>')
    if c.get("intro_dismissed"):
        return ""
    return (f'<div id="ebr-intro" role="region" aria-label="Exam Block Reviewer" style="max-width:520px;margin:14px auto 0;padding:10px 14px;'
            f'border:1px solid rgba(128,128,128,.35);border-radius:10px;font-size:13px"><b>Exam Block Reviewer is installed.</b> '
            f'Review this deck in exam-style blocks; your cards and scheduling stay exactly as they are.<div style="margin-top:8px">'
            f'<button style="{_BTN}" onclick="pycmd(\'ebr:mode_on\')">Turn on Exam Block mode</button>'
            f'<button style="{_BTN}" onclick="pycmd(\'ebr:intro_dismiss\')">Not now</button></div>'
            f'<div style="font-size:11px;opacity:.7;margin-top:6px">You can turn it on or off at any time from Tools → Exam Block mode.</div></div>')


def on_overview_content(overview, content) -> None:
    """Non-intrusive summary card on Anki's own overview / congratulations screen."""
    global _pending_report
    content.table += _overview_notice()
    rep = _pending_report
    if not rep:
        return
    if not _report_due(rep):
        _pending_report = None
        return
    from . import reports

    content.table += reports.overview_card_html(rep, cfg())


def on_will_set_content(web_content, context) -> None:
    if not enabled() or not isinstance(context, Reviewer):
        return
    web_content.css.append(f"{WEB_BASE}/ebr.css")
    web_content.js.append(f"{WEB_BASE}/ebr.js")


# --------------------------------------------------------------------------- guards around Anki


def _exit_readonly(note: str | None = None) -> None:
    SESSION.readonly_idx = None
    mw.reviewer.web.eval("window.ExamBlock && ExamBlock.goLive();")
    if note:
        tooltip(note, period=1200)


def _around_answer_card(self, ease, _old):
    if active() and self is mw.reviewer and SESSION.chrome_focus and SESSION.locked_at is None and SESSION.readonly_idx is None:
        # Keyboard focus is on an exam control (reported by the page, re-checked every 300 ms):
        # digit keys must never grade a card. Decided synchronously to keep Anki's answer order.
        if SESSION.chrome_focus == "calc":
            self.web.eval(f"window.ExamBlock && ExamBlock.calcKey({json.dumps(str(ease))});")
        return None
    if active() and self is mw.reviewer:
        if SESSION.locked_at is not None:
            return None  # locked: ignore rating keys
        if SESSION.readonly_idx is not None:
            _exit_readonly("Back on the current item — rate it here.")
            return None
    return _old(self, ease)


def _around_enter(self, _old):
    if active() and self is mw.reviewer and SESSION.chrome_focus and SESSION.locked_at is None and SESSION.readonly_idx is None:
        # Enter/Space activate the focused exam control instead of revealing or rating.
        self.web.eval("window.ExamBlock && ExamBlock.activateFocused();")
        return None
    if active() and self is mw.reviewer:
        if SESSION.locked_at is not None:
            return None
        if SESSION.readonly_idx is not None:
            _exit_readonly()
            return None
    return _old(self)


def _chrome_suppressed(web) -> bool:
    return active() and web in (getattr(mw, "toolbarWeb", None), getattr(mw, "bottomWeb", None))


def _around_web_show(self, *args, _old, **kwargs):
    if _chrome_suppressed(self):
        QWidget.hide(self)
        return None
    return _old(self, *args, **kwargs)


_hid_chrome = False
_hidden_panels: list = []


def _hide_side_panels() -> None:
    """Temporarily hide dock widgets / toolbars that other add-ons attach to the main window
    (e.g. Synapse's launcher rail, Anki Terminator's side dock) so the exam UI fills the window.
    Only panels that were visible are hidden, and exactly those are restored later."""
    if not cfg().get("hide_side_panels", True):
        return
    from aqt.qt import QDockWidget, QToolBar

    for w in list(mw.findChildren(QDockWidget)) + list(mw.findChildren(QToolBar)):
        if w.parentWidget() is mw and w.isVisible() and w not in _hidden_panels:
            w.hide()
            _hidden_panels.append(w)


def _restore_side_panels() -> None:
    try:
        from aqt.qt import sip
    except Exception:  # pragma: no cover
        sip = None
    while _hidden_panels:
        w = _hidden_panels.pop(0)
        try:
            if sip is None or not sip.isdeleted(w):
                w.show()
        except Exception:
            pass


def apply_chrome() -> None:
    """Hide Anki's own top/bottom bars while the exam UI is shown; restore them after."""
    global _hid_chrome
    tw, bw = getattr(mw, "toolbarWeb", None), getattr(mw, "bottomWeb", None)
    if tw is None or bw is None:
        return
    if active():
        QWidget.hide(tw)
        QWidget.hide(bw)
        _hid_chrome = True
        _hide_side_panels()
        return
    _restore_side_panels()
    if _hid_chrome:
        _hid_chrome = False
        # Anki's show() is flag-based and no-ops after a raw QWidget.hide(), so make the
        # widgets visible first, then let Anki resync its own height/hidden state.
        QWidget.show(tw)
        QWidget.show(bw)
        tw.show()
        bw.show()
        try:
            tw.hide_if_allowed()
            bw.hide_if_allowed()
        except Exception:
            pass


# --------------------------------------------------------------------------- JS bridge


def _render_readonly(idx: int) -> None:
    s = SESSION
    if not (0 <= idx < len(s.items)) or s.items[idx].ease is None:
        return
    it = s.items[idx]
    try:
        card = mw.col.get_card(it.cid)
    except Exception:
        tooltip("That card no longer exists.")
        return
    from aqt.theme import theme_manager

    html = mw.prepare_card_text_for_display(card.answer())
    # A read-only reference view never re-runs remote third-party scripts (e.g. web snippets
    # embedded in templates); local template scripts (hint buttons, IO) still run.
    html = _REMOTE_SCRIPT.sub("", html)
    bodyclass = theme_manager.body_classes_for_card_ord(card.ord)
    s.readonly_idx = idx
    meta = {"rating": _LABELS.get(it.ease or 0, "")}
    mw.reviewer.web.eval(
        f"ExamBlock.showReadonly({idx}, {json.dumps(html)}, {json.dumps(bodyclass)}, {json.dumps(meta)});"
    )


def set_many(values: dict) -> None:
    """Apply several validated settings (dashboard / presets). Unknown keys are ignored."""
    for k, v in values.items():
        _set_live(str(k), v)
    push_state()


def _set_live(key: str, value: Any) -> None:
    spec = LIVE_KEYS.get(key)
    if not spec:
        return
    typ, allowed = spec
    try:
        value = typ(value)
    except (TypeError, ValueError):
        return
    if allowed is not None and value not in allowed:
        return
    if key == "accent_color" and value and not _HEX.match(value):
        return
    c = dict(cfg())
    old = c.get(key)
    c[key] = value
    if key == "progress_preset" and value in PROGRESS_PRESETS:
        c.update(PROGRESS_PRESETS[value])
    elif key in _PROGRESS_KEYS:
        c["progress_preset"] = next((p for p, v in PROGRESS_PRESETS.items() if all(c.get(k) == v[k] for k in v)), "custom")
    if key != "study_preset":
        c["study_preset"] = detect_mode(c)
    save_cfg(c)
    if key == "timer_mode" and value == "timed" and old != "timed":
        SESSION.block_started = time.monotonic()
        SESSION.block_paused = 0.0
    push_state()


def _lock() -> None:
    if SESSION.locked_at is None:
        SESSION.locked_at = time.monotonic()
        push_state()


def _unlock() -> None:
    s = SESSION
    if s.locked_at is None:
        return
    paused = time.monotonic() - s.locked_at
    s.locked_at = None
    s.paused_total += paused
    s.block_paused += paused
    if s.q_shown:
        s.q_shown += paused
    if s.a_shown:
        s.a_shown += paused
    # Keep Anki's recorded answer time honest: don't count the break.
    card = mw.reviewer.card
    if card is not None and getattr(card, "timer_started", None):
        card.timer_started += paused
    push_state()


def _end_block() -> None:
    mw.moveToState("overview")  # state_will_change records the session summary
    reset_session()


def _log_timing(data: dict) -> None:
    try:
        os.makedirs(USER_FILES, exist_ok=True)
        with open(os.path.join(USER_FILES, "timing.log"), "a", encoding="utf-8") as f:
            kind = str(data.get("kind", ""))[:16]
            ms = float(data.get("ms", 0)) if isinstance(data.get("ms"), (int, float)) else None
            f.write(json.dumps({"t": time.time(), "kind": kind, "ms": ms}) + "\n")
    except Exception:
        pass


OFFICIAL_LAB_URL = "https://www.nbme.org/laboratory-values"
SUPPORT_URL = "https://www.buymeacoffee.com/examblockreviewer"
ISSUES_URL = "https://github.com/timmyar/exam-block-reviewer/issues"
SUPPORT_EMAIL = "examblockreview@gmail.com"
LABS_FILE = os.path.join(USER_FILES, "labs.json")
LABS_MAX_ROWS = 3000
LABS_MAX_CELL = 300


def _idx(arg: Any) -> int:
    try:
        return int(arg.get("idx", -1))
    except (TypeError, ValueError, AttributeError):
        return -1


BUNDLED_DATASET = os.path.join(ADDON_DIR, "labs_dataset.json")


def _read_json(path: str) -> Any:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _load_labs() -> tuple[list, dict]:
    """User-imported rows take precedence; otherwise the bundled, separately licensed dataset
    (labs_dataset.json: {"meta": {...}, "rows": [[category, test, conventional, si, indent], ...]})."""
    user = _read_json(LABS_FILE)
    if isinstance(user, list) and user:
        return user, {"name": "Your imported reference ranges", "source": "user"}
    if not cfg().get("use_bundled_lab_data", False):
        return [], {"bundled_available": "1"}  # off until clinically reviewed; user opts in
    bundled = _read_json(BUNDLED_DATASET) or {}
    rows = bundled.get("rows") if isinstance(bundled, dict) else None
    meta = bundled.get("meta", {}) if isinstance(bundled, dict) else {}
    return (rows if isinstance(rows, list) else []), (meta if isinstance(meta, dict) else {})


def _parse_labs_csv(path: str) -> list:
    """Parse a user-supplied CSV: category,test,conventional,si[,indent]. Values are plain text."""
    import csv

    rows: list = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for rec in csv.reader(f):
            if not rec or not rec[0].strip() or rec[0].lstrip().startswith("#"):
                continue
            if rec[0].strip().lower() == "category" and len(rec) > 1 and rec[1].strip().lower() == "test":
                continue  # header
            rec = [c.strip()[:LABS_MAX_CELL] for c in rec] + ["", "", "", "", ""]
            indent = 1 if rec[4] in ("1", "yes", "true") else 0
            rows.append([rec[0] or "Other", rec[1], rec[2], rec[3], indent])
            if len(rows) >= LABS_MAX_ROWS:
                break
    return rows


def _push_labs() -> None:
    rows, meta = _load_labs()
    data = {"rows": rows, "meta": {k: str(meta.get(k, ""))[:300] for k in ("name", "version", "license", "attribution", "source", "disclaimer", "bundled_available")},
            "official": bool(cfg().get("show_official_lab_link", True)),
            "favs": store().data.get("lab_favs", []), "recent": store().data.get("lab_recent", [])}
    mw.reviewer.web.eval(f"window.ExamBlock && ExamBlock.setLabs({json.dumps(data)});")


def _import_labs() -> None:
    from aqt.qt import QFileDialog

    path, _ = QFileDialog.getOpenFileName(mw, "Import reference ranges (CSV)", "", "CSV files (*.csv *.txt)")
    if not path:
        return
    try:
        rows = _parse_labs_csv(path)
    except (OSError, UnicodeDecodeError) as e:
        tooltip(f"Could not read that file: {e}", period=3000)
        return
    if not rows:
        tooltip("No rows found. Expected columns: category,test,conventional,si", period=3000)
        return
    os.makedirs(USER_FILES, exist_ok=True)
    with open(LABS_FILE, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
    tooltip(f"Imported {len(rows)} reference rows (stored only on this computer).", period=2500)
    _push_labs()


def _clear_labs() -> None:
    try:
        os.remove(LABS_FILE)
    except OSError:
        pass
    _push_labs()


def _open_allowed_link(which: str) -> None:
    from aqt.utils import openLink

    if which == "official_labs":
        openLink(OFFICIAL_LAB_URL)
    elif which == "support":
        openLink(SUPPORT_URL)  # only ever called from an explicit click on a Support button
    elif which == "issues":
        openLink(ISSUES_URL)
    elif which == "email":
        openLink("mailto:" + SUPPORT_EMAIL + "?subject=Exam%20Block%20Reviewer")
    elif which.startswith("ref:"):
        _open_reference(which[4:])


def _open_reference(arg: str) -> None:
    from urllib.parse import quote

    from aqt.utils import openLink

    try:
        i, q = arg.split(":", 1)
        link = (cfg().get("reference_links") or [])[int(i)]
        url = str(link.get("url") or "")
    except (ValueError, IndexError, AttributeError):
        return
    if url.startswith("https://"):
        openLink(url.replace("{q}", quote(q.strip()[:200])))


def on_js_message(handled: tuple[bool, Any], message: str, context: Any):
    if not message.startswith("ebr:"):
        return handled
    from aqt.overview import Overview

    if isinstance(context, Overview):
        global _pending_report
        if message == "ebr:report":
            from . import dashboard

            mw.progress.single_shot(0, lambda: dashboard.open_dashboard("report"))
        elif message in ("ebr:mode_on", "ebr:mode_off", "ebr:intro_dismiss"):
            if message == "ebr:intro_dismiss":
                c = dict(cfg())
                c["intro_dismissed"] = True
                save_cfg(c)
            else:
                set_enabled(message == "ebr:mode_on")
            mw.progress.single_shot(0, mw.overview.refresh)
        elif message in ("ebr:report_dismiss", "ebr:report_never"):
            _pending_report = None
            if message == "ebr:report_never":
                _set_live("summary_trigger", "manual")
            mw.progress.single_shot(0, mw.overview.refresh)
        return (True, None)
    if not isinstance(context, Reviewer):
        return (True, None)
    parts = message.split(":", 2)
    cmd = parts[1]
    arg: Any = None
    if len(parts) > 2:
        try:
            arg = json.loads(parts[2])
        except ValueError:
            arg = None
    s = SESSION
    if cmd == "mark" and isinstance(arg, dict):
        i = _idx(arg)
        if 0 <= i < len(s.items):
            s.items[i].marked = bool(arg.get("on"))
    elif cmd == "note" and isinstance(arg, dict):
        i = _idx(arg)
        if 0 <= i < len(s.items):
            s.items[i].note = str(arg.get("text") or "")[:20000]
            _save_card_note(s.items[i].cid, s.items[i].note)
    elif cmd == "bookmark" and isinstance(arg, dict):
        i = _idx(arg)
        if 0 <= i < len(s.items):
            st = store()
            bm = st.data.setdefault("bookmarks", {})
            cid = s.items[i].cid
            if arg.get("on"):
                try:
                    nid = mw.col.get_card(cid).nid
                except Exception:
                    nid = 0
                bm[str(cid)] = {"t": int(time.time()), "nid": nid}
            else:
                bm.pop(str(cid), None)
            st.save()
    elif cmd == "conf" and isinstance(arg, dict):
        i = _idx(arg)
        if 0 <= i < len(s.items) and s.items[i].ease is None:
            try:
                s.items[i].conf = max(0, min(3, int(arg.get("v") or 0)))
            except (TypeError, ValueError):
                pass
    elif cmd == "scratch" and isinstance(arg, dict):
        st = store()
        st.data["scratchpad"] = str(arg.get("text") or "")[:50000]
        st.save()
    elif cmd == "dashboard":
        from . import dashboard

        mw.progress.single_shot(0, lambda: dashboard.open_dashboard(str(arg or "overview") if isinstance(arg, str) else "overview"))
    elif cmd == "autopause":
        _lock()
    elif cmd == "view" and isinstance(arg, dict):
        _render_readonly(_idx(arg))
    elif cmd == "focus" and isinstance(arg, dict):
        s.chrome_focus = {"control": "control", "calc": "calc"}.get(str(arg.get("on", "")), "")
    elif cmd == "live":
        s.readonly_idx = None
    elif cmd == "lock":
        _lock()
    elif cmd == "unlock":
        _unlock()
    elif cmd == "endblock":
        mw.progress.single_shot(0, _end_block)
    elif cmd == "set" and isinstance(arg, dict):
        _set_live(str(arg.get("key")), arg.get("value"))
    elif cmd == "mode" and isinstance(arg, str):
        apply_mode(arg)
    elif cmd == "restart_timer":
        s.block_started = time.monotonic()
        s.block_paused = 0.0
        push_state()
    elif cmd == "fullscreen":
        mw.progress.single_shot(0, mw.on_toggle_full_screen)
    elif cmd == "edit":
        mw.progress.single_shot(0, mw.onEditCurrent)
    elif cmd == "more":
        mw.progress.single_shot(0, mw.reviewer.showContextMenu)
    elif cmd == "prefs":
        mw.progress.single_shot(0, open_prefs)
    elif cmd == "exit":
        mw.progress.single_shot(0, lambda: set_enabled(False))
    elif cmd == "labs_get":
        _push_labs()
    elif cmd == "labs_import":
        mw.progress.single_shot(0, _import_labs)
    elif cmd == "labs_clear":
        _clear_labs()
    elif cmd in ("labfav", "labrecent") and isinstance(arg, dict):
        t = str(arg.get("test") or "")[:LABS_MAX_CELL]
        st = store()
        if cmd == "labfav":
            favs = [x for x in st.data.get("lab_favs", []) if x != t]
            st.data["lab_favs"] = (favs + [t])[:200] if arg.get("on") else favs
        else:
            st.data["lab_recent"] = ([t] + [x for x in st.data.get("lab_recent", []) if x != t])[:15]
        st.save()
    elif cmd == "link" and isinstance(arg, dict):
        _open_allowed_link(str(arg.get("which", "")))
    elif cmd == "timing" and isinstance(arg, dict):
        _log_timing(arg)
    return (True, None)


# --------------------------------------------------------------------------- toggle / menu

_action: QAction | None = None


_prefs_parent = None


def open_prefs() -> None:
    """Open Anki's own add-on config editor for this add-on. Its ConfigEditor expects a parent
    that exposes the add-on manager as `.mgr` (normally the Add-ons dialog)."""
    global _prefs_parent
    from aqt.addons import ConfigEditor
    from aqt.qt import QWidget

    if _prefs_parent is None:
        _prefs_parent = QWidget(mw)
        _prefs_parent.mgr = mw.addonManager
    ConfigEditor(_prefs_parent, ADDON_FOLDER, mw.addonManager.getConfig(__name__) or {})


def _reload_reviewer() -> None:
    """Re-initialise the reviewer page so the skin is added/removed immediately.
    The current card stays the current card (it has not been answered)."""
    # moveToState clears the reviewer's state shortcuts before re-adding them; calling
    # reviewer.show() directly would register duplicate (ambiguous, dead) shortcuts.
    if mw.state == "review":
        mw.moveToState("review")
    apply_chrome()


def set_enabled(on: bool) -> None:
    c = dict(cfg())
    if bool(c.get("enabled")) == on:
        _sync_action()
        return
    c["enabled"] = on
    save_cfg(c)
    reset_session()
    _sync_action()
    _reload_reviewer()
    tooltip("Exam Block mode on" if on else "Exam Block mode off — normal Anki reviewer", period=1500)


def toggle() -> None:
    set_enabled(not enabled())


def _sync_action() -> None:
    if _action is not None:
        _action.setChecked(enabled())


def _setup_menu() -> None:
    global _action
    _action = QAction("Exam Block mode", mw)
    _action.setCheckable(True)
    _action.setChecked(enabled())
    sc = str(cfg().get("toggle_shortcut") or "").strip()
    if sc.lower() in ("", "auto"):
        from anki.utils import is_lin

        # Ctrl+Shift+U is the IBus/GTK Unicode-entry key on many Linux desktops.
        sc = "Ctrl+Alt+U" if is_lin else "Ctrl+Shift+U"
    if sc:
        _action.setShortcut(QKeySequence(sc))
    qconnect(_action.triggered, lambda _checked=False: toggle())
    mw.form.menuTools.addSeparator()
    mw.form.menuTools.addAction(_action)
    from . import dashboard

    dash = QAction("Exam Block Study Analytics…", mw)
    dash.setShortcut(QKeySequence("Ctrl+Shift+Y"))
    qconnect(dash.triggered, lambda _c=False: dashboard.open_dashboard("overview"))
    mw.form.menuTools.addAction(dash)


def _toolbar_links(links: list, toolbar) -> None:
    if not cfg().get("toolbar_link", True):
        return
    from . import dashboard

    links.append(toolbar.create_link("ebr-analytics", "Analytics", lambda: dashboard.open_dashboard("overview"),
                                     tip="Exam Block Reviewer study analytics (read-only)", id="ebr-analytics"))


def _on_profile_close() -> None:
    global _store, _pending_report
    try:
        _finish_session()  # Anki closed mid-session: keep that session's summary
    except Exception:
        pass
    reset_session()
    if _store is not None:
        try:
            _store.save()
        except OSError:
            pass
    _store = None
    _pending_report = None


# --------------------------------------------------------------------------- setup


def _safe(fn):
    import functools, traceback

    @functools.wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:  # pragma: no cover - defensive
            print("exam_block_reviewer: hook error (ignored):\n" + traceback.format_exc())
            return args[0] if fn is on_js_message else None
    return inner

_installed = False


def setup() -> None:
    global _installed
    if _installed:
        return
    _installed = True
    mw.addonManager.setWebExports(__name__, r"web/.*\.(css|js|svg|png)$")
    mw.addonManager.setConfigUpdatedAction(__name__, _on_config_updated)

    Reviewer._answerCard = wrap(Reviewer._answerCard, _around_answer_card, "around")
    Reviewer.onEnterKey = wrap(Reviewer.onEnterKey, _around_enter, "around")
    for cls in (TopWebView, BottomWebView):
        cls.show = wrap(cls.show, _around_web_show, "around")
        cls.hide_if_allowed = wrap(cls.hide_if_allowed, _around_web_show, "around")

    gui_hooks.webview_will_set_content.append(_safe(on_will_set_content))
    gui_hooks.webview_did_receive_js_message.append(_safe(on_js_message))
    gui_hooks.reviewer_did_show_question.append(_safe(on_show_question))
    gui_hooks.reviewer_did_show_answer.append(_safe(on_show_answer))
    gui_hooks.reviewer_did_answer_card.append(_safe(on_did_answer))
    gui_hooks.state_will_change.append(_safe(on_state_will_change))
    gui_hooks.state_did_change.append(_safe(on_state_change))
    gui_hooks.main_window_did_init.append(_setup_menu)
    gui_hooks.overview_will_render_content.append(_safe(on_overview_content))
    gui_hooks.top_toolbar_did_init_links.append(_safe(_toolbar_links))
    gui_hooks.profile_will_close.append(_safe(_on_profile_close))
    gui_hooks.operation_did_execute.append(_safe(_on_operation))
    gui_hooks.theme_did_change.append(_safe(_on_theme_change))
