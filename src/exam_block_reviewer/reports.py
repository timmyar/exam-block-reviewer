# Copyright (C) 2026 Exam Block Reviewer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Session summaries (read-only over Anki's review log + this add-on's local extras)."""

from __future__ import annotations

import html
import statistics
import time

from . import analytics


def _median(xs: list[int]) -> int | None:
    xs = [x for x in xs if x is not None]
    return int(statistics.median(xs)) if xs else None


def session_summary(col, s, store) -> dict:
    log = list(s.log)
    rids = [e["rid"] for e in log if e.get("rid")]
    reviews = []
    for i in range(0, len(rids), 900):
        chunk = rids[i:i + 900]
        q = ("select r.id, r.cid, c.nid, (case when c.odid != 0 then c.odid else c.did end), r.ease, r.time, r.type, r.lastIvl "
             f"from revlog r join cards c on c.id = r.cid where r.id in ({','.join('?' * len(chunk))}) order by r.id")
        reviews += [analytics.Review(*r) for r in col.db.all(q, *chunk)]
    extras = store.review_extras()
    m = analytics.metrics(col, reviews, extras)
    active_ms = int((time.monotonic() - s.started - s.paused_total - s._paused_now()) * 1000)
    q_med, a_med = _median([e.get("q_ms") for e in log]), _median([e.get("a_ms") for e in log])
    # difficult in this session: Again more than once, or Again after a "high confidence" answer
    by: dict[int, list] = {}
    for e in log:
        by.setdefault(e["cid"], []).append(e)
    difficult = [cid for cid, es in by.items() if sum(1 for e in es if e["ease"] == 1) >= 2 or any(e["ease"] == 1 and e.get("conf") == 3 for e in es)]
    notes = {e.get("cid") for e in store.data.get("notebook", []) if e.get("kind") == "card"}
    try:
        deck = col.decks.name(s.deck_id) if s.deck_id else ""
    except Exception:
        deck = ""
    groups = []
    if store.data.get("groups"):
        tags = analytics.note_tags(col, [r.nid for r in reviews])
        for gd in store.data["groups"]:
            g = analytics.Group.from_dict(gd)
            mem = [r for r in reviews if analytics.matches(tags.get(r.nid, []), g)]
            if mem:
                gm = analytics.metrics(col, mem, extras)
                groups.append({"name": g.name, "reviews": gm["reviews"], "counts": gm["counts"], "again_pct": gm["again_pct"]})
    prev = [x for x in store.data.get("sessions", []) if x.get("did") == s.deck_id and x.get("reviews", 0) >= 10][-5:]
    comparison = None
    if prev:
        comparison = {"sessions": len(prev),
                      "again_pct": round(statistics.mean(x["again_pct"] or 0 for x in prev), 1),
                      "per_card_s": round(statistics.mean(x.get("per_card_s") or 0 for x in prev), 1)}
    goal = int((store.data.get("goals") or {}).get("reviews") or 0)
    return {
        "t": int(time.time()), "did": s.deck_id, "deck": deck,
        "reviews": m["reviews"], "cards": m["cards"], "counts": m["counts"], "pct": m["pct"],
        "again_pct": m["again_pct"], "good_easy_pct": m["good_easy_pct"],
        "first_again_pct": m["first"]["again_pct"],
        "active_min": round(active_ms / 60000, 1),
        "per_card_s": round(active_ms / 1000 / m["reviews"], 1) if m["reviews"] else None,
        "q_median_s": round(q_med / 1000, 1) if q_med is not None else None,
        "a_median_s": round(a_med / 1000, 1) if a_med is not None else None,
        "anki_time_min": round(m["time_total_s"] / 60, 1),
        "flagged": sum(1 for e in log if e.get("marked")),
        "notes": len({e["cid"] for e in log} & notes),
        "difficult": difficult[:30],
        "groups": groups,
        "comparison": comparison,
        "today": (s.today_base or 0) + s.session_done, "goal": goal,
        "rids": rids,
    }


def overview_card_html(r: dict, cfg: dict) -> str:
    c = r.get("counts") or {}
    tot = max(1, r.get("reviews") or 0)
    seg = "".join(f'<span style="flex:{c.get(k, 0)};background:{col}" title="{k.title()} {c.get(k, 0)}"></span>'
                  for k, col in (("again", "#b42318"), ("hard", "#8a5a00"), ("good", "#1e6b3a"), ("easy", "#1f5aa6")) if c.get(k))
    goal = f" · today {r.get('today')}/{r.get('goal')}" if r.get("goal") else ""
    cmp_ = ""
    if r.get("comparison"):
        cp = r["comparison"]
        cmp_ = f"<div style='opacity:.8;font-size:12px'>Previous {cp['sessions']} sessions on this deck: Again {cp['again_pct']}% · {cp['per_card_s']} s per review</div>"
    stat = lambda k, v: f"<div><div style='font-size:18px;font-weight:600'>{html.escape(str(v))}</div><div style='font-size:11px;opacity:.75'>{k}</div></div>"
    return f"""
<div id="ebr-report-card" role="region" aria-label="Session summary" style="max-width:520px;margin:18px auto;padding:14px 16px;border:1px solid rgba(128,128,128,.35);border-radius:10px;text-align:left;font-size:13px">
 <div style="display:flex;justify-content:space-between;align-items:center"><b>Session summary</b><span style="opacity:.7;font-size:12px">Exam Block Reviewer</span></div>
 <div style="display:flex;gap:22px;margin:10px 0">{stat("reviews", r.get("reviews", 0))}{stat("cards", r.get("cards", 0))}{stat("active min", r.get("active_min", 0))}{stat("Again %", r.get("again_pct") if r.get("again_pct") is not None else "–")}</div>
 <div style="display:flex;height:10px;border-radius:5px;overflow:hidden;background:rgba(128,128,128,.2)" aria-label="Again {c.get('again', 0)}, Hard {c.get('hard', 0)}, Good {c.get('good', 0)}, Easy {c.get('easy', 0)} of {tot}">{seg}</div>
 <div style="font-size:12px;margin-top:6px">Again {c.get('again', 0)} · Hard {c.get('hard', 0)} · Good {c.get('good', 0)} · Easy {c.get('easy', 0)}{goal}</div>
 {cmp_}
 <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
  <button onclick="pycmd('ebr:report')">Full report</button>
  <button onclick="pycmd('ebr:report_dismiss')">Dismiss</button>
  <button onclick="pycmd('ebr:report_never')" title="You can still open reports from Tools → Exam Block Study Analytics">Don't show automatically</button>
 </div>
</div>"""
