# Copyright (C) 2026 Exam Block Reviewer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Study Analytics dashboard: a separate window, read-only over the collection.

All collection access runs in Anki's background query operation (QueryOp), so the reviewer is
never blocked. The only writes go to this add-on's local store (groups, notebook, planner, ...).
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
from typing import Any

from aqt import mw
from aqt.operations import QueryOp
from aqt.qt import QDialog, QFileDialog, QVBoxLayout, Qt
from aqt.utils import openLink, restoreGeom, saveGeom, tooltip
from aqt.webview import AnkiWebView

from . import analytics, main, storage

_dlg: "Dashboard | None" = None
_REMOTE_SCRIPT = re.compile(r"<script\b[^>]*\bsrc\s*=\s*[\"']?(?:https?:)?//[^>]*>\s*</script>", re.I)
ERROR_TYPES = ["Forgot the fact", "Misunderstood the mechanism", "Confused similar concepts", "Misread the question",
               "Careless mistake", "Incomplete recall", "Other"]
BUILTIN_PRESETS = main.STUDY_MODES  # Standard / Exam / Focus
PRESET_KEYS = set(main.LIVE_KEYS) - {"study_preset"}


def open_dashboard(page: str = "overview") -> None:
    global _dlg
    if mw.col is None:
        return
    if _dlg is None:
        _dlg = Dashboard(page)
    else:
        _dlg.go(page)
    _dlg.show()
    _dlg.raise_()
    _dlg.activateWindow()


class Dashboard(QDialog):
    def __init__(self, page: str) -> None:
        super().__init__(mw, Qt.WindowType.Window)
        self.setWindowTitle("Exam Block Reviewer — Study Analytics")
        self.setMinimumSize(760, 520)
        self.resize(1100, 760)
        restoreGeom(self, "ebr_dashboard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.web = AnkiWebView(self, title="ebr_dashboard")
        lay.addWidget(self.web)
        self.web.set_bridge_command(self._on_bridge, self)
        base = main.WEB_BASE
        self.web.stdHtml(f'<div id="app" data-page="{page}"></div>', css=[f"{base}/dash.css"], js=[f"{base}/dash.js"], context=self, default_css=False)

    def go(self, page: str) -> None:
        self.web.eval(f"window.Dash && Dash.go({json.dumps(page)});")

    def closeEvent(self, evt) -> None:  # noqa: N802
        global _dlg
        saveGeom(self, "ebr_dashboard")
        _dlg = None
        super().closeEvent(evt)

    # ------------------------------------------------------------------ bridge
    def _reply(self, rid: Any, data: Any) -> None:
        try:
            self.web.eval(f"Dash.reply({json.dumps(rid)}, {json.dumps(data, default=str)});")
        except RuntimeError:
            pass  # window closed meanwhile

    def _bg(self, rid: Any, fn) -> None:
        def ok(res):
            self._reply(rid, res)

        op = QueryOp(parent=self, op=fn, success=ok)
        op.failure(lambda e: self._reply(rid, {"error": str(e)}))
        op.run_in_background()

    def _on_bridge(self, msg: str) -> Any:
        if not msg.startswith("dash:"):
            return None
        _, rid, cmd, *rest = msg.split(":", 3)
        try:
            arg = json.loads(rest[0]) if rest and rest[0] else {}
        except ValueError:
            arg = {}
        handler = getattr(self, "c_" + cmd, None)
        if handler is None:
            self._reply(rid, {"error": "unknown command"})
            return None
        try:
            res = handler(rid, arg if isinstance(arg, dict) else {"v": arg})
        except Exception as e:  # pragma: no cover - surfaced in the page
            res = {"error": str(e)}
        if res is not None:
            self._reply(rid, res)
        return None

    # ------------------------------------------------------------------ helpers
    @property
    def st(self) -> storage.Store:
        return main.store()

    def _reviews(self, col, a: dict) -> tuple[list, int, int]:
        sess = (self.st.data.get("last_session") or {}).get("rids") or []
        s_ms, e_ms = analytics.range_bounds(col, str(a.get("range") or "30"), str(a.get("start") or ""), str(a.get("end") or ""), sess)
        dids = None
        if a.get("deck"):
            try:
                did = int(a["deck"])
                dids = [int(d) for d in col.decks.deck_and_child_ids(did)]
            except (TypeError, ValueError):
                dids = None
        revs = analytics.load_reviews(col, s_ms, e_ms, dids)
        revs = analytics.filter_native(col, revs, str(a.get("flag") or ""), str(a.get("marked") or ""))
        if str(a.get("range")) == "session":
            keep = set(sess)
            revs = [r for r in revs if r.rid in keep]
        return revs, s_ms, e_ms

    def _trend_src(self, col, a: dict) -> list:
        """Last 30 days with the same deck/flag/marked filters, independent of the selected range."""
        dids = None
        if a.get("deck"):
            try:
                dids = [int(d) for d in col.decks.deck_and_child_ids(int(a["deck"]))]
            except (TypeError, ValueError):
                dids = None
        return analytics.filter_native(col, analytics.trend_source(col, dids), str(a.get("flag") or ""), str(a.get("marked") or ""))

    @staticmethod
    def _deck_scope(col, g, revs: list) -> list:
        """A group may be limited to one deck (and its subdecks) for exam-specific configurations."""
        if not g.deck:
            return revs
        try:
            keep = {int(d) for d in col.decks.deck_and_child_ids(int(g.deck))}
        except (TypeError, ValueError):
            return revs
        return [r for r in revs if r.did in keep]

    @staticmethod
    def _snippet(col, cid: int) -> str:
        from anki.utils import html_to_text_line

        try:
            c = col.get_card(cid)
            txt = html_to_text_line(c.question())
        except Exception:
            return "(card no longer exists)"
        txt = re.sub(r"\[sound:[^\]]+\]", "", txt)
        return (txt[:160] + "…") if len(txt) > 160 else txt

    # ------------------------------------------------------------------ commands
    def c_init(self, rid, a):
        st = self.st
        decks = [{"id": d.id, "name": d.name} for d in mw.col.decks.all_names_and_ids(skip_empty_default=True, include_filtered=True)]
        return {"cfg": main.cfg(), "defaults": main.DEFAULTS, "vis_keys": main.VIS_KEYS, "progress_presets": main.PROGRESS_PRESETS,
                "groups": st.data.get("groups", []), "goals": st.data.get("goals", {}), "exams": st.data.get("exams", []),
                "presets": st.data.get("presets", []), "builtin_presets": BUILTIN_PRESETS, "decks": decks,
                "onboarded": bool(st.data.get("onboarded")), "error_types": ERROR_TYPES,
                "version": _version(), "profile": st.profile, "store_dir": st.dir,
                "has_session": bool((st.data.get("last_session") or {}).get("rids"))}

    def c_overview(self, rid, a):
        st = self.st

        def op(col):
            t0 = time.perf_counter()
            revs, s_ms, e_ms = self._reviews(col, a)
            res = analytics.overview(col, revs, st.review_extras(), s_ms, e_ms)
            res["ms"] = round((time.perf_counter() - t0) * 1000)
            return res
        self._bg(rid, op)

    def c_tags(self, rid, a):
        def op(col):
            tree = analytics.TagTree(col)
            if a.get("q"):
                return {"search": tree.search(str(a["q"]))}
            return {"children": tree.children(str(a.get("prefix") or ""))}
        self._bg(rid, op)

    def c_group_save(self, rid, a):
        g = analytics.Group.from_dict(a.get("group") or {})
        if not g.include:
            return {"error": "Choose at least one tag to include."}
        groups = self.st.data.setdefault("groups", [])
        i = a.get("index")
        if isinstance(i, int) and 0 <= i < len(groups):
            groups[i] = g.__dict__
        else:
            groups.append(g.__dict__)
        self.st.save()
        return {"groups": groups}

    def c_group_delete(self, rid, a):
        groups = self.st.data.setdefault("groups", [])
        i = a.get("index")
        if isinstance(i, int) and 0 <= i < len(groups):
            groups.pop(i)
            self.st.save()
        return {"groups": groups}

    def c_group_move(self, rid, a):
        groups = self.st.data.setdefault("groups", [])
        i, d = a.get("index"), a.get("dir")
        if isinstance(i, int) and d in (-1, 1) and 0 <= i < len(groups) and 0 <= i + d < len(groups):
            groups[i], groups[i + d] = groups[i + d], groups[i]
            self.st.save()
        return {"groups": groups}

    def c_topics(self, rid, a):
        """Report for one saved group (index), an ad-hoc tag, or every saved group (summary rows)."""
        st = self.st

        def op(col):
            t0 = time.perf_counter()
            revs, _, _ = self._reviews(col, a)
            tsrc = self._trend_src(col, a)
            extras = st.review_extras()
            tags = analytics.note_tags(col, [r.nid for r in revs] + [r.nid for r in tsrc])
            gl = [analytics.Group.from_dict(g) for g in st.data.get("groups", [])]
            auto = False
            if not gl:
                gl, auto = analytics.top_level_groups(col, revs, tags), True
            overall = analytics.metrics(col, revs, extras)
            if a.get("index") is not None or a.get("tag"):
                if a.get("tag"):
                    g = analytics.Group(name=str(a["tag"]), include=[str(a["tag"])])
                else:
                    g = gl[int(a["index"])]
                grevs = self._deck_scope(col, g, revs)
                rep = analytics.group_report(col, g, grevs, tags, extras, drill=a.get("drill") or None, trend_src=self._deck_scope(col, g, tsrc))
                rep["available"] = analytics.available_cards(col, g)
                rep["weak"] = analytics.weaknesses(col, rep["children"], overall["again_pct"])
                members = [r for r in grevs if analytics.matches(tags.get(r.nid, []), g)]
                if a.get("drill"):
                    members = [r for r in members if any(t == a["drill"].lower() or t.startswith(a["drill"].lower() + "::") for t in tags.get(r.nid, []))]
                cards = analytics.card_table(col, members, extras, _anki_flagged(col, {r.cid for r in members}))[:60]
                for c in cards:
                    c["text"] = self._snippet(col, c["cid"])
                rep["cards"] = cards
            else:
                rows = []
                for i, g in enumerate(gl):
                    mem = [r for r in self._deck_scope(col, g, revs) if analytics.matches(tags.get(r.nid, []), g)]
                    rows.append({"index": i, "name": g.name, "group": g.__dict__, "metrics": analytics.metrics(col, mem, extras),
                                 "trend": analytics.trend(col, [r for r in self._deck_scope(col, g, tsrc) if analytics.matches(tags.get(r.nid, []), g)])})
                rep = {"rows": rows}
            rep.update({"auto": auto, "overall": overall, "ms": round((time.perf_counter() - t0) * 1000)})
            return rep
        self._bg(rid, op)

    def c_weaknesses(self, rid, a):
        st = self.st

        def op(col):
            revs, _, _ = self._reviews(col, a)
            tsrc = self._trend_src(col, a)
            extras = st.review_extras()
            tags = analytics.note_tags(col, [r.nid for r in revs] + [r.nid for r in tsrc])
            overall = analytics.metrics(col, revs, extras)
            gl = [analytics.Group.from_dict(g) for g in st.data.get("groups", [])] or analytics.top_level_groups(col, revs, tags)
            topics, seen = [], set()
            for g in gl:
                rep = analytics.group_report(col, g, self._deck_scope(col, g, revs), tags, extras, trend_src=self._deck_scope(col, g, tsrc))
                kids = rep["children"] or [{"tag": g.include[0] if g.include else g.name, "label": g.name, "metrics": rep["metrics"], "trend": rep["trend"]}]
                for w in analytics.weaknesses(col, kids, overall["again_pct"]):
                    if w["tag"] not in seen:
                        seen.add(w["tag"])
                        topics.append(w)
            topics.sort(key=lambda w: -w["score"])
            low_exposure = []
            for g in gl:
                n = sum(1 for r in self._deck_scope(col, g, revs) if analytics.matches(tags.get(r.nid, []), g))
                avail = analytics.available_cards(col, g) if len(low_exposure) < 15 else 0
                if avail >= 20 and n < max(5, avail * 0.05):
                    low_exposure.append({"name": g.name, "reviews": n, "available": avail})
            table = analytics.card_table(col, revs, extras, _anki_flagged(col, {r.cid for r in revs}))
            def top(key, cond, n=15):
                rows = [c for c in table if cond(c)]
                rows.sort(key=key)
                rows = rows[:n]
                for c in rows:
                    c["text"] = self._snippet(col, c["cid"])
                return rows
            return {"overall_again": overall["again_pct"], "topics": topics[:25], "low_exposure": low_exposure,
                    "forgotten": top(lambda c: (-c["again"], -c["reviews"]), lambda c: c["again"] >= 2),
                    "mature_lapses": top(lambda c: -c["mature_lapses"], lambda c: c["mature_lapses"] >= 1),
                    "slow": top(lambda c: -(c["median_s"] or 0), lambda c: c["slow"] and c["reviews"] >= 2),
                    "high_conf": top(lambda c: -c["high_conf_wrong"], lambda c: c["high_conf_wrong"] >= 1),
                    "flagged": top(lambda c: -c["again"], lambda c: c["flagged"])}
        self._bg(rid, op)

    def c_mistakes(self, rid, a):
        """Filterable list for the read-only Mistake Review."""
        st = self.st
        f = a.get("filter") or {}

        def op(col):
            revs, _, _ = self._reviews(col, a)
            extras = st.review_extras()
            if f.get("tag"):
                tags = analytics.note_tags(col, [r.nid for r in revs])
                g = analytics.Group(name="t", include=[str(f["tag"])])
                revs = [r for r in revs if analytics.matches(tags.get(r.nid, []), g)]
            table = analytics.card_table(col, revs, extras, _anki_flagged(col, {r.cid for r in revs}))
            bm = st.data.get("bookmarks", {})
            notes = {e.get("cid") for e in st.data.get("notebook", []) if e.get("cid")}
            mist = st.data.get("mistakes", {})
            kind = f.get("kind") or "again"
            cond = {
                "again": lambda c: c["again"] >= 1, "hard": lambda c: c["hard"] >= 1, "flagged": lambda c: c["flagged"],
                "bookmarked": lambda c: str(c["cid"]) in bm, "slow": lambda c: c["slow"], "notes": lambda c: c["cid"] in notes,
                "lapses": lambda c: c["lapses"] >= 2, "high_conf": lambda c: c["high_conf_wrong"] >= 1,
                "classified": lambda c: str(c["cid"]) in mist,
            }.get(kind, lambda c: True)
            rows = [c for c in table if cond(c)]
            if kind == "bookmarked":  # bookmarks may have no reviews in range
                have = {c["cid"] for c in rows}
                for k in bm:
                    if int(k) not in have:
                        rows.append({"cid": int(k), "reviews": 0, "again": 0, "hard": 0, "good": 0, "easy": 0, "lapses": 0,
                                     "median_s": None, "slow": False, "flagged": False, "high_conf_wrong": 0, "last_ease": 0})
            total = len(rows)
            rows = rows[:200]
            for c in rows:
                c["text"] = self._snippet(col, c["cid"])
                c["mistake"] = mist.get(str(c["cid"]))
                c["bookmarked"] = str(c["cid"]) in bm
            return {"rows": rows, "total": total}
        self._bg(rid, op)

    def c_card(self, rid, a):
        """Rendered question/answer for read-only viewing. Never touches the scheduler."""
        cid = int(a.get("cid") or 0)

        def op(col):
            from aqt.theme import theme_manager

            c = col.get_card(cid)
            q = _REMOTE_SCRIPT.sub("", mw.prepare_card_text_for_display(c.question()))
            ans = _REMOTE_SCRIPT.sub("", mw.prepare_card_text_for_display(c.answer()))
            n = c.note()
            st = self.st
            return {"cid": cid, "nid": c.nid, "q": q, "a": ans, "bodyclass": theme_manager.body_classes_for_card_ord(c.ord),
                    "tags": n.tags, "deck": col.decks.name(c.current_deck_id()),
                    "mistake": st.data.get("mistakes", {}).get(str(cid)),
                    "bookmarked": str(cid) in st.data.get("bookmarks", {}),
                    "note": next((e.get("text") for e in st.data.get("notebook", []) if e.get("cid") == cid and e.get("kind") == "card"), "")}
        self._bg(rid, op)

    def c_mistake_save(self, rid, a):
        cid = str(int(a.get("cid") or 0))
        mist = self.st.data.setdefault("mistakes", {})
        typ = str(a.get("type") or "")
        why = str(a.get("why") or "")[:5000]
        if not typ and not why.strip():
            mist.pop(cid, None)
        else:
            mist[cid] = {"type": typ if typ in ERROR_TYPES else "Other", "why": why, "t": int(time.time()),
                         "teach": str(a.get("teach") or "")[:5000]}
        self.st.save()
        return {"ok": True}

    def c_bookmark(self, rid, a):
        cid = int(a.get("cid") or 0)
        bm = self.st.data.setdefault("bookmarks", {})
        if a.get("on"):
            bm[str(cid)] = {"t": int(time.time()), "nid": int(a.get("nid") or 0)}
        else:
            bm.pop(str(cid), None)
        self.st.save()
        return {"ok": True}

    def c_browse(self, rid, a):
        """Open Anki's Browser on given cards or on cards sharing a tag (read-only navigation)."""
        from aqt import dialogs

        if a.get("cids"):
            q = "cid:" + ",".join(str(int(c)) for c in a["cids"][:500])
        elif a.get("tag"):
            q = '"tag:' + str(a["tag"]).replace('"', '') + '"'
        else:
            return {"ok": False}
        b = dialogs.open("Browser", mw)
        b.search_for(q)
        return {"ok": True}

    # notebook ---------------------------------------------------------
    def c_notebook(self, rid, a):
        return {"entries": self.st.data.get("notebook", []), "scratch": self.st.data.get("scratchpad", "")}

    def c_note_save(self, rid, a):
        nb = self.st.data.setdefault("notebook", [])
        e = a.get("entry") or {}
        now = int(time.time())
        eid = str(e.get("id") or f"n{now}{len(nb)}")
        cur = next((x for x in nb if x.get("id") == eid), None)
        clean = {"id": eid, "kind": e.get("kind") if e.get("kind") in ("card", "topic", "free") else "free",
                 "title": str(e.get("title") or "")[:300], "text": str(e.get("text") or "")[:50000],
                 "folder": str(e.get("folder") or "General")[:100], "tag": str(e.get("tag") or "")[:300],
                 "bookmark": bool(e.get("bookmark")), "updated": now}
        if e.get("cid"):
            clean["cid"] = int(e["cid"])
        if cur is None:
            clean["created"] = now
            nb.append(clean)
        else:
            cur.update(clean)
        self.st.save()
        return {"entries": nb}

    def c_note_delete(self, rid, a):
        nb = self.st.data.setdefault("notebook", [])
        self.st.data["notebook"] = [x for x in nb if x.get("id") != a.get("id")]
        self.st.save()
        return {"entries": self.st.data["notebook"]}

    # planner ----------------------------------------------------------
    def c_planner(self, rid, a):
        st = self.st

        def op(col):
            fc = analytics.forecast(col, 60)
            cutoff = col.sched.day_cutoff * 1000
            today0 = cutoff - 86400000
            today_rev = col.db.scalar("select count() from revlog where id >= ? and ease between 1 and 4 and type != 4", today0) or 0
            today_new = col.db.scalar("select count() from revlog where id >= ? and type = 0 and lastIvl = 0 and ease between 1 and 4", today0) or 0
            today_ms = col.db.scalar("select sum(time) from revlog where id >= ? and type != 4", today0) or 0
            week_rev = col.db.scalar("select count() from revlog where id >= ? and ease between 1 and 4 and type != 4", today0 - 6 * 86400000) or 0
            recent = sorted(t for (t,) in col.db.execute("select time from revlog where ease between 1 and 4 and type != 4 order by id desc limit 300") if t > 0)
            per = recent[len(recent) // 2] / 1000 if recent else 8.0
            days = analytics.history_days(col)
            try:
                tree = col.sched.deck_due_tree()
                due_now = sum(ch.new_count + ch.learn_count + ch.review_count for ch in tree.children)
            except Exception:
                due_now = 0
            return {"forecast": fc, "sec_per_card": round(per, 1), "today": {"reviews": today_rev, "new": today_new, "minutes": round(today_ms / 60000, 1)},
                    "week_reviews": week_rev, "streak": analytics.study_streak(col, days), "due_now": due_now,
                    "goals": st.data.get("goals", {}), "exams": st.data.get("exams", [])}
        self._bg(rid, op)

    def c_planner_save(self, rid, a):
        st = self.st
        g = a.get("goals")
        if isinstance(g, dict):
            st.data["goals"] = {k: max(0, min(100000, int(g.get(k) or 0))) for k in ("reviews", "new", "minutes", "weekly")}
        ex = a.get("exams")
        if isinstance(ex, list):
            out = []
            for e in ex[:20]:
                if isinstance(e, dict) and re.match(r"^\d{4}-\d{2}-\d{2}$", str(e.get("date") or "")):
                    out.append({"name": str(e.get("name") or "Exam")[:80], "date": e["date"]})
            st.data["exams"] = out
        st.save()
        main.push_state()
        return {"ok": True}

    # settings & presets -----------------------------------------------
    def c_set(self, rid, a):
        main.set_many(a.get("values") or {})
        return {"cfg": main.cfg()}

    def c_set_links(self, rid, a):
        main._set_live("reference_links", a.get("links") or [])
        return {"cfg": main.cfg()}

    def c_reset(self, rid, a):
        sect = a.get("keys")
        keys = [k for k in (sect or main.LIVE_KEYS) if k in main.LIVE_KEYS and k in main.DEFAULTS]
        c = dict(main.cfg())
        for k in keys:
            c[k] = json.loads(json.dumps(main.DEFAULTS[k]))
        c["study_preset"] = main.detect_mode(c)
        main.save_cfg(c)
        main.push_state()
        return {"cfg": main.cfg()}

    def c_preset_apply(self, rid, a):
        pid = str(a.get("id") or "")
        p = BUILTIN_PRESETS.get(pid) or next((x for x in self.st.data.get("presets", []) if x.get("id") == pid), None)
        if not p:
            return {"error": "Preset not found"}
        main.set_many({k: v for k, v in (p.get("values") or {}).items() if k in PRESET_KEYS})
        main._set_live("study_preset", pid if pid not in BUILTIN_PRESETS else main.detect_mode(main.cfg()))
        return {"cfg": main.cfg()}

    def c_preset_save(self, rid, a):
        pl = self.st.data.setdefault("presets", [])
        p = a.get("preset") or {}
        pid = str(p.get("id") or f"u{int(time.time() * 1000)}")
        vals = p.get("values") if isinstance(p.get("values"), dict) else {k: main.cfg().get(k) for k in PRESET_KEYS}
        clean = {"id": pid, "name": str(p.get("name") or "My preset")[:60], "desc": str(p.get("desc") or "")[:200],
                 "values": {k: v for k, v in vals.items() if k in PRESET_KEYS}}
        cur = next((x for x in pl if x.get("id") == pid), None)
        if cur is None:
            pl.append(clean)
        else:
            cur.update(clean)
        self.st.save()
        return {"presets": pl}

    def c_preset_delete(self, rid, a):
        self.st.data["presets"] = [x for x in self.st.data.get("presets", []) if x.get("id") != a.get("id")]
        self.st.save()
        return {"presets": self.st.data["presets"]}

    def c_onboarded(self, rid, a):
        self.st.data["onboarded"] = True
        self.st.save()
        return {"ok": True}

    def c_link(self, rid, a):
        main._open_allowed_link(str(a.get("which") or ""))
        return {"ok": True}

    def c_report(self, rid, a):
        st = self.st
        last = dict(st.data.get("last_session") or {})

        def op(col):
            last["difficult_cards"] = [{"cid": c, "text": self._snippet(col, c)} for c in last.get("difficult", [])[:20]]
            return last
        self._bg(rid, op)

    # data management --------------------------------------------------
    def _save_file(self, title: str, name: str, filt: str, text: str) -> dict:
        path, _ = QFileDialog.getSaveFileName(self, title, name, filt)
        if not path:
            return {"ok": False}
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        tooltip(f"Saved {path}", period=2500)
        return {"ok": True, "path": path}

    def c_export(self, rid, a):
        kind = str(a.get("kind") or "")
        rows = a.get("rows")
        if kind == "backup":
            return self._save_file("Back up Exam Block Reviewer data", f"exam_block_reviewer_backup_{time.strftime('%Y%m%d')}.json",
                                   "JSON (*.json)", self.st.export_json())
        if kind == "settings":
            return self._save_file("Export settings", "exam_block_reviewer_settings.json", "JSON (*.json)",
                                   json.dumps({k: main.cfg().get(k) for k in main.DEFAULTS if k != "enabled"}, indent=1))
        if kind == "notes_md":
            out = []
            for e in self.st.data.get("notebook", []):
                out.append(f"## {e.get('title') or e.get('folder') or 'Note'}\n\n" + (f"*Card {e['cid']}*\n\n" if e.get("cid") else "") +
                           f"{e.get('text', '')}\n\n_Updated {time.strftime('%Y-%m-%d', time.localtime(e.get('updated', 0)))}_\n")
            return self._save_file("Export notes", "notes.md", "Markdown (*.md)", "\n".join(out))
        if kind == "preset" and isinstance(a.get("preset"), dict):
            return self._save_file("Export preset", "preset.json", "JSON (*.json)", json.dumps(a["preset"], indent=1))
        if isinstance(rows, list) and rows and isinstance(rows[0], list):
            buf = io.StringIO()
            w = csv.writer(buf)
            for r in rows[:100000]:
                w.writerow([("'" + str(x)) if str(x)[:1] in "=+-@" else x for x in r])  # no spreadsheet formula injection
            return self._save_file("Export CSV", f"{kind or 'export'}.csv", "CSV (*.csv)", buf.getvalue())
        return {"ok": False}

    def c_import(self, rid, a):
        kind = str(a.get("kind") or "")
        path, _ = QFileDialog.getOpenFileName(self, "Import", "", "JSON (*.json)")
        if not path:
            return {"ok": False}
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            if kind == "backup":
                self.st.import_json(text)
            elif kind == "settings":
                data = json.loads(text)
                main.set_many({k: v for k, v in data.items() if k in main.LIVE_KEYS} if isinstance(data, dict) else {})
            elif kind == "preset":
                p = json.loads(text)
                p["id"] = f"u{int(time.time() * 1000)}"
                return self.c_preset_save(rid, {"preset": p})
        except (OSError, ValueError, AttributeError) as e:
            return {"error": f"Could not import: {e}"}
        return {"ok": True}

    def c_clear(self, rid, a):
        sect = str(a.get("section") or "")
        if sect == "all":
            self.st.delete_all()
        elif sect in ("reviews", "sessions", "notebook", "bookmarks", "mistakes", "groups", "presets", "exams"):
            self.st.clear(sect)
            if sect == "sessions":
                self.st.clear("last_session")
        return {"ok": True}


def _anki_flagged(col, cids: set[int]) -> set[int]:
    out: set[int] = set()
    ids = list(cids)
    for i in range(0, len(ids), 900):
        ch = ids[i:i + 900]
        out |= {c for (c,) in col.db.execute(f"select id from cards where flags & 7 != 0 and id in ({','.join('?' * len(ch))})", *ch)}
    return out


def _version() -> str:
    try:
        meta = mw.addonManager.addon_meta(main.ADDON_FOLDER)
        return str(getattr(meta, "human_version", "") or "")
    except Exception:
        return ""
