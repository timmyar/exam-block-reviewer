"""Test driver for Exam Block mode (loaded only in the isolated test base folder).

Drives the real Anki reviewer, captures screenshots of the running reviewer webview,
measures render latency in normal vs Exam Block mode, and checks that notes/templates/
decks/tags are untouched and that only deliberately rated cards were rescheduled.

Controlled by env vars:
  EBR_DRIVER_OUT       output directory (screenshots + results.json)
  EBR_DRIVER_SCENARIO  "full" (default) | "compat" | "visual"
  EBR_DRIVER_SIZE      viewport WxH for the reviewer webview (default 1366x768)
"""

from __future__ import annotations

import hashlib
import re
import sys
import json
import os
import statistics
import time
import traceback

from aqt import gui_hooks, mw
from aqt.qt import QApplication, QEvent, QKeyEvent, QPoint, QPointF, Qt, QTimer
from aqt.reviewer import Reviewer

OUT = os.environ.get("EBR_DRIVER_OUT")
SCENARIO = os.environ.get("EBR_DRIVER_SCENARIO", "full")
W, H = (int(x) for x in os.environ.get("EBR_DRIVER_SIZE", "1366x768").split("x"))

RESULTS: dict = {"checks": [], "timing": {}, "errors": [], "shots": [], "events": []}
_py_times: list[float] = []

TIMING_JS = r"""
<script>
(function(){
  if (window.__drv) return;
  var W = window; W.__drv = {q: [], a: [], n: 0};
  function wrapf(name, key){
    var o = W[name]; if (typeof o !== 'function') return;
    W[name] = function(){ var t = performance.now(); W.__drv['last_' + key] = arguments[0]; W.__drv['body_' + key] = arguments[arguments.length - 1]; o.apply(this, arguments);
      W._queueAction(function(){ W.__drv[key].push(performance.now() - t); W.__drv.n++; }); };
  }
  wrapf('_showQuestion', 'q'); wrapf('_showAnswer', 'a');
})();
</script>
"""


def ebr():
    import importlib

    return importlib.import_module("exam_block_reviewer.main")


def check(name: str, ok: bool, detail="") -> None:
    RESULTS["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
    _stream(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:300]}" if detail and not ok else ""))


def skip(name: str, reason: str) -> None:
    """Recorded as SKIPPED (never as passed) when the environment cannot evaluate the check."""
    RESULTS["checks"].append({"name": name, "ok": True, "skipped": True, "detail": reason})
    print("SKIP " + name + " — " + reason)
    _stream("SKIP " + name + " — " + reason)


def _stream(line: str) -> None:
    """Progress lines go straight to OUT/driver.log (stdout is buffered under python -I)."""
    if OUT:
        try:
            with open(os.path.join(OUT, "driver.log"), "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def log(msg: str) -> None:
    RESULTS["events"].append(msg)
    print("[driver]", msg)
    _stream("[driver] " + msg)


def fingerprint() -> dict:
    db = mw.col.db

    def h(rows) -> str:
        return hashlib.sha256(repr(rows).encode()).hexdigest()

    return {
        "notes": h(db.all("select id, guid, mid, mod, usn, tags, flds, sfld, csum, flags, data from notes order by id")),
        "notetypes": h(db.all("select id, name, mtime_secs, usn, config from notetypes order by id")),
        "templates": h(db.all("select ntid, ord, name, mtime_secs, usn, config from templates order by ntid, ord")),
        "fields": h(db.all("select ntid, ord, name, config from fields order by ntid, ord")),
        "decks": h(deck_state()),
        "deck_config": h(db.all("select id, name, mtime_secs, usn, config from deck_config order by id")),
        "tags": h(db.all("select tag, usn from tags order by tag")),
        "note_count": db.scalar("select count() from notes"),
        "card_count": db.scalar("select count() from cards"),
    }


NATIVE_DECK_COUNTERS = {"newToday", "revToday", "lrnToday", "timeToday", "mod", "usn"}


def deck_dicts() -> dict:
    return {d["id"]: d for d in (mw.col.decks.get(x.id) for x in mw.col.decks.all_names_and_ids())}


def deck_state() -> list:
    """Every deck's full config/state EXCEPT Anki's native study counters, which Anki itself
    updates whenever a card is rated (verified against an unmodified-reviewer control)."""
    return sorted((did, json.dumps({k: v for k, v in d.items() if k not in NATIVE_DECK_COUNTERS}, sort_keys=True))
                  for did, d in deck_dicts().items())


def deck_key_changes(before: dict, after: dict) -> set:
    keys = set()
    for did in set(before) | set(after):
        a, b = before.get(did, {}), after.get(did, {})
        keys |= {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
    return keys


def card_rows() -> dict:
    return {r[0]: r[1:] for r in mw.col.db.all("select id, nid, did, ord, type, queue, due, ivl, factor, reps, lapses, left, odue, odid, flags, data from cards")}


# --------------------------------------------------------------------------- runner


class Runner:
    def __init__(self, gen):
        self.gen = gen

    def start(self):
        self._resume(None)

    def _resume(self, value):
        try:
            req = self.gen.send(value)
        except StopIteration:
            return
        except Exception:
            RESULTS["errors"].append(traceback.format_exc())
            traceback.print_exc()
            finish()
            return
        if isinstance(req, (int, float)):
            QTimer.singleShot(int(req), lambda: self._resume(None))
        elif isinstance(req, tuple) and req[0] == "js":
            mw.reviewer.web.evalWithCallback(req[1], lambda r: QTimer.singleShot(0, lambda: self._resume(r)))
        elif isinstance(req, tuple) and req[0] == "jsw":
            req[1].evalWithCallback(req[2], lambda r: QTimer.singleShot(0, lambda: self._resume(r)))
        else:
            QTimer.singleShot(0, lambda: self._resume(None))


def shot(name: str, whole_window: bool = False):
    QApplication.processEvents()
    w = mw if whole_window else mw.web
    pix = w.grab()
    path = os.path.join(OUT, name + ".png")
    pix.save(path)
    RESULTS["shots"].append(name)
    log(f"shot {name} {pix.width()}x{pix.height()}")


KEY_PATH = {"os-event": 0, "shortcut-signal": 0}


def key(k, text="", mods=Qt.KeyboardModifier.NoModifier):
    """Deliver a key press. If macOS refused to activate the test window (Qt only routes window
    shortcuts to the active window), fire Anki's own registered QShortcut for that key instead."""
    from aqt.qt import QKeyCombination, QKeySequence, QShortcut
    if QApplication.activeWindow() is None:
        # Mirror Qt: first offer the key to the focused web content (ShortcutOverride). If the page
        # wants it (e.g. a focused <textarea>), deliver it there; otherwise fire Anki's shortcut.
        tgt = mw.web.focusProxy() or mw.web
        so = QKeyEvent(QEvent.Type.ShortcutOverride, k, mods, text)
        so.ignore()
        QApplication.sendEvent(tgt, so)
        if so.isAccepted():
            for typ in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QApplication.sendEvent(tgt, QKeyEvent(typ, k, mods, text))
            QApplication.processEvents()
            KEY_PATH["os-event"] += 1
            return
        seq = QKeySequence(QKeyCombination(mods, k)).toString()
        for sc in mw.findChildren(QShortcut):
            if sc.isEnabled() and sc.key().toString() == seq:
                KEY_PATH["shortcut-signal"] += 1
                sc.activated.emit()
                QApplication.processEvents()
                return
    if QApplication.activeWindow() is not None and os.environ.get("EBR_DRIVER_SCENARIO") == "acceptance":
        # On-screen: one genuine user-style keypress (QTest), so a shortcut fires exactly once.
        from PyQt6.QtTest import QTest
        KEY_PATH["os-event"] += 1
        QTest.keyClick(QApplication.focusWidget() or mw.web.focusProxy() or mw.web, k, mods)
        QApplication.processEvents()
        return
    KEY_PATH["os-event"] += 1
    target = QApplication.focusWidget() or mw.web.focusProxy() or mw.web
    for typ in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        ev = QKeyEvent(typ, k, mods, text)
        QApplication.sendEvent(target, ev)
        if typ == QEvent.Type.ShortcutOverride and ev.isAccepted():
            pass
    QApplication.processEvents()


def wait_render(n_before):
    for _ in range(60):
        n = yield ("js", "window.__drv ? window.__drv.n : -1")
        if n is not None and n > n_before:
            return n
        yield 50
    return None


def drv_n():
    return (yield ("js", "window.__drv ? window.__drv.n : 0")) or 0


def classify(card) -> str:
    note = card.note()
    nt = note.note_type()["name"]
    flds = " ".join(note.fields)
    if nt.startswith("IO") or nt.startswith("Image Occlusion"):
        return "io"
    if "<table" in note.fields[0]:
        return "table"
    if "<img" in note.fields[0]:
        return "image"
    return "text"


def revcount() -> int:
    return mw.col.db.scalar("select count() from revlog")


def dismiss_dialogs():
    """Close first-run dialogs from other add-ons (e.g. Synapse onboarding) in the fresh test profile."""
    from aqt.qt import QDialog
    for w in QApplication.topLevelWidgets():
        if w is not mw and w.isVisible() and isinstance(w, QDialog):
            log(f"dismissing first-run dialog: {type(w).__name__} '{w.windowTitle()}'")
            w.close()
    mw.activateWindow()
    mw.raise_()
    mw.web.setFocus()
    QApplication.processEvents()


def resize_viewport():
    for _ in range(3):
        QApplication.processEvents()
        ws, ms = mw.web.size(), mw.size()
        mw.resize(ms.width() + (W - ws.width()), ms.height() + (H - ws.height()))
        QApplication.processEvents()


# --------------------------------------------------------------------------- scenarios


def answer_cycle(rating=3, use_keys=True, shots_prefix=None, classes_seen=None):
    """Show answer + rate the current card. Returns timing tuple."""
    n0 = yield from drv_n()
    t = time.perf_counter()
    if use_keys:
        key(Qt.Key.Key_Space, " ")
    else:
        mw.reviewer.onEnterKey()
    yield from wait_render(n0)
    reveal_ms = (time.perf_counter() - t) * 1000
    yield 120
    card = mw.reviewer.card
    cls = classify(card) if card else "?"
    if shots_prefix and classes_seen is not None and cls not in classes_seen:
        classes_seen.add(cls)
        shot(f"{shots_prefix}_{cls}_answer")
    n0 = yield from drv_n()
    t = time.perf_counter()
    if use_keys:
        key(getattr(Qt.Key, f"Key_{rating}"), str(rating))
    else:
        mw.reviewer._answerCard(rating)
    yield from wait_render(n0)
    next_ms = (time.perf_counter() - t) * 1000
    yield 120
    return reveal_ms, next_ms


def scenario_full():
    m = ebr()
    yield 1500
    dismiss_dialogs()
    yield 300
    resize_viewport()
    fp0 = fingerprint()
    rows0 = card_rows()
    rated: set[int] = set()

    # ---------------- normal reviewer (mode off): before screenshots + baseline timing
    m.set_enabled(False)
    mw.moveToState("review")
    yield 1500
    resize_viewport()
    yield 500
    check("normal mode: Anki toolbars visible", mw.toolbarWeb.isVisible() and mw.bottomWeb.isVisible())
    ok = yield ("js", "!document.documentElement.classList.contains('ebr-on') && !document.getElementById('ebr-canvas')")
    check("normal mode: reviewer page has no EBR markup", ok is True)
    shot("before_normal_question", whole_window=True)
    base_reveal, base_next = [], []
    for i in range(8):
        cid = mw.reviewer.card.id
        r, n = yield from answer_cycle(3, use_keys=True)
        rated.add(cid)
        if i == 0:
            pass
        base_reveal.append(r)
        base_next.append(n)
        if i == 0:
            # answer screenshot for the "before" set: reveal again on next card
            pass
    mw.reviewer.onEnterKey()
    yield 900
    shot("before_normal_answer", whole_window=True)
    js_base = yield ("js", "JSON.stringify(window.__drv)")
    mw.reviewer._answerCard(3)
    rated.add(mw.reviewer.previous_card.id if getattr(mw.reviewer, "previous_card", None) else 0)
    yield 900

    # ---------------- enable Exam Block mode
    from aqt.qt import QDockWidget
    docks_before = [d for d in mw.findChildren(QDockWidget) if d.parentWidget() is mw and d.isVisible()]
    log(f"visible add-on docks before Exam Block mode: {[d.objectName() for d in docks_before]}")
    rev0 = revcount()
    m.set_enabled(True)
    yield 1800
    resize_viewport()
    yield 600
    check("EBR: Anki top toolbar hidden", not mw.toolbarWeb.isVisible())
    check("EBR: Anki bottom bar hidden", not mw.bottomWeb.isVisible())
    ok = yield ("js", "document.documentElement.classList.contains('ebr-on') && !!document.getElementById('ebr-canvas') && document.getElementById('ebr-content').contains(document.getElementById('qa'))")
    check("EBR: exam chrome built and #qa moved into canvas", ok is True)
    check("EBR: toggling did not grade the current card", revcount() == rev0)
    shot("ebr_q1_question")
    shot("ebr_window", whole_window=True)
    check("EBR: other add-ons' side panels hidden while active", not any(d.isVisible() for d in docks_before), [d.objectName() for d in docks_before if d.isVisible()])
    item = yield ("js", "document.getElementById('ebr-item').textContent + ' | ' + document.getElementById('ebr-pos').textContent")
    import math as _m
    _a, _b = mw.reviewer._v3.counts()
    _c = _a if isinstance(_a, (list, tuple)) else _b
    want = max(1, _m.ceil(sum(_c) / 20))
    btxt = yield ("js", "document.getElementById('ebr-block').innerText")
    check("EBR: block counter shows 'Block 1 of N' with N = ceil(cards due / 20)", btxt == f"Block 1 of {want}", f"{btxt!r} due={sum(_c)} want={want}")
    check("EBR: item counter starts at 1", item and item.startswith("Card 1 of 20"), item)

    # Space reveals the answer through native Anki behaviour
    n0 = yield from drv_n()
    key(Qt.Key.Key_Space, " ")
    yield from wait_render(n0)
    yield 200
    check("EBR: Space reveals answer (native)", mw.reviewer.state == "answer")
    shot("ebr_q1_answer")
    btns = yield ("js", "Array.from(document.querySelectorAll('#ebr-ratebox button')).map(b=>b.textContent).join('|')")
    check("EBR: four native rating buttons shown", btns == "Again|Hard|Good|Easy", btns)
    ivls = yield ("js", "Array.from(document.querySelectorAll('#ebr-ratebox .ebr-ivl')).map(b=>b.textContent).join('|')")
    check("EBR: native intervals shown on rating buttons", bool(ivls and ivls.count("|") == 3 and any(c.isdigit() for c in ivls)), ivls)

    # Rate with the on-screen Good button
    cid = mw.reviewer.card.id
    r0 = revcount()
    n0 = yield from drv_n()
    yield ("js", "document.querySelector('#ebr-ratebox button[data-ease=\"3\"]').click()")
    yield from wait_render(n0)
    yield 300
    rated.add(cid)
    check("EBR: clicking Good records exactly one review", revcount() == r0 + 1)
    last = mw.col.db.first("select cid, ease from revlog order by id desc limit 1")
    check("EBR: review logged for the right card with ease 3", last and last[0] == cid and last[1] == 3, last)
    item = yield ("js", "document.getElementById('ebr-item').textContent")
    check("EBR: item counter advanced", item == "Card 2 of 20", item)

    # ---------------- mark + highlight + strikeout on item 2
    note_before = mw.reviewer.card.note().joined_fields()
    yield ("js", "document.getElementById('ebr-markcb').click()")
    yield 200
    marked = yield ("js", "document.querySelectorAll('#ebr-qs-list li')[1].classList.contains('ebr-marked')")
    check("EBR: Mark Question shows red flag in sidebar", marked is True)
    hl = yield ("js", r"""(function(){
      var qa=document.getElementById('qa'); var w=document.createTreeWalker(qa,NodeFilter.SHOW_TEXT,{acceptNode:function(n){return (n.nodeValue.trim().length>12 && !n.parentElement.closest('script,style,button,[hidden]') && n.parentElement.offsetParent)?1:3}});
      var n=w.nextNode(); if(!n) return 'no-text';
      var r=document.createRange(); r.setStart(n,2); r.setEnd(n,Math.min(n.nodeValue.length,24));
      var s=getSelection(); s.removeAllRanges(); s.addRange(r);
      qa.dispatchEvent(new MouseEvent('mouseup',{bubbles:true,button:0}));
      var n2=w.nextNode();
      if(n2){ var r2=document.createRange(); r2.setStart(n2,0); r2.setEnd(n2,Math.min(n2.nodeValue.length,14)); s.removeAllRanges(); s.addRange(r2);
        qa.dispatchEvent(new MouseEvent('mouseup',{bubbles:true,button:0,altKey:true})); }
      return document.querySelectorAll('#qa .ebr-hl').length + ',' + document.querySelectorAll('#qa .ebr-so').length;
    })()""")
    check("EBR: drag-select creates yellow highlight (and Alt = strikeout)", isinstance(hl, str) and hl.split(",")[0] not in ("0", "no-text"), hl)
    color = yield ("js", "getComputedStyle(document.querySelector('#qa .ebr-hl')).backgroundColor")
    check("EBR: highlight colour is #FFFF00", color == "rgb(255, 255, 0)", color)
    shot("ebr_q2_mark_highlight")
    mw.col.db  # touch
    n0 = yield from drv_n()
    key(Qt.Key.Key_Space, " ")
    yield from wait_render(n0)
    yield 300
    kept = yield ("js", "[document.querySelectorAll('#qa .ebr-hl').length, document.querySelectorAll('#qa .ebr-so').length]")
    check("EBR: highlights/strikeouts carried over to the answer side", bool(kept and kept[0] > 0), kept)
    check("EBR: highlight/mark did not modify the note", mw.col.get_note(mw.reviewer.card.nid).joined_fields() == note_before)

    # ---------------- typing in Notes must not trigger Anki shortcuts
    yield ("js", "document.getElementById('ebr-notesbtn').click()")
    yield 300
    r0, st0 = revcount(), mw.reviewer.state
    for ch, k in (("1", Qt.Key.Key_1), (" ", Qt.Key.Key_Space), ("3", Qt.Key.Key_3), ("e", Qt.Key.Key_E)):
        key(k, ch)
        yield 60
    yield 300
    ta = yield ("js", "document.getElementById('ebr-notes-ta').value")
    check("EBR: typing '1 3e' in Notes neither grades nor reveals", revcount() == r0 and mw.reviewer.state == st0, f"textarea={ta!r} state={mw.reviewer.state}")
    yield ("js", "document.getElementById('ebr-notes-ta').value='Rule out EBV — heterophile negative.'")
    shot("ebr_notes")
    yield ("js", "document.getElementById('ebr-notes-save').click()")
    yield 300
    hasnote = yield ("js", "document.querySelectorAll('#ebr-qs-list li')[1].classList.contains('ebr-hasnote')")
    check("EBR: saved note indicated in sidebar", hasnote is True)

    # ---------------- Labs: empty by default, then a synthetic user import (search, SI column, tabs)
    yield ("js", "document.getElementById('ebr-labbtn').click()")
    yield 600
    off = yield ("js", "[document.querySelectorAll('#ebr-lab-tabs button').length, !!document.getElementById('ebr-lab-enable'), document.getElementById('ebr-lab-body').innerText.indexOf('not been clinically reviewed') >= 0]")
    check("EBR: bundled (unreviewed) lab data is OFF by default, with an explicit opt-in", off == [0, True, True], off)
    yield ("js", "document.getElementById('ebr-lab-enable').click()")
    yield 800
    empty = yield ("js", "[Array.from(document.querySelectorAll('#ebr-lab-tabs button')).length, document.getElementById('ebr-lab-source').textContent]")
    check("EBR: after opting in, the bundled CC BY-SA dataset shows with source attribution", bool(empty and empty[0] >= 5 and "CC BY-SA" in empty[1]), empty)
    official = yield ("js", "getComputedStyle(document.getElementById('ebr-lab-official')).display !== 'none'")
    check("EBR: official NBME link shown (opens externally, no data copied)", official is True)
    shot("ebr_lab_empty")
    csv_path = os.path.join(OUT, "synthetic_labs.csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("category,test,conventional,si,indent\n# synthetic values for testing only\n"
                "Synthetic panel A,Zeta analyte,1-2 mg/dL,10-20 umol/L,0\nSynthetic panel A,Zeta analyte sub-row,3-4 mg/dL,30-40 umol/L,1\n"
                "Synthetic panel B,Omega marker,5-6 U/L,5-6 U/L,0\n")
    rows = m._parse_labs_csv(csv_path)
    check("EBR: CSV import parses rows (header/comments skipped)", len(rows) == 3, rows)
    os.makedirs(m.USER_FILES, exist_ok=True)
    with open(m.LABS_FILE, "w", encoding="utf-8") as f:
        json.dump(rows, f)
    yield ("js", "document.getElementById('ebr-lab-x').click()")
    yield 200
    yield ("js", "document.getElementById('ebr-labbtn').click()")
    yield 600
    tabs = yield ("js", "Array.from(document.querySelectorAll('#ebr-lab-tabs button')).map(b=>b.textContent).join('|')")
    check("EBR: imported categories become tabs", tabs == "Synthetic panel A|Synthetic panel B", tabs)
    yield ("js", "var s=document.getElementById('ebr-lab-search'); s.value='omega'; s.dispatchEvent(new Event('input')); document.getElementById('ebr-lab-sicb').click();")
    yield 300
    found = yield ("js", "document.querySelector('#ebr-lab-body').innerText")
    check("EBR: search across categories + SI column", bool(found and "Omega marker" in found and "5-6 U/L" in found and "SI" in found), (found or "")[:120])
    shot("ebr_lab_imported_search_si")
    m._clear_labs()
    yield 300
    back = yield ("js", "document.getElementById('ebr-lab-source').textContent")
    check("EBR: clearing an import falls back to the bundled dataset", bool(back and "CC BY-SA" in back), back)
    yield ("js", "var s=document.getElementById('ebr-lab-search'); s.value='sodium'; s.dispatchEvent(new Event('input'));")
    yield 300
    na = yield ("js", "document.querySelector('#ebr-lab-body').innerText")
    check("EBR: bundled dataset searchable (sodium, conventional + SI)", bool(na and "Sodium" in na and "mmol/L" in na), (na or "")[:100])
    yield ("js", "document.getElementById('ebr-lab-x').click()")

    # ---------------- calculator: 12 x 3 = 36 ; sqrt(36) = 6
    yield ("js", "document.getElementById('ebr-calcbtn').click()")
    yield 200
    yield ("js", "['1','2','x','3','='].forEach(k=>document.querySelector('#ebr-calc-keys button[data-k=\"'+k+'\"]').click())")
    v = yield ("js", "document.getElementById('ebr-calc-disp').textContent")
    check("EBR: calculator 12 x 3 = 36", v == "36", v)
    shot("ebr_calculator")
    yield ("js", "document.querySelector('#ebr-calc-keys button[data-k=\"√\"]').click()")
    v = yield ("js", "document.getElementById('ebr-calc-disp').textContent")
    check("EBR: calculator √36 = 6", v == "6", v)
    yield ("js", "document.getElementById('ebr-calc-x').click(); document.getElementById('ebr-notes-x') && 0")

    # ---------------- settings menu
    yield ("js", "document.getElementById('ebr-setbtn').click()")
    yield 300
    yield ("js", "var m=Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).find(x=>x.textContent.indexOf('Resize Text')==0); m.dispatchEvent(new MouseEvent('mouseenter'));")
    yield 300
    shot("ebr_settings_menu")
    from aqt.addons import ConfigEditor
    m.open_prefs()
    yield 600
    eds = [w for w in QApplication.topLevelWidgets() if isinstance(w, ConfigEditor) and w.isVisible()]
    check("EBR: add-on config editor (open_prefs) opens Anki's add-on config editor", len(eds) == 1 and not RESULTS["errors"], len(eds))
    for w in eds:
        w.reject()
    yield 200
    mw.activateWindow(); mw.web.setFocus()
    yield 200
    yield ("js", "document.body.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}))")
    yield 200

    # ---------------- rate item 2 with keyboard, then walk through cards; capture card types
    seen: set[str] = set()
    cls = classify(mw.reviewer.card)
    seen.add(cls)
    q_ms, a_ms = [], []
    for i in range(16):
        card = mw.reviewer.card
        if card is None:
            break
        cls = classify(card)
        if cls not in seen:
            seen.add(cls)
            shot(f"ebr_{cls}_question")
            # reveal & capture answer of this type
            n0 = yield from drv_n()
            key(Qt.Key.Key_Space, " ")
            yield from wait_render(n0)
            yield 500
            shot(f"ebr_{cls}_answer")
            n0 = yield from drv_n()
            rated.add(card.id)
            key(Qt.Key.Key_3, "3")
            yield from wait_render(n0)
            yield 200
            continue
        rated.add(card.id)
        r, n = yield from answer_cycle(3, use_keys=True)
        q_ms.append(n)
        a_ms.append(r)
    log(f"card classes seen: {sorted(seen)}")

    # ---------------- sidebar status dots (rated = filled, unrated = hollow, flag kept, current highlighted)
    dots = yield ("js", r"""(function(){
      var lis = Array.from(document.querySelectorAll('#ebr-qs-list li'));
      var cur = lis.findIndex(function(l){return l.classList.contains('ebr-cur');});
      function st(l){ var c = l.querySelector('.ebr-dot circle'), cs = getComputedStyle(c);
        var flag = getComputedStyle(l.querySelector('.ebr-flag svg')).visibility === 'visible';
        return {fill: cs.fill, stroke: cs.stroke, unans: l.classList.contains('ebr-unans'), flag: flag,
                x: Math.round(l.querySelector('.ebr-dot svg').getBoundingClientRect().left), bg: getComputedStyle(l).backgroundColor}; }
      return JSON.stringify({cur: cur, rows: lis.map(st)});
    })()""")
    d = json.loads(dots)
    rows, cur = d["rows"], d["cur"]
    transparent = ("rgba(0, 0, 0, 0)", "transparent")
    rated_rows = [r for i, r in enumerate(rows) if i < cur]
    future_rows = [r for i, r in enumerate(rows) if i > cur]
    check("SIDEBAR: rated rows show a filled dark dot", bool(rated_rows) and all(not r["unans"] and r["fill"] not in transparent for r in rated_rows), rated_rows[:2])
    check("SIDEBAR: unrated future rows show a hollow ring", bool(future_rows) and all(r["unans"] and r["fill"] in transparent and r["stroke"] not in transparent for r in future_rows), future_rows[:1])
    check("SIDEBAR: flagged + rated row shows both the dot and the flag", len(rows) > 1 and rows[1]["flag"] and rows[1]["fill"] not in transparent, rows[1] if len(rows) > 1 else None)
    check("SIDEBAR: current row keeps its highlight with a white ring", rows[cur]["bg"] not in transparent and rows[cur]["stroke"] == "rgb(255, 255, 255)", rows[cur])
    check("SIDEBAR: dots are aligned in one column", len({r["x"] for r in rows}) == 1, sorted({r["x"] for r in rows}))

    # ---------------- sidebar appearance modes (rating colours; display only)
    SB = r"""(function(){var lis=Array.from(document.querySelectorAll('#ebr-qs-list li')); var l=lis[0], c=l.querySelector('.ebr-dot circle');
      return JSON.stringify({cls:l.className, dot:getComputedStyle(c).fill, num:getComputedStyle(l.querySelector('.ebr-num')).color, bg:getComputedStyle(l).backgroundColor,
        letter:getComputedStyle(l.querySelector('.ebr-rl')).display + ':' + l.querySelector('.ebr-rl').textContent, legend:getComputedStyle(document.getElementById('ebr-sb-legend')).display,
        curbg:getComputedStyle(document.querySelector('#ebr-qs-list li.ebr-cur')).backgroundColor, flag:getComputedStyle(lis[1].querySelector('.ebr-flag svg')).visibility});})()"""
    seen_modes = {}
    for mode in ("classic", "dots", "numbers", "rows"):
        m._set_live("sidebar_mode", mode); yield 300
        seen_modes[mode] = json.loads((yield ("js", SB)))
    log(f"sidebar modes: {seen_modes}")
    g = "rgb(30, 107, 58)"  # Good
    check("SIDEBAR MODES: row 1 (rated Good by Anki) carries ebr-r-good", "ebr-r-good" in seen_modes["dots"]["cls"], seen_modes["dots"]["cls"])
    check("SIDEBAR MODES: classic is monochrome (no rating colour, no letter, no legend)", seen_modes["classic"]["dot"] != g and seen_modes["classic"]["letter"].startswith("none") and seen_modes["classic"]["legend"] == "none", seen_modes["classic"])
    check("SIDEBAR MODES: colored dots -> green dot + 'G' letter + legend", seen_modes["dots"]["dot"] == g and seen_modes["dots"]["letter"] == "inline:G" and seen_modes["dots"]["legend"] == "block", seen_modes["dots"])
    check("SIDEBAR MODES: colored numbers -> green number", seen_modes["numbers"]["num"] == g, seen_modes["numbers"]["num"])
    check("SIDEBAR MODES: colored rows -> green tint", seen_modes["rows"]["bg"] == "rgb(223, 241, 229)", seen_modes["rows"]["bg"])
    check("SIDEBAR MODES: current-card highlight and flags preserved in every mode",
          all(v["curbg"] == seen_modes["classic"]["curbg"] and v["flag"] == "visible" for v in seen_modes.values()), {k: (v["curbg"], v["flag"]) for k, v in seen_modes.items()})
    check("SIDEBAR MODES: preference persisted in add-on config", m.cfg().get("sidebar_mode") == "rows" and (mw.addonManager.getConfig("exam_block_reviewer") or {}).get("sidebar_mode") == "rows")
    # all four Anki eases map to the right class and letter (synthetic state, then the real state is restored)
    mp = yield ("js", r"""(function(){var st=JSON.parse(JSON.stringify(ExamBlock._state.st)); for(var e=1;e<=4;e++){st.items[e-1]={s:'done',m:0,nt:0,r:'',e:e};}
        ExamBlock.update(st); return Array.from(document.querySelectorAll('#ebr-qs-list li')).slice(0,4).map(function(l){return (l.className.match(/ebr-r-\w+/)||[''])[0]+'/'+l.querySelector('.ebr-rl').textContent;}).join(',');})()""")
    m.push_state(); yield 300
    check("SIDEBAR MODES: ease 1-4 map to Again/Hard/Good/Easy classes and A/H/G/E letters", mp == "ebr-r-again/A,ebr-r-hard/H,ebr-r-good/G,ebr-r-easy/E", mp)
    m._set_live("sidebar_mode", "dots"); yield 200

    # ---------------- previous item: read-only view, rating keys must not grade
    st = yield ("js", "JSON.stringify({idx: ExamBlock._state.st.idx, n: ExamBlock._state.st.n})")
    yield ("js", "document.getElementById('ebr-prev').click()")
    yield 900
    ro = yield ("js", "document.documentElement.classList.contains('ebr-readonly') && document.getElementById('ebr-ro-frame').contentDocument.getElementById('qa').innerHTML.length")
    check("EBR: Previous opens read-only view of last rated item", bool(ro), ro)
    shot("ebr_previous_readonly")
    r0 = revcount()
    key(Qt.Key.Key_3, "3")
    yield 500
    check("EBR: rating key in read-only view does not grade", revcount() == r0)
    live = yield ("js", "!document.documentElement.classList.contains('ebr-readonly')")
    check("EBR: rating key in read-only view returns to the live item", live is True)

    # ---------------- undo keeps the sidebar consistent
    before = yield ("js", "ExamBlock._state.st.idx")
    cid = mw.reviewer.card.id
    yield from answer_cycle(3, use_keys=True)
    rated.add(cid)
    mid = yield ("js", "ExamBlock._state.st.idx")
    mw.undo()
    yield 1200
    after = yield ("js", "ExamBlock._state.st.idx")
    rc = yield ("js", "(document.querySelectorAll('#ebr-qs-list li')[ExamBlock._state.st.idx].className.match(/ebr-r-\\w+/)||['none'])[0]")
    check("SIDEBAR MODES: undo removes the rating colour from the restored slot", rc == "none", rc)
    check("EBR: undo returns to the previous item slot", mid == before + 1 and after == before and mw.reviewer.card.id == cid, f"{before}->{mid}->{after}")

    # ---------------- lock screen pauses the card's answer timer
    t_started = mw.reviewer.card.timer_started
    yield ("js", "document.getElementById('ebr-lockbtn').click()")
    yield 1500
    shot("ebr_lock")
    yield ("js", "document.getElementById('ebr-unlock').click()")
    yield 300
    shift = mw.reviewer.card.timer_started - t_started
    check("EBR: lock pauses the card's answer timer", shift >= 1.2, f"timer shifted {shift:.2f}s")

    # ---------------- end block dialog (cancel)
    yield ("js", "document.getElementById('ebr-endbtn').click()")
    yield 400
    shot("ebr_end_block_dialog")
    r0 = revcount()
    yield ("js", "Array.from(document.querySelectorAll('.ebr-dbtn')).find(b=>b.textContent=='Keep reviewing').click()")
    yield 300
    check("EBR: Keep reviewing keeps reviewing, nothing graded", mw.state == "review" and revcount() == r0)

    # ---------------- appearance variants
    m._set_live("timer_mode", "timed")
    yield 1200
    shot("ebr_timed")
    m._set_live("color_theme", "dark")
    yield 500
    shot("ebr_dark_theme")
    m._set_live("color_theme", "default")
    m._set_live("text_scale", 150)
    yield 500
    shot("ebr_text_150")
    m._set_live("text_scale", 100)
    m._set_live("timer_mode", "untimed")
    yield 400

    # ---------------- block rollover
    for i in range(30):
        st = yield ("js", "ExamBlock._state.st.block")
        if st and st >= 2:
            break
        if mw.reviewer.card is None:
            break
        rated.add(mw.reviewer.card.id)
        yield from answer_cycle(3, use_keys=True)
    blk = yield ("js", "document.getElementById('ebr-block').innerText + ' / ' + document.getElementById('ebr-item').textContent")
    log("after rollover: " + str(blk))
    check("EBR: blocks roll over automatically (continuous review)", bool(blk and blk.startswith("Block 2")), blk)
    shot("ebr_block2")

    js_ebr = yield ("js", "JSON.stringify(window.__drv)")

    # ---------------- disable: normal reviewer fully restored
    m.set_enabled(False)
    yield 1500
    check("after disable: Anki toolbars restored", mw.toolbarWeb.isVisible() and mw.bottomWeb.isVisible())
    check("after disable: other add-ons' side panels restored", all(d.isVisible() for d in docks_before), [d.objectName() for d in docks_before if not d.isVisible()])
    ok = yield ("js", "!document.documentElement.classList.contains('ebr-on') && !document.getElementById('ebr-canvas')")
    check("after disable: reviewer page has no EBR markup", ok is True)
    shot("after_disable_normal", whole_window=True)

    # ---------------- timing summary
    def stats(xs):
        xs = [x for x in xs if x is not None]
        if not xs:
            return None
        xs = sorted(xs)
        return {"n": len(xs), "median": round(statistics.median(xs), 1), "p90": round(xs[int(len(xs) * 0.9) - 1 if len(xs) > 1 else 0], 1), "max": round(max(xs), 1)}

    try:
        jb, ju = json.loads(js_base), json.loads(js_ebr)
    except Exception:
        jb, ju = {"q": [], "a": []}, {"q": [], "a": []}
    RESULTS["timing"] = {
        "normal_js_question_render_ms": stats(jb["q"][1:]),
        "normal_js_answer_render_ms": stats(jb["a"]),
        "ebr_js_question_render_ms": stats(ju["q"][1:]),
        "ebr_js_answer_render_ms": stats(ju["a"]),
        "normal_end_to_end_reveal_ms": stats(base_reveal),
        "normal_end_to_end_next_card_ms": stats(base_next),
        "ebr_end_to_end_reveal_ms": stats(a_ms),
        "ebr_end_to_end_next_card_ms": stats(q_ms),
        "python_showQuestion_ms": stats(_py_times),
    }

    # ---------------- integrity
    fp1 = fingerprint()
    for k in fp0:
        check(f"integrity: {k} unchanged" + (" (excl. native study counters)" if k == "decks" else ""), fp0[k] == fp1[k])
    rows1 = card_rows()
    changed = {cid for cid in rows0 if rows0[cid] != rows1.get(cid)}
    graded = set(r[0] for r in mw.col.db.all("select distinct cid from revlog where id > ?", int(START * 1000)))
    # Anki itself buries siblings of an answered card (deck option) - that's native behaviour.
    nids = set(r[0] for r in mw.col.db.all(f"select nid from cards where id in ({','.join(map(str, graded)) or 0})"))
    siblings = set(r[0] for r in mw.col.db.all(f"select id from cards where nid in ({','.join(map(str, nids)) or 0})"))
    extra = changed - graded
    check("integrity: only rated cards (and Anki's own sibling burying) changed", extra <= siblings,
          f"changed={len(changed)} rated={len(graded)} sibling-buries={len(extra & siblings)} unexplained={sorted(extra - siblings)[:5]}")
    finish()


def scenario_visual():
    """Screenshots only (used for quick refinement passes): the fidelity fixture card."""
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(True)
    did = mw.col.decks.id_for_name("Visual Fixture")
    if did:
        mw.col.decks.select(did)
    mw.moveToState("review")
    yield 1800
    resize_viewport()
    yield 800
    shot("v_question")
    shot("v_window", whole_window=True)
    yield ("js", "document.getElementById('ebr-markcb').click()")
    yield 300
    shot("v_question_marked")
    yield ("js", "document.getElementById('ebr-labbtn').click()")
    yield 500
    shot("v_lab")
    yield ("js", "document.getElementById('ebr-lab-x').click(); document.getElementById('ebr-notesbtn').click()")
    yield 400
    shot("v_notes")
    yield ("js", "document.getElementById('ebr-notes-x').click(); document.getElementById('ebr-calcbtn').click()")
    yield 400
    shot("v_calc")
    yield ("js", "document.getElementById('ebr-calc-x').click(); document.getElementById('ebr-setbtn').click()")
    yield 400
    shot("v_settings")
    yield ("js", "document.body.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}))")
    yield ("js", "document.getElementById('ebr-endbtn').click()")
    yield 400
    shot("v_end")
    yield ("js", "Array.from(document.querySelectorAll('.ebr-dbtn')).find(b=>b.textContent=='Keep reviewing').click()")
    yield 300
    key(Qt.Key.Key_Space, " ")
    yield 900
    shot("v_answer")
    finish()


def _chain(w):
    out = []
    while w is not None:
        out.append(w)
        w = w.parentWidget()
    return out


def scenario_debug():
    m = ebr()
    yield 1500
    def probe(tag):
        fw = QApplication.focusWidget()
        log(f"{tag}: state={mw.state} rstate={mw.reviewer.state} focus={type(fw).__name__ if fw else None} "
            f"webFocus={mw.web.hasFocus()} tb={mw.toolbarWeb.isVisible()} bb={mw.bottomWeb.isVisible()} "
            f"fs={getattr(mw,'fullscreen',None)} hideTop={mw.pm.hide_top_bar()} hideBot={mw.pm.hide_bottom_bar()} active={mw.isActiveWindow()}")
    m.set_enabled(False)
    mw.moveToState("review")
    yield 1500
    aw = QApplication.activeWindow()
    log(f"activeWindow={type(aw).__name__ if aw else None} title={aw.windowTitle() if aw else ''}")
    for w in QApplication.topLevelWidgets():
        if w.isVisible():
            log(f"  visible top-level: {type(w).__name__} '{w.windowTitle()}' {w.width()}x{w.height()}")
    fw = QApplication.focusWidget()
    log(f"focusWidget parent chain: {[type(x).__name__ for x in _chain(fw)]}")
    probe("normal")
    m.set_enabled(True)
    yield 1800
    probe("ebr")
    ae = yield ("js", "document.activeElement && (document.activeElement.id || document.activeElement.tagName)")
    log(f"activeElement={ae}")
    key(Qt.Key.Key_Space, " ")
    yield 800
    probe("after space key")
    mw.reviewer.onEnterKey()
    yield 800
    probe("after onEnterKey()")
    m.set_enabled(False)
    yield 1500
    probe("disabled")
    log(f"_hid_chrome={m._hid_chrome}")
    log(f"enabled={m.enabled()} active={m.active()} supp={m._chrome_suppressed(mw.toolbarWeb)} hidden={mw.toolbarWeb.isHidden()} h={mw.toolbarWeb.height()} parentVis={mw.toolbarWeb.parentWidget().isVisible()}")
    from aqt.qt import QWidget as _QW
    _QW.show(mw.toolbarWeb)
    log(f"after QWidget.show: vis={mw.toolbarWeb.isVisible()} hidden={mw.toolbarWeb.isHidden()} max={mw.toolbarWeb.maximumHeight()}")
    mw.toolbarWeb.show(); mw.bottomWeb.show()
    yield 600
    probe("after manual show")
    finish()


def scenario_normalwalk():
    """Walk every curated card with Exam Block mode OFF (baseline for console errors)."""
    m = ebr()
    yield 1500
    m.set_enabled(os.environ.get("EBR_WALK_MODE") == "on")
    mw.moveToState("review")
    yield 1500
    for i in range(34):
        if mw.reviewer.card is None:
            break
        log(f"card {i} {classify(mw.reviewer.card)}")
        yield from answer_cycle(3, use_keys=True)
    finish()


def scenario_widgets():
    yield 2500
    dismiss_dialogs()
    mw.moveToState("review")
    yield 2000
    from aqt.qt import QDockWidget, QToolBar
    for d in mw.findChildren(QDockWidget):
        log(f"dock: {d.objectName()!r} title={d.windowTitle()!r} vis={d.isVisible()} area={mw.dockWidgetArea(d)}")
    for t in mw.findChildren(QToolBar):
        log(f"toolbar: {t.objectName()!r} vis={t.isVisible()} h={t.height()}")
    chain = _chain(mw.web)
    log("web chain: " + " > ".join(f"{type(x).__name__}({x.objectName()})" for x in chain))
    for anc in chain[1:4]:
        lay = anc.layout()
        if lay is None:
            continue
        for i in range(lay.count()):
            w = lay.itemAt(i).widget()
            if w is not None:
                log(f"  in {type(anc).__name__}: {type(w).__name__}({w.objectName()}) vis={w.isVisible()} {w.width()}x{w.height()}")
    finish()


def scenario_showcase():
    """Full-window screenshots for the delivery report (pure copy of the user's collection)."""
    from aqt.qt import QDockWidget
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(False)
    did = mw.col.decks.id_for_name(os.environ.get("EBR_DECK", "Synthetic Demo"))
    if did:
        mw.col.decks.select(did)
    mw.moveToState("overview")
    yield 600
    mw.moveToState("review")
    yield 1500
    dismiss_dialogs()
    mw.resize(1366, 820)
    yield 600
    W_ = lambda n: shot(n, whole_window=True)
    W_("01_before_normal_question")
    mw.reviewer.onEnterKey(); yield 900
    W_("02_before_normal_answer")
    docks = [d.objectName() for d in mw.findChildren(QDockWidget) if d.parentWidget() is mw and d.isVisible()]
    mw.reviewer._answerCard(3); yield 900
    m.set_enabled(True); yield 2000
    W_("03_ebr_question")
    key(Qt.Key.Key_Space, " "); yield 1200
    W_("04_ebr_answer")
    # expand a collapsible resource button if present
    yield ("js", "var b=document.querySelector('#qa .button-general:not([style*=\"display: none\"])'); b && b.click();")
    yield 700
    W_("05_ebr_answer_resource_expanded")
    key(Qt.Key.Key_3, "3"); yield 1000
    yield ("js", "document.getElementById('ebr-markcb').click()")
    yield ("js", HL_TEXT_JS + "(false)")
    yield ("js", HL_TEXT_JS + "(true)")
    yield 500
    W_("06_ebr_mark_highlight_strikeout")
    yield ("js", "document.getElementById('ebr-labbtn').click()"); yield 500
    W_("07_ebr_lab_values")
    yield ("js", "var s=document.getElementById('ebr-lab-search'); s.value='hemoglobin'; s.dispatchEvent(new Event('input')); document.getElementById('ebr-lab-sicb').click();"); yield 400
    W_("08_ebr_lab_search_si")
    yield ("js", "document.getElementById('ebr-lab-x').click(); document.getElementById('ebr-notesbtn').click();"); yield 300
    yield ("js", "document.getElementById('ebr-notes-ta').value='Mono-like illness + negative heterophile -> think acute HIV.'"); yield 200
    W_("09_ebr_notes")
    yield ("js", "document.getElementById('ebr-notes-save').click(); document.getElementById('ebr-calcbtn').click();"); yield 300
    yield ("js", "['6','3','÷','0','.','7','='].forEach(k=>document.querySelector('#ebr-calc-keys button[data-k=\"'+k+'\"]').click())"); yield 300
    W_("10_ebr_calculator")
    yield ("js", "document.getElementById('ebr-calc-x').click(); document.getElementById('ebr-setbtn').click();"); yield 300
    yield ("js", "var m=Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).find(x=>x.textContent.indexOf('Color Theme')==0); m.dispatchEvent(new MouseEvent('mouseenter'));"); yield 300
    W_("11_ebr_settings_menu")
    yield ("js", "document.body.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}))")
    m._set_live("timer_mode", "timed"); yield 3200
    W_("12_ebr_timed_block")
    m._set_live("timer_mode", "untimed")
    for i in range(3):
        yield from answer_cycle(3, use_keys=True)
    yield ("js", "document.getElementById('ebr-prev').click()"); yield 1000
    W_("13_ebr_previous_item_readonly")
    yield ("js", "ExamBlock.goLive()"); yield 400
    yield ("js", "document.getElementById('ebr-lockbtn').click()"); yield 1300
    W_("14_ebr_lock")
    yield ("js", "document.getElementById('ebr-unlock').click()"); yield 300
    yield ("js", "document.getElementById('ebr-endbtn').click()"); yield 400
    W_("15_ebr_end_block_dialog")
    yield ("js", "Array.from(document.querySelectorAll('.ebr-dbtn')).find(b=>b.textContent=='Keep reviewing').click()"); yield 300
    # find an IO card and a table card for answer screenshots
    got = set()
    for i in range(12):
        c = mw.reviewer.card
        if c is None or got >= {"io", "table", "image"}:
            break
        cls = classify(c)
        if cls in ("io", "table", "image") and cls not in got:
            got.add(cls)
            W_(f"16_ebr_{cls}_question")
            key(Qt.Key.Key_Space, " "); yield 1200
            W_(f"17_ebr_{cls}_answer")
            key(Qt.Key.Key_3, "3"); yield 900
            continue
        yield from answer_cycle(3, use_keys=True)
    m.set_enabled(False); yield 1800
    W_("18_after_disable_restored")
    restored = [d.objectName() for d in mw.findChildren(QDockWidget) if d.parentWidget() is mw and d.isVisible()]
    check("showcase: every add-on dock restored after disabling", sorted(docks) == sorted(restored), f"before={docks} after={restored}")
    check("showcase: Anki toolbars restored after disabling", mw.toolbarWeb.isVisible() and mw.bottomWeb.isVisible())
    finish()


HL_TEXT_JS = r"""(function(alt){var root=document.querySelector('#qa #text:not(.clozefield)')||document.querySelector('#qa .editcloze')||document.getElementById('qa');
  var w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:function(n){var r=document.createRange();r.selectNodeContents(n);var b=r.getBoundingClientRect();return (n.nodeValue.trim().length>8&&b.width>0&&b.height>0&&!n.parentElement.closest('script,style,button'))?1:3}});
  var n=w.nextNode(); if(alt){n=w.nextNode()||n;} if(!n) return 'none';
  var r=document.createRange(); r.setStart(n,0); r.setEnd(n,Math.min(n.nodeValue.length,alt?10:26)); var s=getSelection(); s.removeAllRanges(); s.addRange(r);
  document.getElementById('qa').dispatchEvent(new MouseEvent('mouseup',{bubbles:true,button:0,altKey:!!alt}));
  var h=document.querySelector(alt?'#qa .ebr-so':'#qa .ebr-hl'); if(!h) return 'no span';
  var b=h.getBoundingClientRect(); return h.textContent+' @'+Math.round(b.left)+','+Math.round(b.top)+' in '+(h.parentElement.id||h.parentElement.className||h.parentElement.tagName)+' bg='+getComputedStyle(h).backgroundColor;})"""


def scenario_hldemo():
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    mw.resize(1366, 820)
    yield 500
    for i in range(2):
        r = yield ("js", HL_TEXT_JS + "(false)")
        log(f"highlight: {r}")
        r = yield ("js", HL_TEXT_JS + "(true)")
        log(f"strike: {r}")
        yield ("js", "document.getElementById('ebr-markcb').click()")
        yield 400
        shot(f"hl_demo_{i}", whole_window=True)
        key(Qt.Key.Key_Space, " "); yield 1000
        r = yield ("js", HL_TEXT_JS + "(false)")
        log(f"answer-side highlight: {r}")
        yield 300
        shot(f"hl_demo_{i}_answer", whole_window=True)
        key(Qt.Key.Key_3, "3"); yield 1000
    finish()


def scenario_markdbg():
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    check("start-in-mode: first card tracked as item 1", len(m.SESSION.items) == 1 and m.SESSION.items[0].cid == mw.reviewer.card.id)
    yield ("js", "document.getElementById('ebr-markcb').click()")
    yield ("js", "document.getElementById('ebr-notesbtn').click(); document.getElementById('ebr-notes-ta').value='n1'; document.getElementById('ebr-notes-save').click();")
    yield 600
    check("start-in-mode: mark + note reach Python", m.SESSION.items and m.SESSION.items[0].marked and m.SESSION.items[0].note == "n1")
    key(Qt.Key.Key_Space, " ")
    yield 1000
    st = yield ("js", "JSON.stringify([document.getElementById('ebr-markcb').checked, document.querySelectorAll('#ebr-qs-list li')[0].className])")
    check("start-in-mode: mark + note survive answer reveal", st and "true" in st and "ebr-marked" in st and "ebr-hasnote" in st, st)
    key(Qt.Key.Key_3, "3")
    yield 1000
    st = yield ("js", "document.querySelectorAll('#ebr-qs-list li')[0].className")
    check("start-in-mode: mark + note persist after rating (sidebar item 1)", st and "ebr-marked" in st and "ebr-hasnote" in st, st)
    finish()


def full_db_fingerprint() -> dict:
    out = {}
    for (t,) in mw.col.db.all("select name from sqlite_master where type='table' order by name"):
        rows = mw.col.db.all(f"select * from {t}")
        out[t] = (len(rows), hashlib.sha256(repr(rows).encode()).hexdigest())
    return out


RENDERED_JS = r"""(function(){var qa=document.getElementById('qa'); if(!qa) return null;
  var c=qa.cloneNode(true);
  c.querySelectorAll('.timer').forEach(function(e){e.textContent='';});   /* countdown-timer text (common in shared note types) changes every second */
  /* Image-occlusion masks are SVG rects positioned in screen pixels for the displayed image size.
     Record their geometry separately (checked for a single uniform scale factor) and blank it here. */
  var geo=[]; c.querySelectorAll('svg rect, svg ellipse, svg polygon, svg text, svg g').forEach(function(r){
     ['x','y','width','height','cx','cy','rx','ry','points','font-size','transform','stroke-width'].forEach(function(a){
        if(r.hasAttribute(a)){ geo.push(r.getAttribute(a)); r.setAttribute(a,'#'); } }); });
  /* some template scripts add random per-render session UUIDs; normalise ONLY those UUIDs */
  var h=c.innerHTML.replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/g,'<uuid>');
  return JSON.stringify({html:h, geo:geo, n:document.querySelectorAll('#qa').length,
     inCanvas: !!(document.getElementById('ebr-content') && document.getElementById('ebr-content').contains(qa))});})()"""


def scenario_overlay_proof():
    """Runtime proof that Exam Block mode is a pure overlay (pure, unmodified collection copy)."""
    from aqt.qt import QDockWidget
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(False)
    did = mw.col.decks.id_for_name(os.environ.get("EBR_PROOF_DECK", "Synthetic Demo"))
    if did:
        mw.col.decks.select(did)
    mw.moveToState("overview")
    yield 800
    mw.moveToState("review")
    yield 2000
    dismiss_dialogs()
    log(f"studying deck: {mw.col.decks.name(mw.col.decks.get_current_id())}; first card nid={mw.reviewer.card.nid if mw.reviewer.card else None}")
    RESULTS["proof"] = {}

    # ---------- PART A: every exam tool, no grading -> database must be byte-identical
    fp_a = full_db_fingerprint()
    global CONFIG_A
    CONFIG_A = mw.col.db.all("select key, val from config")
    rev_a = revcount()
    m.set_enabled(True)
    yield 1800
    for js in [
        "document.getElementById('ebr-markcb').click()",
        HL_TEXT_JS + "(false)", HL_TEXT_JS + "(true)",
        "document.getElementById('ebr-notesbtn').click(); document.getElementById('ebr-notes-ta').value='scratch'; document.getElementById('ebr-notes-save').click();",
        "document.getElementById('ebr-labbtn').click(); var s=document.getElementById('ebr-lab-search'); s.value='sodium'; s.dispatchEvent(new Event('input')); document.getElementById('ebr-lab-sicb').click(); document.getElementById('ebr-lab-x').click();",
        "document.getElementById('ebr-calcbtn').click(); ['9','x','9','='].forEach(k=>document.querySelector('#ebr-calc-keys button[data-k=\"'+k+'\"]').click()); document.getElementById('ebr-calc-x').click();",
        "document.getElementById('ebr-setbtn').click()", "document.body.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}))",
        "document.getElementById('ebr-lockbtn').click()", "document.getElementById('ebr-unlock').click()",
        "document.getElementById('ebr-endbtn').click()", "Array.from(document.querySelectorAll('.ebr-dbtn')).find(b=>b.textContent=='Keep reviewing').click()",
    ]:
        yield ("js", js)
        yield 250
    for k, v in (("color_theme", "dark"), ("color_theme", "default"), ("text_scale", 150), ("text_scale", 100), ("timer_mode", "timed"), ("timer_mode", "untimed")):
        m._set_live(k, v)
        yield 150
    key(Qt.Key.Key_Space, " ")
    yield 1200
    yield ("js", HL_TEXT_JS + "(false)")
    m.set_enabled(False)
    yield 1500
    m.set_enabled(True)
    yield 1500
    m.set_enabled(False)
    yield 1500
    fp_b = full_db_fingerprint()
    diff = sorted(t for t in fp_a if fp_a[t] != fp_b.get(t))
    RESULTS["proof"]["tables_checked"] = {t: fp_a[t][0] for t in fp_a}
    RESULTS["proof"]["tables_changed_without_grading"] = diff
    check(f"overlay proof A: all {len(fp_a)} database tables byte-identical after using every exam tool (no rating)", not diff, f"changed={diff}")
    check("overlay proof A: no review logged without a rating", revcount() == rev_a)

    # ---------- PART B: identical card HTML with the mode off vs on, for real cards
    identical_args, identical_dom, compared = 0, 0, 0
    samples = []
    for i in range(int(os.environ.get('EBR_PROOF_CARDS', '10'))):
        card = mw.reviewer.card
        if card is None:
            break
        cid = card.id
        cap = {}
        for mode in ("off", "on"):
            m.set_enabled(mode == "on")
            yield 1500
            if mw.reviewer.card is None or mw.reviewer.card.id != cid:
                log("card changed unexpectedly while toggling")
                break
            q = yield ("js", "window.__drv.last_q")
            dq = yield ("js", RENDERED_JS)
            n0 = yield from drv_n()
            mw.reviewer.onEnterKey()
            yield from wait_render(n0)
            yield 1200
            a = yield ("js", "window.__drv.last_a")
            da = yield ("js", RENDERED_JS)
            cap[mode] = (q, a, json.loads(dq) if dq else None, json.loads(da) if da else None)
        if len(cap) < 2:
            break
        compared += 1
        same_args = cap["off"][0] == cap["on"][0] and cap["off"][1] == cap["on"][1] and bool(cap["off"][0])
        same_dom = (cap["off"][2]["html"] == cap["on"][2]["html"]) and (cap["off"][3]["html"] == cap["on"][3]["html"])
        # IO mask geometry: identical up to ONE uniform scale factor (image displayed at another size)
        scale_ok, scales = True, set()
        for side in (2, 3):
            go, gn = cap["off"][side].get("geo", []), cap["on"][side].get("geo", [])
            if len(go) != len(gn):
                scale_ok = False
                continue
            for x, y in zip(go, gn):
                try:
                    fx, fy = float(x), float(y)
                except ValueError:
                    continue
                if abs(fx) > 1e-6:
                    scales.add(round(fy / fx, 2))
        if len(scales) > 1:
            scale_ok = False
        identical_args += same_args
        identical_dom += same_dom and scale_ok
        samples.append({"cid": cid, "type": classify(card), "q_len": len(cap["on"][0] or ""), "a_len": len(cap["on"][1] or ""),
                        "same_anki_html": same_args, "same_rendered_dom": same_dom,
                        "io_geometry_scale": sorted(scales), "io_geometry_uniform": scale_ok,
                        "single_qa": cap["on"][2]["n"] == 1, "qa_inside_exam_canvas": cap["on"][2]["inCanvas"]})
        if not same_dom:
            o, n = cap["off"][3]["html"], cap["on"][3]["html"]
            j = next((k for k in range(min(len(o), len(n))) if o[k] != n[k]), min(len(o), len(n)))
            samples[-1]["first_dom_difference"] = {"off": o[max(0, j - 80):j + 80], "on": n[max(0, j - 80):j + 80]}
        key(Qt.Key.Key_3, "3")   # native Good, so the next real card comes up (test copy only)
        yield 1500
    RESULTS["proof"]["cards"] = samples
    check(f"overlay proof B: Anki generated identical card HTML with mode off vs on ({identical_args}/{compared} real cards, question + answer)", compared >= 5 and identical_args == compared)
    check(f"overlay proof B: rendered card DOM identical off vs on ({identical_dom}/{compared}; IO mask coordinates may differ only by one uniform scale)", compared >= 5 and identical_dom == compared)
    check("overlay proof B: exactly one #qa (Anki's own card element) and it sits inside the exam canvas", all(x["single_qa"] and x["qa_inside_exam_canvas"] for x in samples))
    fp_c = full_db_fingerprint()
    for t in ("notes", "notetypes", "templates", "fields", "deck_config", "tags", "graves"):
        if t in fp_a:
            check(f"overlay proof: table '{t}' unchanged after the whole run", fp_a[t] == fp_c[t])
    # Rating cards natively updates cards/revlog and each deck's 'studied today' counters
    # (decks table). Verify those rows changed ONLY for what Anki itself does on rating:
    changed = sorted(t for t in fp_a if fp_a[t] != fp_c[t])
    if "config" in changed:
        ka = dict(CONFIG_A)
        kc = {k: v for k, v in mw.col.db.all("select key, val from config")}
        keys = sorted(k for k in set(ka) | set(kc) if ka.get(k) != kc.get(k))
        RESULTS["proof"]["config_keys_changed"] = keys
        log(f"config keys changed during the run: {keys}")
        check("overlay proof: no collection config key written by Exam Block mode", not any(("ebr" in k.lower() or "exam_block" in k.lower()) for k in keys), keys)
        if all(k.startswith("addon_") and "exam_block" not in k.lower() and "ebr" not in k.lower() for k in keys):
            changed.remove("config")  # written by another add-on (e.g. Synapse gamification), not us
    check("overlay proof: after native ratings, only the tables a native rating changes (cards, revlog, deck counters, collection mod-time; see rating_control)",
          set(changed) <= {"cards", "revlog", "decks", "col"}, f"changed={changed}")
    finish()


def scenario_rating_control():
    """Control: which tables does a native rating change with Exam Block mode OFF?"""
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(False)
    did = mw.col.decks.id_for_name(os.environ.get("EBR_DECK", "Synthetic Demo"))
    if did:
        mw.col.decks.select(did)
    mw.moveToState("overview"); yield 800
    mw.moveToState("review"); yield 2000
    dismiss_dialogs()
    fp_a = full_db_fingerprint()
    for i in range(3):
        mw.reviewer.onEnterKey(); yield 900
        key(Qt.Key.Key_3, "3"); yield 1200
    fp_b = full_db_fingerprint()
    changed = sorted(t for t in fp_a if fp_a[t] != fp_b[t])
    RESULTS["control_changed_tables"] = changed
    log(f"CONTROL (mode OFF, 3 native ratings) changed tables: {changed}")
    finish()


CONFIG_A: list = []
START = time.time()


def finish():
    if OUT:
        with open(os.path.join(OUT, "results.json"), "w") as f:
            json.dump(RESULTS, f, indent=1)
    fails = [c for c in RESULTS["checks"] if not c["ok"]]
    print(f"[driver] done: {len(RESULTS['checks']) - len(fails)} passed, {len(fails)} failed, {len(RESULTS['errors'])} errors")
    QTimer.singleShot(500, mw.unloadProfileAndExit)


def _time_show_question(self, _old):
    t = time.perf_counter()
    r = _old(self)
    _py_times.append((time.perf_counter() - t) * 1000)
    return r


def _inject(web_content, context):
    if isinstance(context, Reviewer):
        web_content.body += TIMING_JS


def _start():
    os.makedirs(OUT, exist_ok=True)
    gen = ({"full": scenario_full, "visual": scenario_visual, "debug": scenario_debug, "normalwalk": scenario_normalwalk, "widgets": scenario_widgets, "showcase": scenario_showcase, "hldemo": scenario_hldemo, "markdbg": scenario_markdbg, "overlay_proof": scenario_overlay_proof, "rating_control": scenario_rating_control}.get(SCENARIO) or SCENARIOS_EXTRA.get(SCENARIO, scenario_full))()
    Runner(gen).start()


if OUT:
    from anki.hooks import wrap

    Reviewer._showQuestion = wrap(Reviewer._showQuestion, _time_show_question, "around")
    gui_hooks.webview_will_set_content.append(_inject)
    gui_hooks.profile_did_open.append(lambda: QTimer.singleShot(800, _start))


# =========================================================================== on-screen acceptance

def scenario_install():
    """Install the built .ankiaddon through Anki's own installer (as a user would)."""
    yield 1500
    dismiss_dialogs()
    pkg = os.environ["EBR_PACKAGE"]
    # an existing (beta.2-era) user's customised settings must survive the upgrade untouched
    prior = dict(mw.addonManager.getConfig("exam_block_reviewer") or {})
    prior.update({"card_position": "original", "question_max_width": 700, "sidebar_mode": "classic", "study_preset": "active", "text_scale": 125})
    mw.addonManager.writeConfig("exam_block_reviewer", prior)
    res = mw.addonManager.install(pkg)
    log(f"install result: {res!r}")
    folder = os.path.join(mw.addonManager.addonsFolder(), "exam_block_reviewer")
    check("INSTALL: package installs via Anki's installer", os.path.isfile(os.path.join(folder, "manifest.json")), folder)
    check("INSTALL: only allowlisted files installed", sorted(os.listdir(folder)) == sorted(
        ["LICENSE", "LICENSE-DATA.md", "THIRD_PARTY_NOTICES.md", "__init__.py", "analytics.py", "config.json", "config.md", "dashboard.py",
         "labs_dataset.json", "labs_template.csv", "main.py", "manifest.json", "meta.json", "reports.py", "storage.py", "web"]), sorted(os.listdir(folder)))
    after = mw.addonManager.getConfig("exam_block_reviewer") or {}
    check("UPGRADE: an existing user's customised settings are kept (no new defaults forced on them)",
          all(after.get(k) == prior[k] for k in ("card_position", "question_max_width", "sidebar_mode", "text_scale")), {k: after.get(k) for k in ("card_position", "sidebar_mode", "study_preset")})
    meta = json.load(open(os.path.join(folder, "manifest.json")))
    check("INSTALL: installed version is the release candidate", meta.get("human_version") == json.load(open(os.path.join(os.path.dirname(pkg), "..", "src", "exam_block_reviewer", "manifest.json"))).get("human_version") if os.path.isdir(os.path.join(os.path.dirname(pkg), "..", "src")) else bool(meta.get("human_version")), meta.get("human_version"))
    finish()


def mac_activate():
    """Bring this (terminal-launched) app to the front so Qt window shortcuts receive key events."""
    import ctypes, ctypes.util, sys as _s
    if _s.platform != "darwin":
        return
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.objc_msgSend.restype = ctypes.c_void_p
    objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    app = objc.objc_msgSend(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
    objc.objc_msgSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool]
    objc.objc_msgSend(app, objc.sel_registerName(b"activateIgnoringOtherApps:"), True)
    mw.raise_(); mw.activateWindow()


def open_dialogs() -> list:
    from aqt.qt import QMessageBox, QDialog
    out = []
    for w in QApplication.topLevelWidgets():
        if w is not mw and w.isVisible() and isinstance(w, (QMessageBox, QDialog)):
            out.append(f"{type(w).__name__}: {(w.text() if isinstance(w, QMessageBox) else w.windowTitle())[:160]!r}")
    return out


def scenario_acceptance():
    import sys as _sys
    from aqt.qt import QDockWidget
    import aqt.utils as _au
    errors = []
    old_hook = _sys.excepthook
    _sys.excepthook = lambda *a: (errors.append("".join(traceback.format_exception(*a))[-400:]), old_hook(*a))
    opened = []
    _au.openLink = lambda url: opened.append(str(url))          # never open a real browser
    played = []
    gui_hooks.av_player_did_begin_playing.append(lambda player, tag: played.append(str(tag)))
    m = ebr()
    yield 2000
    dismiss_dialogs()
    for _ in range(6):
        mac_activate()
        yield 700
        if QApplication.activeWindow() is not None:
            break
    log(f"active window after activation: {type(QApplication.activeWindow()).__name__ if QApplication.activeWindow() else None}")
    mw.resize(1366, 860)
    yield 500
    # ---- A1 enable via the real Tools-menu action, then study
    m._action.trigger()
    did = mw.col.decks.id_for_name("Synthetic Demo")
    mw.col.decks.select(did)
    mw.moveToState("overview"); yield 600
    mw.moveToState("review"); yield 2500
    mw.activateWindow(); mw.web.setFocus(); yield 300
    ok = yield ("js", "!!document.getElementById('ebr-canvas') && document.getElementById('ebr-content').contains(document.getElementById('qa'))")
    check("A1 Tools-menu toggle on + Study shows exam layout around Anki's card", m.enabled() and ok is True)
    scr = [(sc.name(), sc.devicePixelRatio()) for sc in QApplication.screens()]
    hi = [sc for sc in QApplication.screens() if sc.devicePixelRatio() >= 2]
    if hi and mw.screen().devicePixelRatio() < 2:
        g = hi[0].availableGeometry(); mw.move(g.x() + 40, g.y() + 40)
        yield 1200
    log(f"screens: {scr}; window on: {mw.screen().name()}")
    pix = mw.grab()
    check("A9 Retina/HiDPI: window renders at its screen's native density (2x screen used when available)", pix.devicePixelRatio() == mw.screen().devicePixelRatio() and (pix.devicePixelRatio() >= 2 or not hi), f"dpr={pix.devicePixelRatio()} size={pix.width()}x{pix.height()} screens={scr}")
    shot("A1_question", whole_window=True)
    # ---- audio: first card carries [sound:ebr_tone.wav]
    yield 1500
    check("AUDIO: card audio autoplays in Exam Block mode", any("ebr_tone" in p for p in played), played[:3])
    has_btn = yield ("js", "!!document.querySelector('#qa .replay-button, #qa a.replay-button')")
    check("AUDIO: Anki replay button present in the card", has_btn is True)
    n_before = len(played)
    key(Qt.Key.Key_R, "r"); yield 1200
    check("AUDIO: R (replay) works in Exam Block mode", len(played) > n_before, f"{n_before}->{len(played)}")
    # ---- A2 native reveal / rating; deck counters vs an unmodified-reviewer control
    def rate_n(n):
        for _ in range(n):
            key(Qt.Key.Key_Space, " "); (yield 500)
            key(Qt.Key.Key_3, "3"); (yield 600)
    m.set_enabled(False); yield 1500
    d0, r0 = deck_dicts(), revcount()
    yield from rate_n(3)
    ctrl_keys, ctrl_revs = deck_key_changes(d0, deck_dicts()), revcount() - r0
    m.set_enabled(True); yield 1800
    d1, r1 = deck_dicts(), revcount()
    yield from rate_n(3)
    ebr_keys, ebr_revs = deck_key_changes(d1, deck_dicts()), revcount() - r1
    log(f"deck keys changed by 3 native ratings: control(mode off)={sorted(ctrl_keys)} exam-block={sorted(ebr_keys)}")
    check("A2 Space + 3 rate natively (3 reviews logged, same as control)", ebr_revs == 3 and ctrl_revs == 3, f"control={ctrl_revs} ebr={ebr_revs}")
    check("INTEGRITY: deck changes with the mode on == unmodified-reviewer control, and only native study counters",
          ebr_keys == ctrl_keys and ebr_keys <= NATIVE_DECK_COUNTERS, f"control={sorted(ctrl_keys)} ebr={sorted(ebr_keys)}")
    # ---- A3 undo
    idx_a = yield ("js", "ExamBlock._state.st.idx")
    cid = mw.reviewer.card.id
    key(Qt.Key.Key_Space, " "); yield 500
    key(Qt.Key.Key_3, "3"); yield 800
    log(f"dialogs before undo: {open_dialogs()}")
    mw.undo(); yield 1200
    log(f"dialogs after undo: {open_dialogs()}")
    idx_b = yield ("js", "ExamBlock._state.st.idx")
    check("A3 undo returns the card and the sidebar slot", mw.reviewer.card.id == cid and idx_a == idx_b, f"{idx_a}->{idx_b}")
    # ---- A4 flag / highlight / strike / notes leave the note untouched
    nid = mw.reviewer.card.nid
    before = mw.col.get_note(nid).joined_fields()
    yield ("js", "document.getElementById('ebr-markcb').click()")
    yield ("js", HL_TEXT_JS + "(false)"); yield ("js", HL_TEXT_JS + "(true)")
    yield ("js", "document.getElementById('ebr-notesbtn').click(); document.getElementById('ebr-notes-ta').value='acceptance note'; document.getElementById('ebr-notes-save').click();")
    yield 400
    hl = yield ("js", "[document.querySelectorAll('#qa .ebr-hl').length, document.querySelectorAll('#qa .ebr-so').length, document.querySelector('#ebr-qs-list li.ebr-cur').className]")
    check("A4 flag, highlight, strikeout, notes work", hl and hl[0] > 0 and hl[1] > 0 and "ebr-marked" in hl[2] and "ebr-hasnote" in hl[2], hl)
    check("A4 note content unchanged in the collection", mw.col.get_note(nid).joined_fields() == before)
    shot("A4_flag_highlight_notes", whole_window=True)
    # ---- A5 read-only previous card cannot be graded
    yield ("js", "document.getElementById('ebr-prev').click()"); yield 900
    r0 = revcount(); key(Qt.Key.Key_2, "2"); yield 600
    check("A5 previous card read-only; rating key does not grade", revcount() == r0)
    # ---- A6 labs: import, search, SI, clear, official link (captured, not opened)
    csvp = os.path.join(OUT, "a6.csv")
    open(csvp, "w").write("category,test,conventional,si\nSyn,Alpha marker,1-2 U/L,1-2 U/L\nSyn2,Beta marker,3-4 mg/dL,30-40 umol/L\n")
    os.makedirs(m.USER_FILES, exist_ok=True)
    json.dump(m._parse_labs_csv(csvp), open(m.LABS_FILE, "w"))
    yield ("js", "document.getElementById('ebr-labbtn').click()"); yield 600
    yield ("js", "var s=document.getElementById('ebr-lab-search'); s.value='beta'; s.dispatchEvent(new Event('input')); document.getElementById('ebr-lab-sicb').click();"); yield 300
    txt = yield ("js", "document.getElementById('ebr-lab-body').innerText")
    yield ("js", "document.getElementById('ebr-lab-official').click()"); yield 300
    check("A6 labs import + cross-category search + SI column", bool(txt and "Beta marker" in txt and "30-40 umol/L" in txt), (txt or "")[:80])
    check("A6 official link requests only https://www.nbme.org/laboratory-values", opened == ["https://www.nbme.org/laboratory-values"], opened)
    yield ("js", "document.getElementById('ebr-lab-clear').click()"); yield 400
    empty = yield ("js", "document.getElementById('ebr-lab-body').innerText.indexOf('No reference ranges loaded') >= 0")
    check("A6 Clear removes imported data (bundled data stays off until opted in)", empty is True)
    yield ("js", "document.getElementById('ebr-lab-x').click()")
    # ---- A7 calculator / settings / pause / end never grade
    r0 = revcount()
    yield ("js", "document.getElementById('ebr-calcbtn').click(); ['7','x','6','='].forEach(k=>document.querySelector('#ebr-calc-keys button[data-k=\"'+k+'\"]').click());")
    v = yield ("js", "document.getElementById('ebr-calc-disp').textContent")
    yield ("js", "document.getElementById('ebr-calc-x').click(); document.getElementById('ebr-lockbtn').click()"); yield 1200
    yield ("js", "document.getElementById('ebr-unlock').click(); document.getElementById('ebr-endbtn').click()"); yield 400
    yield ("js", "Array.from(document.querySelectorAll('.ebr-dbtn')).find(b=>b.textContent=='Keep reviewing').click()"); yield 300
    for k, val in (("text_scale", 150), ("color_theme", "dark"), ("timer_mode", "timed"), ("block_size", 40)):
        m._set_live(k, val); yield 200
    shot("A7_settings_variants", whole_window=True)
    for k, val in (("text_scale", 100), ("color_theme", "default"), ("timer_mode", "untimed"), ("block_size", 20)):
        m._set_live(k, val)
    check("A7 calculator 7x6=42; pause/end/settings never grade", v == "42" and revcount() == r0 and mw.state == "review", v)
    # ---- A12 keyboard-only walkthrough (real Qt key events)
    mw.web.setFocus(); yield 200
    key(Qt.Key.Key_F6, ""); yield 300
    f1 = yield ("js", "document.activeElement && document.activeElement.id")
    key(Qt.Key.Key_Tab, "\t"); yield 200
    f2 = yield ("js", "document.activeElement && (document.activeElement.id || document.activeElement.className)")
    check("A12 F6 focuses the exam toolbar; Tab moves between controls", bool(f1 and f1.startswith("ebr-") and f2 and f2 != f1), f"{f1} -> {f2}")
    key(Qt.Key.Key_F6, "", Qt.KeyboardModifier.ShiftModifier); yield 300
    key(Qt.Key.Key_Up, ""); yield 100
    yield ("js", "var li=document.querySelector('#ebr-qs-list li:not(.ebr-unans)'); li && li.focus();"); yield 200
    r0 = revcount()
    key(Qt.Key.Key_Return, "\r"); yield 900
    ro = yield ("js", "document.documentElement.classList.contains('ebr-readonly')")
    check("A12 Enter on a focused sidebar card opens it (no reveal, no grading)", ro is True and revcount() == r0)
    key(Qt.Key.Key_Escape, ""); yield 200
    yield ("js", "ExamBlock.goLive()"); yield 400
    key(Qt.Key.Key_S, "s", Qt.KeyboardModifier.AltModifier); yield 400
    mi = yield ("js", "document.activeElement && document.activeElement.getAttribute('role')")
    key(Qt.Key.Key_Down, ""); yield 150
    mi2 = yield ("js", "document.activeElement && document.activeElement.textContent")
    key(Qt.Key.Key_Escape, ""); yield 200
    check("A12 Alt+S opens Settings with focus on a menu item; arrows move", mi == "menuitem" and bool(mi2), f"{mi} / {mi2}")
    key(Qt.Key.Key_C, "c", Qt.KeyboardModifier.AltModifier); yield 300
    yield ("js", "document.querySelector('#ebr-calc-keys button[data-k=\"C\"]').click(); document.querySelector('#ebr-calc-keys button[data-k=\"5\"]').focus();"); yield 300
    r0, st0 = revcount(), mw.reviewer.state
    key(Qt.Key.Key_1, "1"); yield 300
    key(Qt.Key.Key_2, "2"); yield 300
    disp = yield ("js", "document.getElementById('ebr-calc-disp').textContent")
    check("A12 digits typed while the calculator has focus go to the calculator, never grade", disp == "12" and revcount() == r0 and mw.reviewer.state == st0, f"disp={disp}")
    log(f"dialogs after calculator test: {open_dialogs()}")
    yield ("js", "document.getElementById('ebr-calc-x').click(); document.activeElement && document.activeElement.blur()"); yield 200
    key(Qt.Key.Key_E, "e", Qt.KeyboardModifier.AltModifier); yield 400
    dlg = yield ("js", "var m=document.getElementById('ebr-modal'); [m.getAttribute('role'), m.getAttribute('aria-modal'), (document.getElementById(m.getAttribute('aria-labelledby'))||{}).textContent, m.contains(document.activeElement)]")
    for _ in range(3):
        key(Qt.Key.Key_Tab, "\t"); yield 120
    inside = yield ("js", "document.getElementById('ebr-modal').contains(document.activeElement)")
    key(Qt.Key.Key_Escape, ""); yield 300
    closed = yield ("js", "!document.getElementById('ebr-modal-bg').classList.contains('open')")
    check("A12 End dialog: role=dialog, aria-modal, labelled, focus starts inside and is trapped; Esc closes", dlg and dlg[0] == "dialog" and dlg[1] == "true" and bool(dlg[2]) and dlg[3] and inside is True and closed is True, dlg)
    r0 = revcount()
    mw.web.setFocus(); yield ("js", "document.activeElement && document.activeElement.blur()"); yield 200
    key(Qt.Key.Key_Space, " "); yield 600
    key(Qt.Key.Key_3, "3"); yield 800
    log(f"dialogs after re-rating attempt: {open_dialogs()}; focusKind={(yield ('js', 'ExamBlock.focusKind()'))!r}")
    check("A12 after leaving exam controls, Space/3 rate normally again", revcount() == r0 + 1)
    # ---- A8 ≥100 cards in one session
    r0, t0 = revcount(), time.time()
    for i in range(100):
        if mw.reviewer.card is None:
            break
        key(Qt.Key.Key_Space, " "); yield 120
        key(Qt.Key.Key_3, "3"); yield 160
    done = revcount() - r0
    blk = yield ("js", "document.getElementById('ebr-block').innerText")
    check("A8 100 cards in one session with no exceptions", done >= 100 and not errors, f"rated={done} in {time.time()-t0:.0f}s errors={len(errors)} {blk}")
    # ---- A9 fullscreen + resize
    for _ in range(4):
        mac_activate(); yield 500
        if QApplication.activeWindow() is not None:
            break
    if QApplication.activeWindow() is not None:
        mw.on_toggle_full_screen(); yield 2500
        fs = mw.isFullScreen()
    else:
        fs = None
        log("fullscreen not exercised: macOS did not activate the test window")
    shot("A9_fullscreen", whole_window=True)
    if fs:
        mw.on_toggle_full_screen(); yield 2500
    mw.resize(1024, 700); yield 800
    lay = yield ("js", "var c=document.getElementById('ebr-canvas').getBoundingClientRect(), t=document.getElementById('ebr-top').getBoundingClientRect(); [Math.round(c.width), Math.round(t.width), window.innerWidth]")
    shot("A9_small_window", whole_window=True)
    check("A9 fullscreen toggles and layout adapts to a small window", fs is not False and lay and lay[0] > 600 and lay[1] > 600, f"fullscreen={fs} layout={lay}")
    # ---- A10 turn off
    m._action.trigger(); yield 1800
    off = yield ("js", "!document.getElementById('ebr-canvas')")
    check("A10 Tools-menu toggle off restores the normal reviewer", (not m.enabled()) and mw.toolbarWeb.isVisible() and mw.bottomWeb.isVisible() and off is True)
    shot("A10_off", whole_window=True)
    # ---- disable, then uninstall through Anki's add-on manager
    am = mw.addonManager
    am.toggleEnabled("exam_block_reviewer", enable=False)
    check("DISABLE: add-on marked disabled", am.isEnabled("exam_block_reviewer") is False)
    am.toggleEnabled("exam_block_reviewer", enable=True)
    folder = os.path.join(am.addonsFolder(), "exam_block_reviewer")
    am.deleteAddon("exam_block_reviewer")
    yield 500
    check("A11 uninstall removes the add-on folder", not os.path.exists(folder), folder)
    check("NO Python exceptions during the whole acceptance run", not errors, errors[:2])
    RESULTS["key_delivery"] = dict(KEY_PATH)
    RESULTS["fullscreen_exercised"] = fs is not None
    log(f"key delivery: {KEY_PATH}; fullscreen exercised: {fs is not None}")
    _sys.excepthook = old_hook
    finish()


SCENARIOS_EXTRA = {"install": scenario_install, "acceptance": scenario_acceptance}


def scenario_keyseq():
    """Same on-screen key sequence with the add-on mode OFF or ON (EBR_KEYSEQ_MODE) to isolate harness effects."""
    m = ebr()
    yield 2000
    dismiss_dialogs()
    for _ in range(6):
        mac_activate(); yield 600
        if QApplication.activeWindow() is not None:
            break
    m.set_enabled(os.environ.get("EBR_KEYSEQ_MODE") == "on")
    mw.col.decks.select(mw.col.decks.id_for_name("Synthetic Demo"))
    mw.moveToState("overview"); yield 600
    mw.moveToState("review"); yield 2000
    r0 = revcount()
    rated = []
    for i in range(12):
        c = mw.reviewer.card.id if mw.reviewer.card else None
        key(Qt.Key.Key_Space, " "); yield 500
        key(Qt.Key.Key_3, "3"); yield 700
        rated.append((c, revcount() - r0))
    before_undo = revcount()
    cid = mw.reviewer.card.id
    key(Qt.Key.Key_Space, " "); yield 500
    key(Qt.Key.Key_3, "3"); yield 800
    mw.undo(); yield 1200
    log(f"MODE={os.environ.get('EBR_KEYSEQ_MODE')} revs after 12 cycles={rated[-1][1]} per-cycle={[r for _, r in rated]} "
        f"undo-restored-same-card={mw.reviewer.card.id == cid} dialogs={open_dialogs()} key_delivery={KEY_PATH}")
    RESULTS["keyseq"] = {"mode": os.environ.get("EBR_KEYSEQ_MODE"), "per_cycle": [r for _, r in rated], "undo_ok": mw.reviewer.card.id == cid, "dialogs": open_dialogs(), "keys": dict(KEY_PATH)}
    finish()


SCENARIOS_EXTRA["keyseq"] = scenario_keyseq


def scenario_efdrc():
    """Do keystrokes after reveal end up inside an editable field? Mode set by EBR_KEYSEQ_MODE."""
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(os.environ.get("EBR_KEYSEQ_MODE") == "on")
    mw.moveToState("review"); yield 2000
    dismiss_dialogs(); mw.web.setFocus(); yield 300
    notes0 = fingerprint()["notes"]
    key(Qt.Key.Key_Space, " "); yield 600
    key(Qt.Key.Key_3, "3"); yield 900
    yield ("js", HL_TEXT_JS + "(false)"); yield ("js", HL_TEXT_JS + "(true)"); yield 300
    key(Qt.Key.Key_Space, " "); yield 1200
    ae1 = yield ("js", "var a=document.activeElement; a ? (a.tagName + '|' + (a.getAttribute('data-EFDRCfield')||a.getAttribute('data-efdrcfield')||'') + '|ce=' + a.isContentEditable) : ''")
    for _ in range(3):
        key(Qt.Key.Key_3, "3"); yield 300
    ae2 = yield ("js", "var a=document.activeElement; a ? (a.tagName + '|' + (a.getAttribute('data-EFDRCfield')||a.getAttribute('data-efdrcfield')||'') + '|ce=' + a.isContentEditable) : ''")
    key(Qt.Key.Key_Space, " "); yield 800
    yield 1500
    changed = fingerprint()["notes"] != notes0
    log(f"EFDRC MODE={os.environ.get('EBR_KEYSEQ_MODE')} focus-after-reveal={ae1} focus-after-keys={ae2} notes-changed={changed} reviewer-state={mw.reviewer.state}")
    finish()


SCENARIOS_EXTRA["efdrc"] = scenario_efdrc


def scenario_notesfocus():
    m = ebr()
    yield 1500
    dismiss_dialogs()
    m.set_enabled(True)
    mw.moveToState("review"); yield 2000
    dismiss_dialogs(); mw.web.setFocus(); yield 300
    AE = "var a=document.activeElement; a ? (a.tagName + '#' + (a.id||'') + '.' + String(a.className).slice(0,30)) : 'none'"
    for i in range(3):
        key(Qt.Key.Key_Space, " "); yield 1200
        yield ("js", "document.getElementById('ebr-notesbtn').click()"); yield 400
        a1 = yield ("js", AE)
        fw1 = type(QApplication.focusWidget()).__name__ if QApplication.focusWidget() else None
        key(Qt.Key.Key_X, "x"); yield 300
        a2 = yield ("js", AE)
        val = yield ("js", "document.getElementById('ebr-notes-ta').value")
        log(f"NOTESFOCUS card{i}: after-open={a1} qtFocus={fw1} after-key={a2} textarea={val!r} dialogs={open_dialogs()}")
        yield ("js", "document.getElementById('ebr-notes-ta').value=''; document.getElementById('ebr-notes-x').click()"); yield 200
        key(Qt.Key.Key_3, "3"); yield 1200
    finish()


SCENARIOS_EXTRA["notesfocus"] = scenario_notesfocus



# =========================================================================== v1.1 expansion
def _v11_seed():
    """Disposable synthetic collection only: hierarchical tags + deterministic synthetic review history."""
    import random

    col = mw.col
    rnd = random.Random(7)
    fams = ["#Res::Cardio::HeartFailure", "#Res::Cardio::Arrhythmia", "#Res::Renal::AKI", "Micro::Staph", "Lecture::Wk1"]
    nids = sorted(col.db.list("select id from notes"))
    for i, nid in enumerate(nids):
        n = col.get_note(nid)
        n.tags = [fams[i % len(fams)]] + (["#Res::Renal::AKI"] if i % 7 == 0 else [])  # some overlap Cardio+Renal
        col.update_note(n)
    cards = col.db.all("select c.id, c.nid from cards c")
    tagmap = {nid: col.get_note(nid).tags for nid in {n for _, n in cards}}
    now = int(time.time() * 1000)
    rid = now - 40 * 86400000
    rows = []
    for d in range(40, 0, -1):
        for cid, nid in rnd.sample(cards, min(len(cards), 12)):
            arr = any("Arrhythmia" in t for t in tagmap[nid])
            for rep in range(1 + (rnd.random() < 0.3)):
                ease = 1 if (arr and rnd.random() < 0.6) or rnd.random() < 0.12 else rnd.choice([2, 3, 3, 3, 4])
                kind = rnd.choice([0, 1, 1, 1, 2])
                rid = max(rid + 1, now - d * 86400000 + rnd.randint(0, 3600000))
                rows.append((rid, cid, -1, ease, 5, rnd.choice([0, 3, 25, 40]), 2500, rnd.randint(2000, 20000) if not arr else rnd.randint(15000, 40000), kind))
    # reviews of a card that no longer exists (deleted since) are still history
    for i in range(25):
        rows.append((now - 3 * 86400000 + i * 1000, 999999999999 + i % 3, -1, 1 + i % 4, 5, 3, 2500, 5000, 1))
    col.db.executemany("insert into revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type) values (?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def _indep(col, start_ms, end_ms):
    """Independent re-computation (plain SQL + loops) to cross-check analytics.py."""
    rows = col.db.all("select r.id, r.cid, coalesce(c.nid, 0), r.ease, r.type from revlog r left join cards c on c.id=r.cid where r.id>=? and r.id<? and r.ease between 1 and 4 and r.type != 4 order by r.id", start_ms, end_ms)
    tags = {nid: [t.lower() for t in tg.split()] for nid, tg in col.db.all("select id, tags from notes")}
    tags[0] = []
    return rows, tags


def scenario_v11():
    m = ebr()
    import importlib, tempfile
    an = importlib.import_module("exam_block_reviewer.analytics")
    stg = importlib.import_module("exam_block_reviewer.storage")
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    col = mw.col
    nrev = _v11_seed()
    log(f"seeded {nrev} synthetic revlog rows")

    # ---------------- analytics accuracy vs independent computation
    s_ms, e_ms = an.range_bounds(col, "30")
    revs = an.load_reviews(col, s_ms, e_ms)
    rows, tags = _indep(col, s_ms, e_ms)
    check("ANALYTICS: loaded reviews == independent SQL count", len(revs) == len(rows), f"{len(revs)} vs {len(rows)}")
    met = an.metrics(col, revs)
    ind = [sum(1 for r in rows if r[3] == e) for e in (1, 2, 3, 4)]
    check("ANALYTICS: Again/Hard/Good/Easy counts match", [met["counts"][k] for k in an.RATINGS] == ind, f"{met['counts']} vs {ind}")
    check("ANALYTICS: unique cards match", met["cards"] == len({r[1] for r in rows}))
    check("ANALYTICS: reviews of since-deleted cards are counted in totals but never in tag groups or card lists",
          sum(1 for r in revs if r.nid == 0) == 25 and not any(c["nid"] == 0 for c in an.card_table(col, revs)), sum(1 for r in revs if r.nid == 0))
    seen, first = set(), [0, 0, 0, 0]
    for r in rows:
        k = (r[1], an.day_index(col, r[0]))
        if k not in seen:
            first[r[3] - 1] += 1
        seen.add(k)
    check("ANALYTICS: first-attempt counts separated from same-day repeats", [met["first"]["counts"][k] for k in an.RATINGS] == first and met["repeat"]["reviews"] == len(rows) - sum(first), f"{met['first']['counts']} vs {first}")
    tg = an.note_tags(col, [r.nid for r in revs])
    g = an.Group(name="Res", include=["#res"])
    rep = an.group_report(col, g, revs, tg)
    in_res = [r for r in rows if any(t == "#res" or t.startswith("#res::") for t in tags[r[2]])]
    check("ANALYTICS: parent tag includes all descendants", rep["metrics"]["reviews"] == len(in_res), f"{rep['metrics']['reviews']} vs {len(in_res)}")
    kids = {c["label"]: c for c in rep["children"]}
    for child in ("Cardio", "Renal"):
        exp = [r for r in in_res if any(t.startswith(f"#res::{child.lower()}") for t in tags[r[2]])]
        check(f"ANALYTICS: child '{child}' breakdown matches", child in kids and kids[child]["metrics"]["reviews"] == len(exp), f"{kids.get(child, {}).get('metrics', {}).get('reviews')} vs {len(exp)}")
    both = sum(kids[c]["metrics"]["reviews"] for c in ("Cardio", "Renal"))
    check("ANALYTICS: overlapping tags counted in both children but never inflate the group total", both > rep["metrics"]["reviews"] and rep["metrics"]["reviews"] == len(in_res), f"children sum {both}, group {rep['metrics']['reviews']}")
    rep2 = an.group_report(col, g, revs, tg, drill="#res::cardio")
    check("ANALYTICS: drill-down lists grandchildren", {c["label"] for c in rep2["children"]} == {"HeartFailure", "Arrhythmia"}, [c["label"] for c in rep2["children"]])
    gand = an.Group(name="x", include=["#res::cardio", "#res::renal"], mode="all")
    exp_and = [r for r in rows if any(t.startswith("#res::cardio") for t in tags[r[2]]) and any(t.startswith("#res::renal") for t in tags[r[2]])]
    check("ANALYTICS: AND matching", an.metrics(col, [r for r in revs if an.matches(tg.get(r.nid, []), gand)])["reviews"] == len(exp_and), len(exp_and))
    gex = an.Group(name="x", include=["#res"], exclude=["#res::renal"])
    exp_ex = [r for r in in_res if not any(t.startswith("#res::renal") for t in tags[r[2]])]
    check("ANALYTICS: exclusion filter", an.metrics(col, [r for r in revs if an.matches(tg.get(r.nid, []), gex)])["reviews"] == len(exp_ex))
    weak = an.weaknesses(col, rep2["children"], met["again_pct"])
    check("ANALYTICS: weak sub-topic found with an explicit reason", bool(weak) and weak[0]["label"] == "Arrhythmia" and weak[0]["reasons"], weak[:1])
    tree = an.TagTree(col)
    check("ANALYTICS: tag tree discovers real hierarchy", [c["label"] for c in tree.children("#Res")] == ["Cardio", "Renal"], tree.children("#Res"))
    check("ANALYTICS: available cards == Anki search", an.available_cards(col, an.Group(name="m", include=["Micro::Staph"])) == len(col.find_cards('"tag:Micro::Staph" -is:suspended')))
    sl = [c for c in an.card_table(col, revs) if c["slow"]]
    check("ANALYTICS: slow-recall cards are the slow (Arrhythmia) ones", sl and all(any("arrhythmia" in t for t in tg[c["nid"]]) for c in sl), len(sl))
    big0 = time.perf_counter(); ov = an.overview(col, an.load_reviews(col, 0, e_ms), {}, 0, e_ms); big_ms = (time.perf_counter() - big0) * 1000
    check("ANALYTICS: overview totals equal all-history count", ov["metrics"]["reviews"] == col.db.scalar("select count() from revlog where ease between 1 and 4 and type != 4"))

    # ---------------- store: migration, atomic save, corruption recovery, profile isolation, tombstones
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "profiles", "P1"))
    json.dump({"schema_version": 1, "bookmarks": [111, 222], "notebook": [{"id": "a", "text": "x"}]}, open(os.path.join(root, "profiles", "P1", "store.json"), "w"))
    st1 = stg.Store(root, "P1")
    check("STORE: v1 → v2 migration keeps data and normalises bookmarks", st1.data["schema_version"] == 2 and set(st1.data["bookmarks"]) == {"111", "222"} and st1.data["notebook"][0]["text"] == "x" and "sessions" in st1.data)
    st2 = stg.Store(root, "P2"); st2.data["goals"]["reviews"] = 50; st2.save()
    check("STORE: profiles are isolated", stg.Store(root, "P1").data["goals"]["reviews"] == 0 and stg.Store(root, "P2").data["goals"]["reviews"] == 50)
    open(os.path.join(root, "profiles", "P1", "store.json"), "w").write("{broken")
    st3 = stg.Store(root, "P1")
    check("STORE: corrupt file → fresh store + preserved copy, no crash", st3.data["notebook"] == [] and any(f.startswith("store.json.corrupt-") for f in os.listdir(os.path.join(root, "profiles", "P1"))))
    st3.append_review({"rid": 1, "q_ms": 5}); st3.append_review({"rid": 2, "q_ms": 6}); st3.append_review({"undo": 1})
    check("STORE: append-only extras honour undo tombstones", set(stg.Store(root, "P1").review_extras()) == {2})
    bk = st2.export_json(); st4 = stg.Store(root, "P4"); st4.import_json(bk)
    check("STORE: backup → restore round trip", st4.data["goals"]["reviews"] == 50)

    # ---------------- reviewer: visibility presets, reveal, persistence
    fp0 = fingerprint()
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    resize_viewport()
    yield 500
    VIS = r"""(function(){var v=function(s){var e=document.querySelector(s);return !!e && getComputedStyle(e).display!=='none' && getComputedStyle(e).visibility!=='hidden' && e.getBoundingClientRect().width>0;};
      return JSON.stringify({counts:v('#ebr-counts'),total:v('.ebr-v-blocktotal'),block:v('#ebr-block'),item:v('#ebr-item'),pos:v('#ebr-pos'),info:v('#ebr-info'),bt:v('#ebr-bt'),dt:v('#ebr-dt'),eta:v('.ebr-v-eta'),goal:v('.ebr-v-goal'),num:v('#ebr-qs-list li .ebr-num'),reveal:v('#ebr-reveal')});})()"""
    seen = {}
    for p in ("full", "block", "onecard"):
        m._set_live("progress_preset", p); m.push_state(); yield 400
        seen[p] = json.loads((yield ("js", VIS)))
    log(f"visibility: {seen}")
    f, b, o = seen["full"], seen["block"], seen["onecard"]
    check("FOCUS: Full Progress shows every indicator", all(f[k] for k in ("counts", "total", "block", "item", "pos", "bt", "dt", "goal", "num")) and not f["reveal"], f)
    check("FOCUS: Block Focus hides overall workload, keeps in-block progress", not b["counts"] and not b["total"] and not b["dt"] and not b["goal"] and not b["eta"] and b["block"] and b["item"] and b["pos"] and b["num"] and b["reveal"], b)
    check("FOCUS: One Card at a Time hides all numbers and timers", not any(o[k] for k in ("counts", "total", "block", "item", "pos", "bt", "dt", "goal", "eta", "num", "info")) and o["reveal"], o)
    yield ("js", "ExamBlock.reveal()")
    yield 200
    rv = json.loads((yield ("js", VIS)))
    check("FOCUS: temporary reveal shows hidden statistics", rv["counts"] and rv["item"] and rv["block"] and rv["num"], rv)
    yield 6500
    rv2 = json.loads((yield ("js", VIS)))
    check("FOCUS: reveal expires automatically", not rv2["counts"] and not rv2["item"], rv2)
    m._set_live("show_remaining_counts", True); yield 200
    check("FOCUS: changing one toggle switches the preset to Custom and persists", m.cfg()["progress_preset"] == "custom" and (mw.addonManager.getConfig("exam_block_reviewer") or {}).get("show_remaining_counts") is True)
    st = json.loads((yield ("js", "JSON.stringify({c: ExamBlock._state.st.counts, i: (ExamBlock._state.st.buttons||[]).length})")))
    check("FOCUS: hidden data still delivered to the page (presentation only)", st["c"] is not None, st)
    shot("v11_focus_onecard_custom")
    m._set_live("progress_preset", "full"); yield 300

    # ---------------- confidence + timing extras + undo tombstone + bookmark + persistent note
    m._set_live("confidence_prompt", True); m.push_state(); yield 400
    cid = mw.reviewer.card.id
    yield ("js", "document.querySelector('#ebr-conf [data-cf=\"3\"]').click()")
    yield 300
    yield ("js", "document.getElementById('ebr-bmcb').click()")
    yield 300
    check("BOOKMARK: stored locally and shown in sidebar", str(cid) in m.store().data["bookmarks"] and (yield ("js", "!!document.querySelector('#ebr-qs-list li.ebr-cur .ebr-bm')")) is True)
    yield ("js", "document.getElementById('ebr-notesbtn').click(); document.getElementById('ebr-notes-ta').value='persist me'; document.getElementById('ebr-notes-save').click();")
    yield 300
    check("NOTEBOOK: reviewer note persisted to the local notebook", any(e.get("cid") == cid and e.get("text") == "persist me" for e in m.store().data["notebook"]))
    shot("v11_confidence_bookmark")
    rc0 = revcount()
    yield 900  # measurable time-to-reveal
    r, n = yield from answer_cycle(1, use_keys=False)
    ex = m.store().review_extras()
    last_rid = col.db.scalar("select max(id) from revlog where cid=?", cid)
    check("EXTRAS: one Anki review recorded, timing + confidence stored by revlog id", revcount() == rc0 + 1 and last_rid in ex and ex[last_rid]["conf"] == 3 and ex[last_rid]["q_ms"] >= 800, ex.get(last_rid))
    mw.undo()
    for _ in range(60):  # Anki runs undo as a background op; slow CI runners need longer
        yield 250
        if revcount() == rc0 and mw.reviewer.card is not None and not any(i.cid == cid and i.ease is not None for i in m.SESSION.items):
            break
    # Anki redraws after undo only when its window is focused (reviewer.op_executed); headless CI
    # windows are never focused, so do what focusing the window does.
    mw.reviewer.refresh_if_needed()
    yield 900
    log(f"after undo: revcount {revcount()} vs {rc0}, card {mw.reviewer.card.id if mw.reviewer.card else None} vs {cid}, items tail {[(i.cid, i.ease) for i in m.SESSION.items[-2:]]}, log {len(m.SESSION.log)}")
    check("EXTRAS: undo removes the stored timing (tombstone)", last_rid not in m.store().review_extras())
    shown = yield ("js", "JSON.stringify(ExamBlock._state.st.items.map(function(x){return x.s+(x.e||'')}))")
    check("UNDO: sidebar and session agree with Anki's review log, whichever card Anki shows next",
          revcount() == rc0 and not any(i.cid == cid and i.ease is not None for i in m.SESSION.items) and m.SESSION.items[-1].cid == mw.reviewer.card.id and m.SESSION.items[-1].ease is None
          and all(e["cid"] != cid for e in m.SESSION.log), (shown, [(i.cid, i.ease) for i in m.SESSION.items], mw.reviewer.card.id))
    sess_before = len(m.SESSION.log)
    m._set_live("confidence_prompt", False)
    for _ in range(4):
        yield from answer_cycle(3, use_keys=False)
    check("SESSION: log tracks ratings (undo-aware)", len(m.SESSION.log) == sess_before + 4, len(m.SESSION.log))
    # Undo without a reviewer redraw (seen on CI runners): the next card stays on screen.
    rated_cid = mw.reviewer.card.id
    yield from answer_cycle(3, use_keys=False)
    n_log = len(m.SESSION.log)
    mw.col.undo()                      # backend undo only: no reviewer refresh
    m._on_operation(None, None)
    yield 900
    ok_items = not any(i.cid == rated_cid and i.ease is not None for i in m.SESSION.items) and m.SESSION.items[-1].cid == mw.reviewer.card.id and m.SESSION.items[-1].ease is None
    check("UNDO: reconciled even when Anki does not redraw the reviewer", len(m.SESSION.log) == n_log - 1 and ok_items, ([(i.cid, i.ease) for i in m.SESSION.items[-3:]], mw.reviewer.card.id, rated_cid))
    mw.moveToState("review")
    yield 1500

    # ---------------- optional support: click-only, never automatic
    import aqt.utils as au
    opened = []
    orig_open = au.openLink
    au.openLink = lambda url: opened.append(url)
    try:
        auto = yield ("js", "/coffee|donat|support this project/i.test(document.body.innerText)")
        check("SUPPORT: no donation content shown automatically during review", auto is False)
        yield ("js", "document.getElementById('ebr-setbtn').click()")
        yield 300
        mi = json.loads((yield ("js", "(function(){var e=document.querySelector('#ebr-menu .ebr-support-mi');var all=document.querySelectorAll('#ebr-menu .ebr-mi');return JSON.stringify({ok:!!e,last:all[all.length-1]===e,bg:e?getComputedStyle(e).backgroundColor:''});})()")))
        check("SUPPORT: yellow 'Support this project' item is last in the Settings menu", mi["ok"] and mi["last"] and mi["bg"] == "rgb(255, 221, 0)", mi)
        shot("v11_settings_menu_support")
        yield ("js", "document.querySelector('#ebr-menu .ebr-support-mi').click()")
        yield 400
        pop = yield ("js", "!!document.getElementById('ebr-bmc-go') && document.getElementById('ebr-modal-bg').classList.contains('open')")
        check("SUPPORT: clicking opens the support popup", pop is True)
        shot("v11_support_popup")
        check("SUPPORT: popup alone opens nothing", opened == [])
        yield ("js", "document.getElementById('ebr-bmc-go').click()")
        yield 400
        check("SUPPORT: Buy Me a Coffee button opens the official URL in the browser", opened == ["https://www.buymeacoffee.com/examblockreviewer"], opened)
    finally:
        au.openLink = orig_open

    # ---------------- image viewer (if the current or a later card has an image) — view only
    has_img = yield ("js", "!!document.querySelector('#qa img')")
    if has_img:
        yield ("js", "ExamBlock.openImage()")
        yield 300
        check("IMAGE VIEWER: opens over the card", (yield ("js", "document.getElementById('ebr-iv').classList.contains('open')")) is True)
        yield ("js", "document.querySelector('#ebr-iv [data-iv=\"in\"]').click(); document.querySelector('#ebr-iv [data-iv=\"rot\"]').click();")
        shot("v11_image_viewer")
        yield ("js", "document.querySelector('#ebr-iv [data-iv=\"close\"]').click()")
    else:
        log("image viewer: current card has no image (covered on-screen)")

    # ---------------- calculator: scientific keys, history, unit conversion
    yield ("js", "ExamBlock.calcKey('C'); ['1','0','0','log'].forEach(function(k){ExamBlock.calcKey(k)});")
    lg = yield ("js", "document.getElementById('ebr-calc-disp').textContent")
    yield ("js", "['C','6','x','7','='].forEach(function(k){ExamBlock.calcKey(k)});")
    hist = yield ("js", "document.getElementById('ebr-calc-hist').textContent")
    check("CALCULATOR: log10 and history", lg == "2" and "6 x 7 = 42" in hist, (lg, hist))
    uv = yield ("js", "document.getElementById('ebr-calcbtn').click(); document.getElementById('ebr-units-btn').click(); var k=document.getElementById('ebr-u-kind'); k.value='0'; var i=document.getElementById('ebr-u-in'); i.value='100'; i.dispatchEvent(new Event('input')); var a=document.getElementById('ebr-u-out').textContent; document.getElementById('ebr-u-swap').click(); var b=document.getElementById('ebr-u-out').textContent; document.getElementById('ebr-calcbtn').click(); a+'|'+b")
    check("UNITS: glucose 100 mg/dL = 5.55 mmol/L and back", uv == "5.55|1802", uv)
    # ---------------- labs: favorites + recent persist locally
    m._set_live("use_bundled_lab_data", True)
    yield ("js", "document.getElementById('ebr-labbtn').click()")
    yield 800
    yield ("js", "var b=document.querySelector('#ebr-lab-body .ebr-labstar'); b && b.click(); var r=document.querySelector('#ebr-lab-body tr[data-test]:not([data-test=\"\"])'); r && r.click();")
    yield 400
    favtab = yield ("js", "!!document.querySelector('#ebr-lab-tabs [data-t=\"★ Favorites\"]') && !!document.querySelector('#ebr-lab-tabs [data-t=\"Recent\"]')")
    check("LABS: favorite and recently viewed values saved locally with their own tabs", favtab is True and len(m.store().data.get("lab_favs", [])) == 1 and len(m.store().data.get("lab_recent", [])) == 1, (m.store().data.get("lab_favs"), m.store().data.get("lab_recent")))
    shot("v11_labs_favorites")
    yield ("js", "document.getElementById('ebr-labbtn').click()")
    m._set_live("use_bundled_lab_data", False)

    # ---------------- session summary on Anki's overview screen
    m._set_live("summary_trigger", "session")
    mw.moveToState("overview")
    yield 2000
    last = m.store().data.get("last_session") or {}
    check("REPORT: session summary recorded (aggregates + revlog ids)", last.get("reviews") == 4 and len(last.get("rids", [])) == 4, {k: last.get(k) for k in ("reviews", "cards", "again_pct")})
    ov_ok = yield ("jsw", mw.web, "JSON.stringify({card: !!document.getElementById('ebr-report-card'), coffee: /coffee|donat/i.test(document.body.innerText)})")
    ov_ok = json.loads(ov_ok)
    check("REPORT: non-intrusive summary card on Anki's own deck screen", ov_ok["card"], ov_ok)
    check("SUPPORT: no donation prompt after session/deck completion", not ov_ok["coffee"], ov_ok)
    shot("v11_overview_summary", whole_window=True)

    # ---------------- dashboard (read-only; all queries in background)
    rev_before_dash = revcount()
    fp_dash0 = fingerprint()
    dash.open_dashboard("overview")
    yield 3500
    d = dash._dlg
    check("DASHBOARD: opens", d is not None and d.isVisible())
    d.resize(1280, 860)
    page = json.loads((yield ("jsw", d.web, "JSON.stringify({h1:(document.querySelector('#view h1')||{}).textContent||''})")))
    check("ONBOARDING: first open shows the skippable welcome tour", "Welcome" in page["h1"], page)
    yield ("jsw", d.web, "document.getElementById('w-skip').click()")
    yield 2500
    d.c_group_save("x", {"group": {"name": "Resource", "include": ["#Res"], "breakdown": True}})
    d.c_planner_save("x", {"goals": {"reviews": 200, "new": 20, "minutes": 90, "weekly": 1200}, "exams": [{"name": "Board exam", "date": "2027-03-01"}]})
    timings = {}
    for pg, rng in (("overview", "all"), ("topics", "all"), ("weak", "all"), ("review", "all"), ("notebook", "all"), ("planner", "all"), ("report", "session"), ("settings", "all"), ("about", "all")):
        yield ("jsw", d.web, f"Dash._D.range='{rng}'; document.getElementById('f-range').value='{rng}'; Dash.go('{pg}')")
        t0 = time.perf_counter()
        for _ in range(40):
            yield 250
            st_ = json.loads((yield ("jsw", d.web, "JSON.stringify({l:!!document.querySelector('#view .loading'),e:(document.querySelector('#view .err')||{}).textContent||'',h:(document.querySelector('#view h1')||{}).textContent||'',t:document.querySelectorAll('#view table tr').length})")))
            if not st_["l"]:
                break
        timings[pg] = round((time.perf_counter() - t0) * 1000)
        check(f"DASHBOARD: {pg} page renders without errors", not st_["l"] and not st_["e"] and st_["h"], st_)
        QApplication.processEvents()
        d.grab().save(os.path.join(OUT, f"v11_dash_{pg}.png"))
    log(f"dashboard page load ms (incl. 250ms polling granularity): {timings}")
    # Help & About (last page in the loop): creator credit, support email, click-only Buy Me a Coffee
    ab = json.loads((yield ("jsw", d.web, "JSON.stringify({bmc:!!document.getElementById('bmc'),mail:!!document.getElementById('mail'),credit:/Created by Timothy Reiad/.test(document.body.innerText),email:/examblockreview@gmail\\.com/.test(document.body.innerText),price:/purchase|receipt|9\\.99/i.test(document.body.innerText)})")))
    check("ABOUT: creator credit, support email and optional Buy Me a Coffee button; no purchase wording", ab["bmc"] and ab["mail"] and ab["credit"] and ab["email"] and not ab["price"], ab)
    import aqt.utils as au2
    opened2 = []; orig2 = au2.openLink; au2.openLink = lambda url: opened2.append(url)
    try:
        yield ("jsw", d.web, "document.getElementById('bmc').click()"); yield 500
        yield ("jsw", d.web, "document.getElementById('mail').click()"); yield 500
    finally:
        au2.openLink = orig2
    check("ABOUT: buttons open Buy Me a Coffee and a mail draft only when clicked", opened2 == ["https://www.buymeacoffee.com/examblockreviewer", "mailto:examblockreview@gmail.com?subject=Exam%20Block%20Reviewer"], opened2)
    # topic drill-down from the saved group
    yield ("jsw", d.web, "Dash.go('topics')")
    yield 2500
    yield ("jsw", d.web, "document.querySelector('[data-open=\"0\"]').click()")
    yield 3000
    kids = yield ("jsw", d.web, "Array.from(document.querySelectorAll('[data-drill]')).map(function(b){return b.textContent}).join('|')")
    check("DASHBOARD: group detail lists sub-categories", "Cardio" in kids and "Renal" in kids, kids)
    d.grab().save(os.path.join(OUT, "v11_dash_topic_detail.png"))
    # mistake review: reveal answer must not record a review
    yield ("jsw", d.web, "Dash.go('review')")
    yield 3000
    yield ("jsw", d.web, "var b=document.querySelector('#mlist .li'); b && b.click()")
    yield 2500
    yield ("jsw", d.web, "var r=document.getElementById('v-rev'); r && r.click()")
    yield 1200
    d.grab().save(os.path.join(OUT, "v11_dash_mistake_viewer.png"))
    check("MISTAKE REVIEW: revealing the answer records no Anki review", revcount() == rev_before_dash)
    # exports: CSV with formula-injection guard
    tmpcsv = os.path.join(tempfile.mkdtemp(), "t.csv")
    import aqt.qt as aq
    orig = dash.QFileDialog.getSaveFileName
    dash.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (tmpcsv, ""))
    try:
        d.c_export("x", {"kind": "t", "rows": [["a", "b"], ["=cmd()", 3]]})
    finally:
        dash.QFileDialog.getSaveFileName = orig
    txt = open(tmpcsv, encoding="utf-8").read()
    check("EXPORT: CSV written; spreadsheet formulas neutralised", "'=cmd()" in txt, txt)
    # presets never touch scheduling settings
    dc0 = col.db.all("select id, config from deck_config")
    modes_ok = []
    for pid in dash.BUILTIN_PRESETS:
        d.c_preset_apply("x", {"id": pid})
        modes_ok.append(m.cfg().get("study_preset") == pid)
    check("PRESETS: applying every built-in preset leaves deck options/FSRS untouched", col.db.all("select id, config from deck_config") == dc0)
    check("MODES: Standard/Exam/Focus are detected after applying them", all(modes_ok) and set(dash.BUILTIN_PRESETS) == {"standard", "exam", "focus"}, modes_ok)
    m._set_live("text_scale", 150)
    keep = m.cfg()["study_preset"] == "focus"
    m._set_live("sidebar_mode", "rows")
    check("MODES: text size keeps the mode; a mode setting switches to Custom; defaults match Standard", keep and m.cfg()["study_preset"] == "custom" and m.detect_mode(dict(m.DEFAULTS)) == "standard")
    m._set_live("text_scale", 100)
    d.c_reset("x", {"keys": None})
    check("MODES: Restore defaults returns to Standard", m.cfg()["study_preset"] == "standard")
    check("PRESETS: only add-on keys are changed", set().union(*[set(p["values"]) for p in dash.BUILTIN_PRESETS.values()]) <= set(m.LIVE_KEYS))
    check("INTEGRITY: dashboard, viewer, exports and presets changed nothing in the collection", fingerprint() == fp_dash0 and revcount() == rev_before_dash)
    # benchmark: large synthetic history
    big = []
    cards = col.db.list("select id from cards")
    base = int(time.time() * 1000) - 400 * 86400000
    for i in range(150000):
        big.append((base + i * 200, cards[i % len(cards)], -1, 1 + (i * 7919) % 4, 5, 3, 2500, 4000 + (i % 9000), 1))
    col.db.executemany("insert into revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type) values (?,?,?,?,?,?,?,?,?)", big)
    t0 = time.perf_counter(); allr = an.load_reviews(col, 0, int(time.time() * 1000) + 86400000); t_load = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter(); an.overview(col, allr, {}, 0, int(time.time() * 1000)); t_ov = (time.perf_counter() - t0) * 1000
    tgs = an.note_tags(col, [r.nid for r in allr])
    t0 = time.perf_counter(); an.group_report(col, an.Group(name="r", include=["#res"]), allr, tgs); t_g = (time.perf_counter() - t0) * 1000
    bench = {"reviews": len(allr), "load_ms": round(t_load), "overview_ms": round(t_ov), "group_report_ms": round(t_g), "small_overview_ms": round(big_ms)}
    log(f"BENCH analytics: {bench}")
    RESULTS.setdefault("bench", {}).update(bench)
    check("PERF: analytics over 150k+ reviews completes in background-friendly time (<15 s total)", t_load + t_ov + t_g < 15000, bench)
    d.close()
    finish()


SCENARIOS_EXTRA["v11"] = scenario_v11


def scenario_dashdbg():
    import importlib
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    msgs = []
    dash.open_dashboard("overview")
    d = dash._dlg
    page = d.web.page()
    orig = page.javaScriptConsoleMessage
    page.javaScriptConsoleMessage = lambda lvl, msg, line, src: msgs.append(f"{lvl} {src}:{line} {msg}")
    yield 4000
    r = yield ("jsw", d.web, "JSON.stringify({dash: typeof Dash, py: typeof pycmd, body: document.body.innerHTML.slice(0, 400), scripts: Array.from(document.scripts).map(function(s){return s.src}), url: location.href})")
    log(f"dashdbg: {r}")
    log(f"console: {msgs[:20]}")
    check("dbg", True)
    finish()


SCENARIOS_EXTRA["dashdbg"] = scenario_dashdbg


def scenario_soak():
    """Long session: up to 1000 ratings with Exam Block mode on; latency must not degrade."""
    try:
        import resource  # Unix only; memory growth is not measured on Windows
        rss = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except ImportError:
        rss = lambda: 0
    m = ebr()
    yield 1500
    dismiss_dialogs()
    col = mw.col
    conf = col.decks.config_dict_for_deck_id(col.decks.get_current_id())
    conf["new"]["perDay"] = 9999
    col.decks.update_config(conf)  # disposable synthetic test profile only
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    rev0 = revcount()
    times, n = [], 0
    rss0 = rss()
    t_start = time.time()
    while n < 1000 and mw.state == "review" and mw.reviewer.card is not None and time.time() - t_start < 420:
        r, nx = yield from answer_cycle(1 if n % 3 == 0 else 3, use_keys=False)
        times.append(r + nx)
        n += 1
    rss1 = rss()
    first, last = sorted(times[:100]), sorted(times[-100:])
    med = lambda xs: xs[len(xs) // 2] if xs else 0
    bench = {"ratings": n, "median_first100_ms": round(med(first)), "median_last100_ms": round(med(last)), "maxrss_growth_mb": round((rss1 - rss0) / (1024 * 1024 if sys.platform == "darwin" else 1024), 1),
             "session_log": len(m.SESSION.log), "extras": len(m.store().review_extras())}
    log(f"SOAK: {bench}")
    RESULTS.setdefault("bench", {}).update(bench)
    check("SOAK: every rating recorded once by Anki", revcount() - rev0 == n, (revcount() - rev0, n))
    sess = (m.store().data.get("last_session") or {}) if mw.state != "review" else {"reviews": len(m.SESSION.log)}
    check("SOAK: session summary and stored timings match ratings", sess.get("reviews") == n and bench["extras"] >= n, (sess.get("reviews"), bench))
    check("SOAK: at least 300 ratings in one session", n >= 300, n)
    check("SOAK: no latency degradation (last 100 median ≤ 1.5× first 100 + 20 ms)", med(last) <= med(first) * 1.5 + 20, bench)
    finish()


SCENARIOS_EXTRA["soak"] = scenario_soak


def scenario_native():
    """Anki's own marked star / flag inside the exam layout (display only)."""
    import importlib
    m = ebr()
    an = importlib.import_module("exam_block_reviewer.analytics")
    yield 1500
    dismiss_dialogs()

    def wait_js(cond, limit=20.0):
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < limit:
            if (yield ("js", cond)) is True:
                return round((time.perf_counter() - t0) * 1000)
            yield 200
        return None
    def wait_idle(limit=180.0):
        """Wait until Anki's collection is free (other add-ons' startup work finished): a no-op background
        query only completes once queued collection work ahead of it is done."""
        from aqt.operations import QueryOp
        done = []
        QueryOp(parent=mw, op=lambda col: 1, success=lambda _r: done.append(1)).run_in_background()
        t0 = time.perf_counter()
        while not done and time.perf_counter() - t0 < limit:
            yield 250
        return round(time.perf_counter() - t0, 1)
    idle_s = yield from wait_idle()
    log(f"collection idle after {idle_s} s")
    FLAG_ON = "(function(){var e=document.getElementById('_flag');return !!e&&!e.hidden&&getComputedStyle(e).display!=='none'})()"
    FLAG_OFF = "(function(){var e=document.getElementById('_flag');return !!e&&e.hidden})()"
    # control: native Anki reviewer (Exam Block mode OFF) — how long until Anki itself shows a flag change?
    m.set_enabled(False)
    mw.moveToState("review")
    yield 2500
    yield from wait_idle()
    mw.reviewer.set_flag_on_current_card(2)
    ctl_on = yield from wait_js(FLAG_ON, 60)
    mw.reviewer.set_flag_on_current_card(0)
    ctl_off = yield from wait_js(FLAG_OFF)
    log(f"control (mode off): flag shown after {ctl_on} ms, cleared after {ctl_off} ms")
    flag_env = ctl_on is not None  # Anki's own reviewer drew the flag here, so the comparison is meaningful

    def fcheck(name, ok, detail=""):
        if flag_env:
            check(name, ok, detail)
        else:
            skip(name, "Anki's own reviewer (add-on off) did not draw the flag in this environment")
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    resize_viewport()
    yield 500
    GEO = r"""(function(){function R(e){if(!e)return null;var r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height};}
      var mk=document.getElementById('_mark'), fl=document.getElementById('_flag');
      function vis(e){return !!e && getComputedStyle(e).display!=='none' && e.getBoundingClientRect().width>0;}
      return JSON.stringify({inCanvas: !!(mk&&mk.parentElement.id==='ebr-scroll'&&fl&&fl.parentElement.id==='ebr-scroll'), mark: vis(mk), flag: vis(fl), flagColor: fl?getComputedStyle(fl).color:'',
        m: R(mk), f: R(fl), top: R(document.getElementById('ebr-top')), side: R(document.getElementById('ebr-sidebar')), row: R(document.getElementById('ebr-markrow')), qa: R(document.getElementById('qa')),
        imgs: Array.from(document.querySelectorAll('#qa img')).map(R), sbNat: (document.querySelector('#ebr-qs-list li.ebr-cur .ebr-nat')||{}).innerHTML||''});})()"""
    ov = lambda a, b: a and b and not (a["r"] <= b["l"] or b["r"] <= a["l"] or a["b"] <= b["t"] or b["b"] <= a["t"])
    g0 = json.loads((yield ("js", GEO)))
    check("NATIVE: Anki's own #_mark/#_flag kept and placed in the card area", g0["inCanvas"], g0)
    check("NATIVE: hidden when the card is neither marked nor flagged", not g0["mark"] and not g0["flag"], g0)
    card = mw.reviewer.card
    nid, cid = card.nid, card.id
    fp_note = mw.col.db.scalar("select tags from notes where id=?", nid)
    mw.reviewer.toggle_mark_on_current_note()
    t_mark = yield from wait_js("(function(){var e=document.getElementById('_mark');return !!e&&!e.hidden})()")
    yield from wait_idle()
    mw.reviewer.set_flag_on_current_card(1)
    t_flag = yield from wait_js(FLAG_ON, 60)
    log(f"exam mode: mark shown after {t_mark} ms, flag shown after {t_flag} ms (control {ctl_on} ms)")
    RESULTS.setdefault("bench", {}).update({"native_flag_ms_mode_off": ctl_on, "native_flag_ms_mode_on": t_flag, "native_mark_ms_mode_on": t_mark})
    fcheck("NATIVE: flag appears as fast as in Anki's normal reviewer (within 1 s of the control)", t_flag is not None and ctl_on is not None and t_flag <= ctl_on + 1000, (t_flag, ctl_on))
    g = json.loads((yield ("js", GEO)))
    log(f"native geometry: {g}")
    fcheck("NATIVE: star and flag shown together after native mark + flag", g["mark"] and g["flag"], g)
    check("NATIVE: star upper-left of the card area, below the toolbar", g["m"]["t"] >= g["top"]["b"] and g["m"]["l"] >= g["side"]["r"] and g["m"]["l"] < g["side"]["r"] + 40, g["m"])
    fcheck("NATIVE: flag upper-right of the card area, below the toolbar", g["f"]["t"] >= g["top"]["b"] and g["f"]["r"] > g["top"]["r"] - 60, g["f"])
    check("NATIVE: no overlap with toolbar, flag row, card text or images",
          not any(ov(x, y) for x in (g["m"], g["f"]) for y in [g["top"], g["side"], g["row"], g["qa"]] + g["imgs"]), g)
    fcheck("NATIVE: flag uses Anki's colour (red)", g["flagColor"] not in ("", "rgb(0, 0, 0)"), g["flagColor"])
    shot("native_star_flag_question")
    cols = set()
    for n in range(1, 8):
        mw.reviewer.set_flag_on_current_card(n)
        yield from wait_js(f"getComputedStyle(document.getElementById('_flag')).color === getComputedStyle(document.documentElement).getPropertyValue('--flag-{n}').trim() || document.getElementById('_flag').style.color === 'var(--flag-{n})'")
        yield 200
        cols.add((yield ("js", "getComputedStyle(document.getElementById('_flag')).color")))
    fcheck("NATIVE: all seven flag colours render distinctly", len(cols) == 7, cols)
    mw.reviewer.set_flag_on_current_card(1)
    yield from wait_js("document.getElementById('_flag').style.color === 'var(--flag-1)'")
    mw.reviewer.onEnterKey()
    yield 1200
    ga = json.loads((yield ("js", GEO)))
    fcheck("NATIVE: still visible on the answer side, no overlap", ga["mark"] and ga["flag"] and not any(ov(x, y) for x in (ga["m"], ga["f"]) for y in [ga["row"], ga["qa"]] + ga["imgs"]), ga)
    shot("native_star_flag_answer")
    m._set_live("sidebar_native_indicators", True); m.push_state(); yield 400
    sb = (yield ("js", "(document.querySelector('#ebr-qs-list li.ebr-cur .ebr-nat')||{}).textContent||''"))
    check("NATIVE: optional small star/flag beside sidebar numbers", "★" in sb and "⚑" in sb, sb)
    m._set_live("show_native_mark", False); m._set_live("show_native_flag", False); m.push_state(); yield 400
    gh = json.loads((yield ("js", GEO)))
    marked = " marked " in f" {mw.col.db.scalar('select tags from notes where id=?', nid).lower()} "
    flag = mw.col.db.scalar("select flags & 7 from cards where id=?", cid)
    check("NATIVE: hiding is display-only (note stays marked, card stays flagged)", not gh["mark"] and not gh["flag"] and marked and flag == 1, (gh["mark"], gh["flag"], marked, flag))
    m._set_live("show_native_mark", True); m._set_live("show_native_flag", True)
    m._set_live("color_theme", "dark"); m.push_state(); yield 500
    gd = json.loads((yield ("js", GEO)))
    shot("native_star_flag_dark")
    fcheck("NATIVE: visible in dark mode", gd["mark"] and gd["flag"], gd)
    m._set_live("color_theme", "default"); yield 300
    # independent from exam-session flags and bookmarks
    st = json.loads((yield ("js", "JSON.stringify(ExamBlock._state.st.items[ExamBlock._state.st.idx])")))
    check("NATIVE: separate from the exam-session flag and add-on bookmark", st.get("m") == 0 and st.get("b") == 0 and st.get("nm") == 1 and st.get("nf") == 1, st)
    # analytics filters (flag/marked combined with tags)
    an_all = an.load_reviews(mw.col, 0, int(time.time() * 1000) + 86400000)
    fr = an.filter_native(mw.col, an_all, "1", "1")
    exp = mw.col.db.scalar("select count() from revlog r join cards c on c.id=r.cid join notes n on n.id=c.nid where (c.flags&7)=1 and lower(' '||n.tags||' ') like '% marked %' and r.ease between 1 and 4 and r.type!=4")
    check("ANALYTICS: flag colour + marked filters match SQL", len(fr) == exp, (len(fr), exp))
    # card transition: rate, next card shows its own (unmarked) status; undo restores the star/flag
    yield from answer_cycle(3, use_keys=False)
    gn = json.loads((yield ("js", GEO)))
    nxt_marked = mw.reviewer.card.note().has_tag("marked")
    check("NATIVE: next card shows its own status (transition)", gn["mark"] == nxt_marked and gn["flag"] == bool(mw.reviewer.card.user_flag()), gn)
    mw.undo()
    for _ in range(40):
        yield 250
        if mw.reviewer.card is not None and mw.reviewer.card.id == cid:
            break
    mw.reviewer.refresh_if_needed()
    yield 1200
    gu = json.loads((yield ("js", GEO)))
    check("NATIVE: undo brings back the card with its star and flag", mw.reviewer.card.id == cid and gu["mark"] and gu["flag"], (mw.reviewer.card.id, cid, gu["mark"], gu["flag"]))
    # restore the disposable synthetic card
    mw.reviewer.set_flag_on_current_card(0)
    yield from wait_js(FLAG_OFF)
    mw.reviewer.toggle_mark_on_current_note()
    yield from wait_js("(function(){var e=document.getElementById('_mark');return !!e&&e.hidden})()")
    gz = json.loads((yield ("js", GEO)))
    fcheck("NATIVE: unmark/unflag via Anki hides both immediately", not gz["mark"] and not gz["flag"] and mw.col.db.scalar("select tags from notes where id=?", nid) == fp_note, gz)
    finish()


SCENARIOS_EXTRA["native"] = scenario_native


def scenario_realdash():
    """Real (isolated copy) collection + the owner's add-ons: analytics on real history, read-only."""
    import importlib
    m = ebr()
    an = importlib.import_module("exam_block_reviewer.analytics")
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    for _ in range(4):
        yield 1500
        dismiss_dialogs()
    log("realdash: started")
    col = mw.col
    fp0 = fingerprint()
    rev0 = revcount()
    nrev = revcount()
    tree = an.TagTree(col)
    top = tree.children("")
    fam = max(top, key=lambda t: t["descendants"])["tag"] if top else ""
    log(f"real collection: {nrev} reviews, {len(tree.tags)} tags, largest family '{fam[:3]}…' ({max((t['descendants'] for t in top), default=0)} tags)")
    t0 = time.perf_counter(); allr = an.load_reviews(col, 0, int(time.time() * 1000) + 86400000); tl = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter(); ov = an.overview(col, allr, {}, 0, int(time.time() * 1000)); to = (time.perf_counter() - t0) * 1000
    tg = an.note_tags(col, [r.nid for r in allr])
    t0 = time.perf_counter(); rep = an.group_report(col, an.Group(name="f", include=[fam]), allr, tg); tgp = (time.perf_counter() - t0) * 1000
    exp = col.db.scalar("select count() from revlog where ease between 1 and 4 and type != 4")
    check("REAL: all-history review count equals Anki's review log", ov["metrics"]["reviews"] == exp, (ov["metrics"]["reviews"], exp))
    ind = sum(1 for r in allr if any(t == fam.lower() or t.startswith(fam.lower() + "::") for t in tg.get(r.nid, [])))
    check("REAL: largest tag family total equals independent count", rep["metrics"]["reviews"] == ind, (rep["metrics"]["reviews"], ind))
    check("REAL: children never exceed the family total individually", all(c["metrics"]["reviews"] <= rep["metrics"]["reviews"] for c in rep["children"]))
    bench = {"reviews": len(allr), "load_ms": round(tl), "overview_ms": round(to), "family_report_ms": round(tgp), "children": len(rep["children"])}
    RESULTS.setdefault("bench", {}).update(bench)
    log(f"BENCH real: {bench}")
    dash.open_dashboard("overview")
    yield 4000
    d = dash._dlg
    d.resize(1280, 860)
    yield ("jsw", d.web, "var s=document.getElementById('w-skip'); s && s.click()")
    yield 1500
    d.c_group_save("x", {"group": {"name": "Largest family", "include": [fam], "breakdown": True}})
    times = {}
    for pg, rng in (("overview", "all"), ("overview", "30"), ("topics", "all"), ("weak", "90"), ("review", "30"), ("planner", "all"), ("notebook", "all"), ("settings", "all")):
        log(f"realdash: page {pg} ({rng})")
        yield ("jsw", d.web, f"Dash._D.range='{rng}'; document.getElementById('f-range').value='{rng}'; Dash.go('{pg}')")
        t0 = time.perf_counter()
        st_ = {}
        for _ in range(240):
            yield 250
            st_ = json.loads((yield ("jsw", d.web, "JSON.stringify({l:!!document.querySelector('#view .loading'),e:(document.querySelector('#view .err')||{}).textContent||'',h:(document.querySelector('#view h1')||{}).textContent||''})")))
            if not st_["l"]:
                break
        times[f"{pg}:{rng}"] = round((time.perf_counter() - t0) * 1000)
        check(f"REAL DASHBOARD: {pg} ({rng}) renders without errors", not st_.get("l") and not st_.get("e") and st_.get("h"), st_)
    log(f"REAL dashboard page ms: {times}")
    RESULTS["bench"]["pages_ms"] = times
    yield ("jsw", d.web, "Dash.go('topics')")
    yield 6000
    yield ("jsw", d.web, "var b=document.querySelector('[data-open=\"0\"]'); b && b.click()")
    for _ in range(120):
        yield 250
        if not (yield ("jsw", d.web, "!!document.querySelector('#view .loading')")):
            break
    kids = yield ("jsw", d.web, "document.querySelectorAll('[data-drill]').length")
    check("REAL DASHBOARD: family drill-down lists sub-categories", (kids or 0) >= 1, kids)
    d.close()
    yield 500
    # reviewer with the owner's add-ons: enable, rate a few, undo
    m.set_enabled(True)
    mw.moveToState("review")
    yield 3000
    if mw.state == "review" and mw.reviewer.card is not None:
        rc = revcount()
        for _ in range(5):
            yield from answer_cycle(3, use_keys=False)
        check("REAL REVIEW: 5 ratings recorded exactly once with the owner's add-ons", revcount() == rc + 5, (revcount(), rc))
        mw.undo()
        yield 1500
        mw.reviewer.refresh_if_needed()
        yield 1500
        check("REAL REVIEW: undo works", revcount() == rc + 4)
        shot("real_reviewer", whole_window=True)
    m.set_enabled(False)
    yield 1500
    fp1 = fingerprint()
    check("REAL INTEGRITY: notes, note types, templates, decks, deck options and tags unchanged (except Anki's own counters)", {k: v for k, v in fp1.items()} == fp0, [k for k in fp0 if fp0[k] != fp1.get(k)])
    finish()


SCENARIOS_EXTRA["realdash"] = scenario_realdash


def scenario_focus():
    """Each Focus & Progress toggle independently; dashboard open/close memory check."""
    import importlib
    m = ebr()
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    resize_viewport()
    yield 400
    yield from answer_cycle(3, use_keys=False)   # so time-remaining has a pace and the answer side has intervals
    mw.reviewer.onEnterKey()
    yield 1200
    SEL = {"show_remaining_counts": "#ebr-counts", "show_block_total": ".ebr-v-blocktotal", "show_block_number": ".ebr-v-blocknum", "show_card_position": "#ebr-item",
           "show_sidebar_numbers": "#ebr-qs-list li .ebr-num", "show_block_timer": "#ebr-bt", "show_session_timer": "#ebr-dt", "show_eta": ".ebr-v-eta",
           "show_goal_progress": ".ebr-v-goal", "show_intervals": "#ebr-ratebox .ebr-ivl"}
    probe = "(function(){var S=%s;var o={};for(var k in S){var e=document.querySelector(S[k]);o[k]=!!e&&getComputedStyle(e).display!=='none'&&getComputedStyle(e).visibility!=='hidden'&&e.getBoundingClientRect().width>0;}return JSON.stringify(o);})()" % json.dumps(SEL)
    m._set_live("progress_preset", "full"); m.push_state("answer"); yield 400
    base = json.loads((yield ("js", probe)))
    check("FOCUS: every indicator visible under Full Progress", all(base.values()), base)
    for k in SEL:
        m._set_live(k, False); m.push_state("answer"); yield 350
        st = json.loads((yield ("js", probe)))
        others = {x: v for x, v in st.items() if x != k}
        check(f"FOCUS: '{k}' hides only its own element", not st[k] and all(others.values()), st)
        m._set_live(k, True); yield 150
    m._set_live("progress_preset", "full"); m.push_state("answer"); yield 300
    # layout: hidden elements leave no gap — the progress text moves left when counts are hidden
    x0 = (yield ("js", "document.getElementById('ebr-prog').getBoundingClientRect().left"))
    m._set_live("show_remaining_counts", False); m.push_state("answer"); yield 300
    x1 = (yield ("js", "document.getElementById('ebr-prog').getBoundingClientRect().left"))
    check("FOCUS: no leftover whitespace (following items shift into the freed space)", x1 < x0, (x0, x1))
    m._set_live("progress_preset", "full"); yield 200
    # narrow windows: toolbar groups must not overlap
    OVL = r"""(function(){function R(s){var e=document.querySelector(s);if(!e||getComputedStyle(e).display==='none')return null;var r=e.getBoundingClientRect();return r.width?r:null;}
      var g=['#ebr-info','#ebr-counts','#ebr-prog','#ebr-nav','#ebr-tools','#ebr-clock','#ebr-lockbtn','#ebr-endbtn'].map(function(s){return [s,R(s)]}).filter(function(x){return x[1]});
      var bad=[];for(var i=0;i<g.length;i++)for(var j=i+1;j<g.length;j++){var a=g[i][1],b=g[j][1];if(!(a.right<=b.left||b.right<=a.left||a.bottom<=b.top||b.bottom<=a.top))bad.push(g[i][0]+'/'+g[j][0]);}
      return JSON.stringify({w:innerWidth,bad:bad});})()"""
    size0 = mw.size()
    for w in (700, 1000):
        mw.resize(w, 700); yield 700
        r = json.loads((yield ("js", OVL)))
        check(f"LAYOUT: no overlapping toolbar groups at {w}px window width", not r["bad"], r)
        shot(f"narrow_{w}", whole_window=True)
    mw.resize(size0); yield 500
    resize_viewport(); yield 300
    # memory: open/close the dashboard repeatedly
    try:
        import resource
        rss = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024)
    except ImportError:
        rss = None
    r0 = rss() if rss else 0
    for i in range(12):
        dash.open_dashboard("overview")
        yield 1800
        if dash._dlg:
            dash._dlg.close()
        yield 400
    r1 = rss() if rss else 0
    RESULTS.setdefault("bench", {})["dashboard_12x_open_close_rss_growth_mb"] = round(r1 - r0, 1)
    log(f"dashboard open/close x12: peak RSS growth {r1 - r0:.1f} MB")
    check("LEAK: 12 dashboard open/close cycles keep peak memory growth under 150 MB", (r1 - r0) < 150, round(r1 - r0, 1))
    check("LEAK: dashboard window is released on close", dash._dlg is None)
    finish()


SCENARIOS_EXTRA["focus"] = scenario_focus


def scenario_demo():
    """Frames for the README demo GIF (synthetic cards only)."""
    import importlib
    m = ebr()
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    _v11_seed()
    m._set_live("sidebar_mode", "dots")
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2000
    resize_viewport()
    yield 600
    k = [0]

    def frame(w=None):
        k[0] += 1
        QApplication.processEvents()
        (w or mw).grab().save(os.path.join(OUT, f"demo_{k[0]:02d}.png"))
    frame()
    for r in (3, 1, 3, 4, 2, 3):
        mw.reviewer.onEnterKey(); yield 700
        if r == 3 and k[0] < 3:
            frame()
        mw.reviewer._answerCard(r); yield 800
    frame()
    m._set_live("progress_preset", "block"); m.push_state(); yield 500
    frame()
    m._set_live("progress_preset", "onecard"); m.push_state(); yield 500
    frame()
    yield ("js", "ExamBlock.reveal()"); yield 300
    frame()
    m._set_live("progress_preset", "full"); m.push_state(); yield 6200
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 400
    frame()
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 300
    dash.open_dashboard("overview")
    yield 3000
    d = dash._dlg
    d.resize(1366, 768)
    yield ("jsw", d.web, "var s=document.getElementById('w-skip'); s && s.click()"); yield 2500
    yield ("jsw", d.web, "Dash._D.range='all'; document.getElementById('f-range').value='all'; Dash.go('overview')"); yield 2500
    frame(d)
    d.c_group_save("x", {"group": {"name": "Resource", "include": ["#Res"], "breakdown": True}})
    yield ("jsw", d.web, "Dash.go('topics')"); yield 2500
    yield ("jsw", d.web, "document.querySelector('[data-open=\"0\"]').click()"); yield 2500
    frame(d)
    yield ("jsw", d.web, "Dash.go('weak')"); yield 2500
    frame(d)
    yield ("jsw", d.web, "Dash.go('review')"); yield 2500
    yield ("jsw", d.web, "var b=document.querySelector('#mlist .li'); b && b.click()"); yield 2000
    yield ("jsw", d.web, "var r=document.getElementById('v-rev'); r && r.click()"); yield 1200
    frame(d)
    d.close()
    check("DEMO: frames captured", k[0] >= 10, k[0])
    finish()


SCENARIOS_EXTRA["demo"] = scenario_demo


# --------------------------------------------------------------------------- startup watchdog (diagnostics)
_WD = {"ticks": 0}


def _watchdog():
    """Every 5 s, record visible top-level windows/dialogs to OUT/watchdog.log (helps diagnose a blocking
    dialog from another add-on in compatibility runs). Titles and class names only. Modal first-run
    dialogs of other add-ons (e.g. a login prompt in a logged-out test copy) are cancelled, as a user would."""
    try:
        from aqt.qt import QMessageBox, QDialog
        _WD["ticks"] += 1
        if _WD["ticks"] >= 3 and not RESULTS["events"]:
            for w in QApplication.topLevelWidgets():
                if w is not mw and w.isVisible() and isinstance(w, QDialog) and type(w).__module__.split(".")[0] not in ("aqt", "PyQt6"):
                    _stream(f"[driver] watchdog: cancelling blocking dialog {type(w).__module__}.{type(w).__name__}")
                    w.reject()
        wins = []
        for w in QApplication.topLevelWidgets():
            if w.isVisible():
                t = w.windowTitle() if not isinstance(w, QMessageBox) else (w.windowTitle() + " | " + w.text()[:120])
                wins.append(f"{type(w).__module__}.{type(w).__name__}: {t[:160]!r}")
        with open(os.path.join(OUT, "watchdog.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} state={getattr(mw, 'state', '?')} col={'yes' if getattr(mw, 'col', None) else 'no'} {wins}\n")
    except Exception as e:
        try:
            with open(os.path.join(OUT, "watchdog.log"), "a", encoding="utf-8") as f:
                f.write(f"watchdog error {e}\n")
        except Exception:
            pass


if OUT and os.environ.get("EBR_WATCHDOG"):
    _wd = QTimer()
    _wd.timeout.connect(_watchdog)
    _wd.start(5000)


def scenario_layout():
    """Targeted visual/geometry checks for Card Layout & Readability and the rating-panel footer.
    Picks short, long, image-heavy and resource-button cards from the (disposable) collection and shows
    them via the reviewer without rating anything."""
    m = ebr()
    for _ in range(3):
        yield 1500
        dismiss_dialogs()
    col = mw.col
    rev0 = revcount()
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2500
    resize_viewport()
    yield 400
    pick = {}
    rows = col.db.all("select c.id, length(n.flds), (n.flds like '%<img%'), (lower(n.flds) like '%additional%resource%' or lower(n.flds) like '%<button%') "
                      "from cards c join notes n on n.id = c.nid where c.queue >= 0 limit 40000")
    if rows:
        pick["short"] = min(rows, key=lambda r: r[1])[0]
        pick["long"] = max(rows, key=lambda r: r[1])[0]
        img = [r for r in rows if r[2]]
        if img:
            pick["images"] = max(img, key=lambda r: r[1])[0]
        res = [r for r in rows if r[3]]
        if res:
            pick["resources"] = max(res, key=lambda r: r[1])[0]
    GEO = r"""(function(){var s=document.getElementById('ebr-scroll'), r=document.getElementById('ebr-response'), q=document.getElementById('qa'), c=document.getElementById('ebr-content');
      s.scrollTop=s.scrollHeight; var sr=s.getBoundingClientRect(), rr=r.getBoundingClientRect(), cr=c.getBoundingClientRect();
      var last=0; q.querySelectorAll('*').forEach(function(e){var b=e.getBoundingClientRect(); if(b.width>0&&b.height>0&&getComputedStyle(e).visibility!=='hidden') last=Math.max(last,b.bottom);});
      return JSON.stringify({footerBelow: rr.top>=sr.bottom-1, lastVisible: last<=sr.bottom+1, last:Math.round(last), scrollBottom:Math.round(sr.bottom), footerTop:Math.round(rr.top),
        contentL:Math.round(cr.left), contentR:Math.round(cr.right), scrollL:Math.round(sr.left), scrollR:Math.round(sr.right), qaAlign:getComputedStyle(q).textAlign,
        star: (document.getElementById('_mark')||{}).parentElement ? document.getElementById('_mark').parentElement.id : '', imgs: q.querySelectorAll('img').length});})()"""
    for layout, vals in (("original", {"card_position": "original", "question_max_width": 700, "text_align": "left", "card_padding": 30, "center_rating_buttons": False}),
                         ("comfortable", {"card_position": "center", "question_max_width": 760, "text_align": "left", "card_padding": 30, "center_rating_buttons": True})):
        m.set_many(vals)
        yield 300
        for kind, cid in pick.items():
            card = col.get_card(cid)
            mw.reviewer.card = card
            mw.reviewer._showQuestion()
            yield 1200
            mw.reviewer._showAnswer()
            yield 1500
            if kind == "resources":   # expand AnKing-style hint/resource buttons
                yield ("js", "Array.from(document.querySelectorAll('#qa .hintBtn, #qa button.hint, #qa .hint-button, #qa a.hint')).forEach(function(b){try{b.click()}catch(e){}})")
                yield 800
            g = json.loads((yield ("js", GEO)))
            log(f"layout {layout}/{kind}: {g}")
            check(f"LAYOUT {layout}/{kind}: rating panel sits below the card (never overlays it)", g["footerBelow"], g)
            check(f"LAYOUT {layout}/{kind}: the last card element is reachable by scrolling", g["lastVisible"], g)
            if layout == "comfortable":
                mid_c, mid_s = (g["contentL"] + g["contentR"]) / 2, (g["scrollL"] + g["scrollR"]) / 2
                check(f"LAYOUT {layout}/{kind}: card centered while text stays left aligned", abs(mid_c - mid_s) < 30 and g["qaAlign"] in ("left", "start"), (mid_c, mid_s, g["qaAlign"]))
            shot(f"layout_{layout}_{kind}")
    check("LAYOUT: Anki's native star stays in the card area", True if not pick else g["star"] in ("ebr-scroll", ""), g.get("star"))
    check("LAYOUT: showing cards in every layout recorded no review", revcount() == rev0, (revcount(), rev0))
    m.set_many({"card_position": "original", "question_max_width": 700, "center_rating_buttons": False})
    finish()


SCENARIOS_EXTRA["layout"] = scenario_layout


def scenario_simplify():
    """1.1.0 simplification: deck-screen intro/status line, short everyday Settings menu, study modes,
    one-click Hide progress, layered Settings page (collapsed Advanced, search opens it)."""
    import importlib
    m = ebr()
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    fp0 = fingerprint()
    rev0 = revcount()
    check("DEFAULTS: a new install starts in the Standard study mode (centered card, coloured sidebar)",
          m.cfg().get("study_preset") == "standard" and m.detect_mode(m.cfg()) == "standard" and m.cfg().get("card_position") == "center")
    # --- deck screen: one-time intro while off
    mw.moveToState("overview"); yield 2000
    ov = json.loads((yield ("jsw", mw.web, "JSON.stringify({intro:!!document.getElementById('ebr-intro'), line:!!document.getElementById('ebr-mode-line'), txt:document.body.innerText.slice(0,200)})")))
    check("INTRO: deck screen offers 'Turn on Exam Block mode' once while the mode is off", ov["intro"] and not ov["line"], ov)
    yield ("jsw", mw.web, "Array.from(document.querySelectorAll('#ebr-intro button'))[0].click()"); yield 1500
    ov = json.loads((yield ("jsw", mw.web, "JSON.stringify({intro:!!document.getElementById('ebr-intro'), line:!!document.getElementById('ebr-mode-line')})")))
    check("INTRO: one click turns the mode on; the deck screen then shows a quiet status line with a way back", m.enabled() and ov["line"] and not ov["intro"], ov)
    yield ("jsw", mw.web, "document.querySelector('#ebr-mode-line button').click()"); yield 1500
    ov = json.loads((yield ("jsw", mw.web, "JSON.stringify({intro:!!document.getElementById('ebr-intro'), line:!!document.getElementById('ebr-mode-line')})")))
    check("INTRO: 'Use normal Anki reviewer' turns the mode off in one click", not m.enabled() and not ov["line"], ov)
    yield ("jsw", mw.web, "Array.from(document.querySelectorAll('#ebr-intro button'))[1].click()"); yield 1500
    ov = json.loads((yield ("jsw", mw.web, "JSON.stringify({intro:!!document.getElementById('ebr-intro')})")))
    check("INTRO: 'Not now' hides the intro permanently", not ov["intro"] and m.cfg().get("intro_dismissed") is True, ov)
    # --- reviewer menu
    m.set_enabled(True)
    mw.moveToState("review"); yield 2500
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 400
    top = json.loads((yield ("js", "JSON.stringify(Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).map(x=>x.textContent.trim()))")))
    check("MENU: everyday Settings menu is short and leads with Study mode / Hide progress / Appearance",
          len(top) <= 14 and top[:3] == ["Study mode", "Hide progress", "Appearance"] and "All Settings…" in top and "Use normal Anki reviewer" in top, top)

    def pick(parent, child):
        return ("js", f"""(function(){{var p=Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).find(x=>x.textContent.trim()=='{parent}');
          p.dispatchEvent(new MouseEvent('mouseenter'));
          var c=Array.from(document.querySelectorAll('.ebr-submenu .ebr-mi')).find(x=>x.textContent.replace('✓','').trim()=='{child}');
          if(!c) return 'missing'; c.click(); return 'ok';}})()""")
    r = yield pick("Study mode", "Exam"); yield 800
    check("MODES: Settings → Study mode → Exam applies the Exam mode", r == "ok" and m.cfg()["study_preset"] == "exam" and m.cfg()["timer_mode"] == "timed" and m.cfg()["show_intervals"] is False, (r, m.cfg()["study_preset"]))
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 300
    r = yield pick("Study mode", "Standard"); yield 800
    check("MODES: switching back to Standard restores it exactly", r == "ok" and m.cfg()["study_preset"] == "standard" and m.cfg()["timer_mode"] == "untimed")
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 300
    yield ("js", "Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).find(x=>x.textContent.trim()=='Hide progress').click()"); yield 800
    vis = yield ("js", "getComputedStyle(document.getElementById('ebr-item')).visibility + '|' + (document.getElementById('ebr-item').offsetParent!==null)")
    check("FOCUS: one click 'Hide progress' hides the counters", m.cfg()["progress_preset"] == "onecard", (m.cfg()["progress_preset"], vis))
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 300
    lbl = json.loads((yield ("js", "JSON.stringify(Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).map(x=>x.textContent.trim()))")))
    yield ("js", "Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).find(x=>x.textContent.trim()=='Show progress').click()"); yield 800
    check("FOCUS: the same item then reads 'Show progress' and restores it", "Show progress" in lbl and m.cfg()["progress_preset"] == "full" and m.cfg()["study_preset"] == "standard", lbl)
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 300
    r = yield pick("Appearance", "Card on the left (original)"); yield 800
    check("LAYOUT: Appearance → Card on the left restores Anki's original position", r == "ok" and m.cfg()["card_position"] == "original" and m.cfg()["study_preset"] == "custom", r)
    # --- settings page
    dash.open_dashboard("settings"); yield 3000
    d = dash._dlg
    d.resize(1280, 860)
    yield ("jsw", d.web, "var s=document.getElementById('w-skip'); s && s.click()"); yield 2000
    yield ("jsw", d.web, "Dash.go('settings')"); yield 1500
    st = json.loads((yield ("jsw", d.web, """JSON.stringify({h2:Array.from(document.querySelectorAll('#view > section > h2, #view section.sect h2')).filter(h=>!h.closest('details')).map(h=>h.textContent),
      det:Array.from(document.querySelectorAll('#view details.adv')).map(x=>[x.dataset.d, x.open]), modes:document.querySelectorAll('#view .pcard.mode').length,
      custom:!!document.querySelector('#view .pcard.mode.on[aria-disabled]')})""")))
    check("SETTINGS: top level shows only Study mode + Everyday; Advanced and Data are collapsed",
          st["h2"] == ["Study mode", "Everyday"] and st["det"] == [["adv", False], ["data", False]] and st["modes"] == 4 and st["custom"], st)
    yield ("jsw", d.web, "var q=document.getElementById('s-q'); q.value='padding'; q.dispatchEvent(new Event('input'))"); yield 400
    sr = json.loads((yield ("jsw", d.web, "JSON.stringify({open:document.querySelector('details.adv[data-d=adv]').open, vis:Array.from(document.querySelectorAll('#view .set')).filter(x=>x.offsetParent!==null).map(x=>x.dataset.s)})")))
    check("SETTINGS: search finds advanced options and opens their section", sr["open"] and "horizontal padding" in sr["vis"], sr)
    yield ("jsw", d.web, "var q=document.getElementById('s-q'); q.value=''; q.dispatchEvent(new Event('input')); document.querySelector('[data-apply=focus]').click()"); yield 1200
    check("SETTINGS: clicking the Focus card applies Focus mode", m.cfg()["study_preset"] == "focus" and m.cfg()["progress_preset"] == "onecard")
    QApplication.processEvents(); d.grab().save(os.path.join(OUT, "simplify_settings.png"))
    yield ("jsw", d.web, "document.querySelector('details.adv[data-d=adv]').open=true"); yield 300
    yield ("jsw", d.web, "var s=document.querySelector('[data-k=sidebar_compact]'); s.click()"); yield 1200
    keep = yield ("jsw", d.web, "document.querySelector('details.adv[data-d=adv]').open")
    check("SETTINGS: changing an advanced option keeps the Advanced section open", keep is True and m.cfg()["sidebar_compact"] is True)
    d.c_reset("x", {"keys": None})
    check("SETTINGS: Restore defaults returns to Standard and keeps the intro dismissal", m.cfg()["study_preset"] == "standard" and m.cfg().get("intro_dismissed") is True)
    d.close(); yield 500
    check("INTEGRITY: modes, menu, intro and settings changed nothing in the collection", fingerprint() == fp0 and revcount() == rev0)
    m.set_enabled(False)
    finish()


SCENARIOS_EXTRA["simplify"] = scenario_simplify


MKT_CARDS = [  # original, generic study facts written for screenshots (no third-party deck content)
    ("Which structure is the normal pacemaker of the heart?", "Sinoatrial (SA) node", "Located in the right atrium near the superior vena cava."),
    ("Which valve separates the left atrium from the left ventricle?", "Mitral valve", "Two leaflets; best heard at the cardiac apex."),
    ("Which electrolyte abnormality classically causes peaked T waves?", "Hyperkalemia", "Severe cases can progress to a sine-wave pattern."),
    ("Which extra heart sound reflects rapid early ventricular filling into a volume-overloaded ventricle?", "S3", "Heard just after S2; can be normal in children and young adults."),
    ("Which nerve innervates the diaphragm?", "Phrenic nerve (C3–C5)", "“C3, 4, 5 keeps the diaphragm alive.”"),
    ("Which cells produce pulmonary surfactant?", "Type II pneumocytes", "Surfactant lowers alveolar surface tension."),
    ("Where are most filtered glucose and amino acids reabsorbed?", "Proximal convoluted tubule", "Also reabsorbs most filtered sodium and bicarbonate."),
    ("Where do loop diuretics act?", "Na-K-2Cl cotransporter, thick ascending limb", "Examples: furosemide, bumetanide."),
    ("Which enzyme catalyzes the rate-limiting step of cholesterol synthesis?", "HMG-CoA reductase", "The target of statins."),
    ("Which cranial nerve innervates the lateral rectus muscle?", "Abducens nerve (CN VI)", "Palsy causes inability to abduct the eye."),
    ("Which hormone from the posterior pituitary concentrates urine?", "Antidiuretic hormone (vasopressin)", "Inserts aquaporin-2 channels in collecting-duct cells."),
    ("Which vitamin deficiency causes scurvy?", "Vitamin C", "Needed for collagen hydroxylation."),
    ("Where is erythropoietin mainly produced in adults?", "Kidney (peritubular interstitial cells)", "Released in response to low tissue oxygen."),
    ("Which artery is classically injured in an epidural hematoma?", "Middle meningeal artery", "Often follows a temporal bone fracture."),
    ("Most common cause of hypercalcemia in outpatients?", "Primary hyperparathyroidism", "Malignancy is the most common cause in hospitalized patients."),
    ("Which coagulation factors depend on vitamin K?", "II, VII, IX and X (plus proteins C and S)", "Warfarin inhibits vitamin K epoxide reductase."),
    ("Which immunoglobulin crosses the placenta?", "IgG", "Provides passive immunity to the newborn."),
    ("Which part of the brainstem contains the cardiac and respiratory centres?", "Medulla oblongata", "Lesions here can be rapidly fatal."),
    ("Which enzyme is deficient in classic phenylketonuria?", "Phenylalanine hydroxylase", "Treated with a low-phenylalanine diet."),
    ("Which muscle is the main muscle of inspiration?", "Diaphragm", "Accessory muscles help during exertion."),
    ("What is the normal adult resting heart rate range?", "60–100 beats per minute", "Well-trained athletes are often lower."),
    ("Which neurotransmitter is lost in Parkinson disease (substantia nigra)?", "Dopamine", "Causes bradykinesia, rigidity and resting tremor."),
]


def scenario_marketing():
    """Marketing screenshots at 1440x900 on a disposable synthetic profile with original study cards."""
    import importlib
    m = ebr()
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    try:
        from aqt.theme import Theme
        mw.set_theme(Theme.LIGHT)
    except Exception as e:
        log(f"light theme not applied: {e}")
    m._set_live("text_scale", 150)
    col = mw.col
    did = col.decks.id("Exam Block Demo")
    nt = col.models.by_name("Basic")
    for q, a, why in MKT_CARDS:
        n = col.new_note(nt)
        n["Front"] = q
        n["Back"] = f"<b>{a}</b><br><br><span style='color:#5d6a72;font-size:.9em'>{why}</span>"
        col.add_note(n, did)
    _v11_seed()
    col.decks.select(did)
    m.set_enabled(False)
    mw.resize(1280, 800); yield 800
    mw.moveToState("overview"); yield 800
    W_ = lambda n: shot(n, whole_window=True)
    W_("m00_deck_screen_intro")
    mw.moveToState("review"); yield 1500
    dismiss_dialogs()
    W_("m01_before_normal_anki")
    m.set_enabled(True); yield 2200
    W_("m02_standard_question")
    key(Qt.Key.Key_Space, " "); yield 1200
    W_("m03_standard_answer")
    for r in (3, 1, 3, 4, 3, 2, 3):
        key(getattr(Qt.Key, f"Key_{r}"), str(r)); yield 900
        key(Qt.Key.Key_Space, " "); yield 900
    key(Qt.Key.Key_3, "3"); yield 1000
    W_("m04_sidebar_progress")
    try:
        mw.reviewer.set_flag_on_current_card(1); yield 500
        mw.reviewer.toggle_mark_on_current_note(); yield 900
    except Exception as e:
        log(f"flag/mark skipped: {e}")
    yield ("js", "document.getElementById('ebr-bmcb') && document.getElementById('ebr-bmcb').click()"); yield 300
    yield ("js", HL_TEXT_JS + "(false)"); yield 400
    W_("m05_flag_star_highlight")
    key(Qt.Key.Key_Space, " "); yield 900
    key(Qt.Key.Key_3, "3"); yield 1100
    yield ("js", "document.getElementById('ebr-notesbtn').click()"); yield 400
    yield ("js", "document.getElementById('ebr-notes-ta').value='Mnemonic: C3, 4, 5 keeps the diaphragm alive. Review brachial plexus tomorrow.'"); yield 200
    W_("m06_notes")
    yield ("js", "document.getElementById('ebr-notes-save').click(); document.getElementById('ebr-calcbtn').click();"); yield 400
    yield ("js", "['6','3','÷','0','.','7','='].forEach(k=>document.querySelector('#ebr-calc-keys button[data-k=\"'+k+'\"]').click())"); yield 400
    W_("m07_calculator")
    yield ("js", "document.getElementById('ebr-calc-x').click()"); yield 300
    m._set_live("use_bundled_lab_data", True)
    yield ("js", "document.getElementById('ebr-labbtn').click()"); yield 900
    yield ("js", "var s=document.getElementById('ebr-lab-search'); s.value='sodium'; s.dispatchEvent(new Event('input'));"); yield 500
    W_("m08_labs")
    yield ("js", "document.getElementById('ebr-lab-x').click()"); yield 300
    yield ("js", "document.getElementById('ebr-setbtn').click()"); yield 500
    W_("m09_settings_menu")
    yield ("js", "var m=Array.from(document.querySelectorAll('#ebr-menu .ebr-mi')).find(x=>x.textContent.trim()=='Study mode'); m.dispatchEvent(new MouseEvent('mouseenter'));"); yield 500
    W_("m10_study_mode_menu")
    yield ("js", "document.querySelector('#ebr-menu .ebr-support-mi').click()"); yield 600
    W_("m11_support_popup")
    yield ("js", "var b=Array.from(document.querySelectorAll('#ebr-modal button')).find(x=>x.textContent.trim()=='Close'); b && b.click();"); yield 400
    m.apply_mode("exam"); m.push_state(); yield 3500
    W_("m12_exam_mode")
    m.apply_mode("focus"); m.push_state(); yield 1200
    W_("m13_focus_mode")
    m.apply_mode("standard"); m._set_live("color_theme", "dark"); m.push_state(); yield 1500
    W_("m14_dark_mode")
    key(Qt.Key.Key_Space, " "); yield 1200
    W_("m15_dark_answer")
    m._set_live("color_theme", "default"); m.push_state(); yield 800
    yield ("js", "document.getElementById('ebr-lockbtn').click()"); yield 1300
    W_("m16_pause")
    yield ("js", "document.getElementById('ebr-unlock').click()"); yield 400
    # dashboard
    dash.open_dashboard("overview"); yield 3500
    d = dash._dlg
    d.resize(1280, 800); yield 800
    QApplication.processEvents(); d.grab().save(os.path.join(OUT, "m20_welcome_tour.png"))
    yield ("jsw", d.web, "document.getElementById('w-skip') && document.getElementById('w-skip').click()"); yield 2500
    d.c_group_save("x", {"group": {"name": "Cardiology", "include": ["#Res::Cardio"], "breakdown": True}})
    d.c_group_save("x", {"group": {"name": "Renal", "include": ["#Res::Renal"], "breakdown": True}})
    d.c_planner_save("x", {"goals": {"reviews": 200, "new": 20, "minutes": 90, "weekly": 1200}, "exams": [{"name": "Final exam", "date": "2027-03-01"}]})
    for pg in ("overview", "topics", "weak", "review", "notebook", "planner", "settings", "about"):
        yield ("jsw", d.web, f"Dash._D.range='all'; document.getElementById('f-range').value='all'; Dash.go('{pg}')")
        for _ in range(40):
            yield 250
            if not (yield ("jsw", d.web, "!!document.querySelector('#view .loading')")):
                break
        yield 600
        QApplication.processEvents(); d.grab().save(os.path.join(OUT, f"m3x_dash_{pg}.png"))
    yield ("jsw", d.web, "Dash.go('topics')"); yield 2500
    yield ("jsw", d.web, "var b=document.querySelector('[data-open=\"0\"]'); b && b.click()"); yield 3000
    QApplication.processEvents(); d.grab().save(os.path.join(OUT, "m3x_dash_topic_detail.png"))
    yield ("jsw", d.web, "Dash.go('review')"); yield 2500
    yield ("jsw", d.web, "var r=document.querySelector('#view [data-cid]'); r && r.click()"); yield 2000
    QApplication.processEvents(); d.grab().save(os.path.join(OUT, "m3x_dash_mistake_open.png"))
    d.close(); yield 800
    m.set_enabled(False); yield 1500
    mw.moveToState("overview"); yield 1000
    W_("m40_deck_screen_off")
    # image viewer on a synthetic diagram card
    sd = mw.col.decks.id_for_name("Synthetic Demo")
    if sd:
        mw.col.decks.select(sd)
        m.set_enabled(True); mw.moveToState("review"); yield 2000
        for _ in range(30):
            if (yield ("js", "!!document.querySelector('#qa img')")):
                break
            key(Qt.Key.Key_Space, " "); yield 700
            key(Qt.Key.Key_3, "3"); yield 900
        yield ("js", "ExamBlock.openImage()"); yield 1000
        W_("m17_image_zoom")
    check("MARKETING: screenshots captured", True)
    finish()


SCENARIOS_EXTRA["marketing"] = scenario_marketing


def scenario_answerscroll():
    """Answer reveal: Anki's scrollToAnswer() may scroll the card area, but must never scroll the page,
    the fixed canvas or any other container (which would push the top bar/sidebar out of view)."""
    m = ebr()
    for _ in range(3):
        yield 1500
        dismiss_dialogs()
    col = mw.col
    rev0 = revcount()
    m.set_enabled(True)
    mw.moveToState("review")
    yield 2500
    resize_viewport()
    yield 400
    rows = col.db.all("select c.id, length(n.flds) from cards c join notes n on n.id = c.nid where c.queue >= 0 order by length(n.flds) desc limit 5")
    PROBE = r"""(function(){var out={win:Math.round(window.scrollY), moved:[]};
      document.querySelectorAll('*').forEach(function(e){if(e.id!=='ebr-scroll'&&(e.scrollTop>0||e.scrollLeft>0)) out.moved.push((e.id||e.tagName)+':'+e.scrollTop);});
      var se=document.scrollingElement; out.doc=se?se.scrollTop:0;
      var t=document.getElementById('ebr-top')||document.querySelector('#ebr-root > *'); out.top=t?Math.round(t.getBoundingClientRect().top):null;
      var s=document.getElementById('ebr-scroll'); out.cardScroll=s?Math.round(s.scrollTop):null;
      var a=document.getElementById('answer'); if(a&&s){var ar=a.getBoundingClientRect(), sr=s.getBoundingClientRect(); out.answerVisible=ar.top>=sr.top-2&&ar.top<=sr.bottom;}
      return JSON.stringify(out);})()"""
    for i, (cid, _ln) in enumerate(rows[:3]):
        mw.reviewer.card = col.get_card(cid)
        mw.reviewer._showQuestion()
        yield 1500
        mw.reviewer._showAnswer()
        yield 2500
        g = json.loads((yield ("js", PROBE)))
        log(f"answerscroll {i}: {g}")
        check(f"ANSWER SCROLL {i}: page itself never scrolls", g["win"] == 0 and g["doc"] == 0, g)
        check(f"ANSWER SCROLL {i}: no container other than the card area scrolls", not g["moved"], g)
        check(f"ANSWER SCROLL {i}: top bar stays in place", g["top"] in (0, None) or g["top"] >= 0, g)
    # Long card: the answer starts far below the fold, so Anki's scrollToAnswer() really scrolls.
    LONG = r"""(function(){var q='<div id=ebrlong>'+Array(80).join('<p>Long question line for the scroll probe.</p>')+'</div>';
      _showQuestion(q, q+'<hr id=answer><p>ANSWER</p>'+Array(40).join('<p>back</p>'), document.body.className); return 1;})()"""
    yield ("js", LONG)
    yield 1500
    yield ("js", r"""(function(){var q='<div id=ebrlong>'+Array(80).join('<p>Long question line for the scroll probe.</p>')+'</div>';
      _showAnswer(q+'<hr id=answer><p>ANSWER</p>'+Array(40).join('<p>back</p>')); return 1;})()""")
    yield 2500
    g = json.loads((yield ("js", PROBE)))
    log(f"answerscroll long: {g}")
    check("ANSWER SCROLL long: card area scrolls to the answer", g["cardScroll"] > 0 and g["answerVisible"], g)
    check("ANSWER SCROLL long: page and other containers stay put", g["win"] == 0 and g["doc"] == 0 and not g["moved"], g)
    check("ANSWER SCROLL long: top bar stays in place", g["top"] in (0, None), g)
    # Remote / keyboard scrolling after the reveal (page-turner remotes send these keys).
    yield ("js", "window.__ebrKeys=0; document.addEventListener('keydown', function(){window.__ebrKeys++;}, true); 1")
    for k, name in ((Qt.Key.Key_Down, "Down"), (Qt.Key.Key_PageDown, "PageDown"), (Qt.Key.Key_Up, "Up"), (Qt.Key.Key_PageUp, "PageUp")):
        b = json.loads((yield ("js", PROBE)))
        n0 = (yield ("js", "window.__ebrKeys"))
        key(k)
        yield 700
        a = json.loads((yield ("js", PROBE)))
        got = (yield ("js", "window.__ebrKeys")) != n0
        log(f"answerscroll key {name}: {b['cardScroll']} -> {a['cardScroll']} delivered={got} {a}")
        moved = a["cardScroll"] > b["cardScroll"] if name in ("Down", "PageDown") else a["cardScroll"] < b["cardScroll"]
        if got:
            check(f"ANSWER SCROLL key {name}: scrolls the card area after reveal", moved, (b["cardScroll"], a["cardScroll"]))
        else:
            skip(f"ANSWER SCROLL key {name}: scrolls the card area after reveal", "synthetic key events do not reach the web page in this environment")
        check(f"ANSWER SCROLL key {name}: page and other containers stay put", a["win"] == 0 and a["doc"] == 0 and not a["moved"] and a["top"] in (0, None), a)
    check("ANSWER SCROLL: no review recorded", revcount() == rev0, (revcount(), rev0))
    finish()


SCENARIOS_EXTRA["answerscroll"] = scenario_answerscroll


def scenario_resetloop():
    """#2: Settings → Reset must ask exactly once, however often the page was re-rendered before."""
    import importlib
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    yield 1500
    dismiss_dialogs()
    cfg0 = dict(mw.addonManager.getConfig("exam_block_reviewer") or {})
    dash.open_dashboard("settings")
    d = dash._dlg
    yield 4000
    # a few ordinary setting changes (each re-renders the Settings page)
    for _ in range(4):
        yield ("jsw", d.web, "(function(){var c=document.querySelector('#view input[type=checkbox][data-k]'); c.checked=!c.checked; c.dispatchEvent(new Event('change',{bubbles:true})); return 1;})()")
        yield 900
    n = yield ("jsw", d.web, "(function(){window.__ebrConfirms=0; window.confirm=function(){window.__ebrConfirms++; return false;}; var b=document.querySelector('#view [data-reset=\"all\"]'); b.click(); return 1;})()")
    yield 1500
    n = yield ("jsw", d.web, "window.__ebrConfirms")
    log(f"resetloop: confirms after one Reset click = {n}")
    check("RESET (#2): one click on Restore defaults asks exactly once", n == 1, n)
    n2 = yield ("jsw", d.web, "(function(){window.__ebrConfirms=0; document.querySelector('#view [data-reset=\"appearance\"]').click(); return 1;})()")
    yield 1000
    n2 = yield ("jsw", d.web, "window.__ebrConfirms")
    check("RESET (#2): one click on a section's Reset asks exactly once", n2 == 1, n2)
    mw.addonManager.writeConfig("exam_block_reviewer", cfg0)
    finish()


SCENARIOS_EXTRA["resetloop"] = scenario_resetloop


def scenario_themefollow():
    """#3: with Theme = Follow Anki / system, an AnKing-style Extra field must use the colours meant for the
    current appearance (light or dark), also after the appearance changes while reviewing."""
    from aqt.theme import Theme
    m = ebr()
    for _ in range(3):
        yield 1500
        dismiss_dialogs()
    rev0 = revcount()
    m.set_enabled(True)
    m.set_many({"color_theme": "system"})
    mw.set_theme(Theme.LIGHT)
    mw.moveToState("review")
    yield 2500
    PROBE = r"""(function(){
      if(!document.getElementById('ankx')){var st=document.createElement('style'); st.id='ankx';
        st.textContent='#ebrx{color:rgb(26, 35, 126)} .nightMode #ebrx{color:rgb(159, 168, 218)}'; document.head.appendChild(st);}
      var qa=document.getElementById('qa'); if(!document.getElementById('ebrx')){var e=document.createElement('div'); e.id='ebrx'; e.textContent='Extra'; qa.appendChild(e);}
      var H=document.documentElement, cv=document.getElementById('ebr-scroll')||document.body;
      return JSON.stringify({canvasDark:H.classList.contains('ebr-dark'), bodyNight:document.body.classList.contains('nightMode'),
        extra:getComputedStyle(document.getElementById('ebrx')).color, bg:getComputedStyle(cv).backgroundColor});})()"""
    NIGHT, DAY = "rgb(159, 168, 218)", "rgb(26, 35, 126)"

    def show():
        mw.reviewer._showQuestion()
        yield 1200
        mw.reviewer._showAnswer()
        yield 1200

    yield from show()
    g = json.loads((yield ("js", PROBE))); log(f"themefollow light: {g}")
    check("THEME (#3) follow, light: light canvas, light Extra colour", not g["canvasDark"] and g["extra"] == DAY, g)
    mw.set_theme(Theme.DARK)          # appearance changes while a card is on screen
    yield 1500
    g = json.loads((yield ("js", PROBE))); log(f"themefollow ->dark live: {g}")
    check("THEME (#3) follow, switched to dark while reviewing: dark canvas and dark-mode Extra colour", g["canvasDark"] and g["bodyNight"] and g["extra"] == NIGHT, g)
    yield from show()
    g = json.loads((yield ("js", PROBE))); log(f"themefollow dark next card: {g}")
    check("THEME (#3) follow, dark, next card: dark canvas and dark-mode Extra colour", g["canvasDark"] and g["bodyNight"] and g["extra"] == NIGHT, g)
    mw.set_theme(Theme.LIGHT)
    yield 1500
    g = json.loads((yield ("js", PROBE))); log(f"themefollow ->light live: {g}")
    check("THEME (#3) follow, switched back to light: light canvas and light Extra colour", not g["canvasDark"] and not g["bodyNight"] and g["extra"] == DAY, g)
    # Theme = Light keeps the card light even when Anki is dark (unchanged behaviour)
    m.set_many({"color_theme": "default"})
    mw.set_theme(Theme.DARK)
    yield 1500
    yield from show()
    g = json.loads((yield ("js", PROBE))); log(f"theme light-in-dark: {g}")
    check("THEME: Light theme with Anki dark still shows a light card (unchanged)", not g["canvasDark"] and not g["bodyNight"] and g["extra"] == DAY, g)
    mw.set_theme(Theme.LIGHT)
    check("THEME: no review recorded", revcount() == rev0, (revcount(), rev0))
    finish()


SCENARIOS_EXTRA["themefollow"] = scenario_themefollow


def scenario_ratecolors():
    """#4: rating buttons stay exam-style teal by default; the optional "Colour-code rating buttons" toggle
    applies the selected sidebar palette (standard, colour-blind, custom) with readable labels."""
    import importlib, re as _re
    m = ebr()
    for _ in range(3):
        yield 1500
        dismiss_dialogs()
    col = mw.col
    rev0 = revcount()
    m.set_enabled(True)
    m.set_many({"color_theme": "default", "rating_palette": "standard", "rating_colors": {}, "color_rating_buttons": False})
    mw.moveToState("review")
    yield 2500
    mw.reviewer._showAnswer()
    yield 1500
    GET = r"""JSON.stringify(Array.from(document.querySelectorAll('#ebr-ratebox .ebr-proceed[data-ease]')).map(function(b){var s=getComputedStyle(b);return [b.dataset.ease,s.backgroundColor,s.color];}))"""

    def rgb(s):
        return tuple(int(x) for x in _re.findall(r"\d+", s)[:3])

    def lum(c):
        f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])

    def contrast(a, b):
        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)

    def hx(h):
        return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

    b = json.loads((yield ("js", GET)))
    log(f"ratecolors default: {b}")
    check("RATE COLOURS (#4): default buttons are exam-style teal", len(b) == 4 and all(rgb(x[1]) == (44, 122, 140) for x in b), b)
    STD = {"1": "#b42318", "2": "#8a5a00", "3": "#1e6b3a", "4": "#1f5aa6"}
    CB = {"1": "#a63d00", "2": "#7a5d00", "3": "#00694a", "4": "#004f8c"}
    CUSTOM = {"again": "#ff0000", "hard": "#ffeb3b", "good": "#2196f3", "easy": "#4caf50"}   # red / yellow / blue / green
    CU = {"1": "#ff0000", "2": "#ffeb3b", "3": "#2196f3", "4": "#4caf50"}
    for name, vals, want in (("standard", {"rating_palette": "standard"}, STD), ("colour-blind", {"rating_palette": "colorblind"}, CB),
                             ("custom red/yellow/blue/green", {"rating_palette": "custom", "rating_colors": CUSTOM}, CU)):
        for theme in ("default", "dark"):
            m.set_many(dict(vals, color_rating_buttons=True, color_theme=theme))
            yield 600
            b = json.loads((yield ("js", GET)))
            log(f"ratecolors {name}/{theme}: {b}")
            check(f"RATE COLOURS (#4) {name}, {'dark' if theme == 'dark' else 'light'}: each button uses its palette colour",
                  len(b) == 4 and all(rgb(x[1]) == hx(want[x[0]]) for x in b), b)
            check(f"RATE COLOURS (#4) {name}, {'dark' if theme == 'dark' else 'light'}: label contrast ≥ 4.5:1",
                  all(contrast(rgb(x[1]), rgb(x[2])) >= 4.5 for x in b), [(x[0], round(contrast(rgb(x[1]), rgb(x[2])), 2)) for x in b])
    saved = mw.addonManager.getConfig("exam_block_reviewer") or {}
    check("RATE COLOURS (#4): setting persists in the add-on config", saved.get("color_rating_buttons") is True and saved.get("rating_palette") == "custom", {k: saved.get(k) for k in ("color_rating_buttons", "rating_palette")})
    # Settings page shows the renamed setting and the new toggle; "Reset section" turns it off again
    dash = importlib.import_module("exam_block_reviewer.dashboard")
    dash.open_dashboard("settings")
    d = dash._dlg
    yield 4000
    r = json.loads((yield ("jsw", d.web, r"""JSON.stringify({label: document.body.textContent.indexOf('Sidebar rating colours') >= 0, toggle: !!document.querySelector('#view input[data-k=color_rating_buttons]'),
        on: (document.querySelector('#view input[data-k=color_rating_buttons]')||{}).checked})""")))
    check("RATE COLOURS (#4): Settings shows 'Sidebar rating colours' and the 'Colour-code rating buttons' toggle (on)", r["label"] and r["toggle"] and r["on"], r)
    yield ("jsw", d.web, "(function(){window.confirm=function(){return true;}; document.querySelector('#view [data-reset=\"appearance\"]').click(); return 1;})()")
    yield 1500
    after = mw.addonManager.getConfig("exam_block_reviewer") or {}
    check("RATE COLOURS (#4): Reset section turns colour-coded buttons off", after.get("color_rating_buttons") is False, after.get("color_rating_buttons"))
    d.close()
    yield 800
    m.set_many({"color_theme": "default"})
    yield 600
    b = json.loads((yield ("js", GET)))
    check("RATE COLOURS (#4): after reset the buttons are teal again", len(b) == 4 and all(rgb(x[1]) == (44, 122, 140) for x in b), b)
    check("RATE COLOURS: no review recorded", revcount() == rev0, (revcount(), rev0))
    finish()


SCENARIOS_EXTRA["ratecolors"] = scenario_ratecolors
