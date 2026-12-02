# Copyright (C) 2026 Exam Block Reviewer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only study analytics over Anki's native review history.

Nothing here writes to the collection. All functions take a Collection and return plain data.
Grouping uses each note's CURRENT tags (Anki does not record tags at review time); reports say so.
"""

from __future__ import annotations

import math
import statistics
from datetime import date, datetime, timedelta
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable

RATINGS = ("again", "hard", "good", "easy")
SMALL_SAMPLE = 20          # fewer reviews than this -> flagged "small sample"
SLOW_FACTOR = 2.0          # slow recall = answer time >= 2x the period median
MATURE_DAYS = 21


@dataclass
class Review:
    rid: int        # revlog id (ms epoch)
    cid: int
    nid: int
    did: int
    ease: int       # 1..4
    ms: int         # Anki-recorded answer time (ms, capped by deck option)
    kind: int       # 0 learn, 1 review, 2 relearn, 3 filtered, 4 manual
    last_ivl: int


@dataclass
class Group:
    name: str
    include: list[str]
    mode: str = "any"          # "any" (OR) | "all" (AND)
    exclude: list[str] = field(default_factory=list)
    breakdown: bool = True     # show child categories beneath each included tag
    deck: str = ""             # optional deck-name filter (prefix)

    @staticmethod
    def from_dict(d: dict) -> "Group":
        return Group(name=str(d.get("name") or "Group"), include=[str(t) for t in d.get("include", []) if str(t).strip()],
                     mode="all" if d.get("mode") == "all" else "any", exclude=[str(t) for t in d.get("exclude", []) if str(t).strip()],
                     breakdown=bool(d.get("breakdown", True)), deck=str(d.get("deck") or ""))


def _has(tags: Iterable[str], pattern: str) -> bool:
    p = pattern.lower()
    return any(t == p or t.startswith(p + "::") for t in tags)


def matches(tags: list[str], g: Group) -> bool:
    if not g.include:
        return False
    hit = all(_has(tags, p) for p in g.include) if g.mode == "all" else any(_has(tags, p) for p in g.include)
    return hit and not any(_has(tags, p) for p in g.exclude)


# --------------------------------------------------------------------------- loading

_ROLL: list = [None, 0.0]          # cached rollover hour, fetched at
_DAYS: dict[int, int] = {}          # 15-minute bucket -> day index


def day_index(col, ms: int) -> int:
    """Anki-style day number honouring the user's day-rollover hour (cached per hour bucket)."""
    now = time.monotonic()
    if _ROLL[0] is None or now - _ROLL[1] > 30:
        try:
            roll = int(col.get_config("rollover", 4))
        except Exception:
            roll = 4
        if roll != _ROLL[0]:
            _DAYS.clear()
        _ROLL[0], _ROLL[1] = roll, now
    h = int(ms) // 900000  # 15-minute buckets (time zones and DST changes fall on 15-minute boundaries)
    d = _DAYS.get(h)
    if d is None:
        lt = time.localtime(h * 900)
        d = date(lt.tm_year, lt.tm_mon, lt.tm_mday).toordinal() - (1 if lt.tm_hour < _ROLL[0] else 0)
        if len(_DAYS) > 200000:
            _DAYS.clear()
        _DAYS[h] = d
    return d


def load_reviews(col, start_ms: int = 0, end_ms: int | None = None, deck_ids: list[int] | None = None) -> list[Review]:
    end_ms = end_ms or int(time.time() * 1000) + 86400000
    # LEFT JOIN: reviews of cards deleted since are still part of the student's history (nid/did = 0).
    q = ("select r.id, r.cid, coalesce(c.nid, 0), coalesce(case when c.odid != 0 then c.odid else c.did end, 0), r.ease, r.time, r.type, r.lastIvl "
         "from revlog r left join cards c on c.id = r.cid where r.id >= ? and r.id < ? and r.ease between 1 and 4 and r.type != 4")
    args: list[Any] = [start_ms, end_ms]
    if deck_ids:
        q += f" and coalesce(nullif(c.odid, 0), c.did) in ({','.join('?' * len(deck_ids))})"
        args += deck_ids
    return [Review(*r) for r in col.db.all(q + " order by r.id", *args)]


def note_tags(col, nids: Iterable[int]) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    ids = list(set(nids))
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        for nid, tags in col.db.all(f"select id, tags from notes where id in ({','.join('?' * len(chunk))})", *chunk):
            out[nid] = [t.lower() for t in tags.split()]
    return out


# --------------------------------------------------------------------------- metrics

def metrics(col, reviews: list[Review], extras: dict[int, dict] | None = None) -> dict:
    """Aggregate statistics for a list of reviews (already de-duplicated by revlog id)."""
    extras = extras or {}
    n = len(reviews)
    counts = [0, 0, 0, 0]
    for r in reviews:
        counts[r.ease - 1] += 1
    # first attempt = first rating of a card on a given study day; later same-day ratings are repeats
    seen: set[tuple[int, int]] = set()
    first = [0, 0, 0, 0]
    repeat = [0, 0, 0, 0]
    for r in reviews:
        key = (r.cid, day_index(col, r.rid))
        (repeat if key in seen else first)[r.ease - 1] += 1
        seen.add(key)
    times = [r.ms for r in reviews if r.ms > 0]
    reveal = [extras[r.rid]["q_ms"] for r in reviews if r.rid in extras and extras[r.rid].get("q_ms")]
    mature = [r for r in reviews if r.kind == 1 and r.last_ivl >= MATURE_DAYS]
    pct = lambda a, b: round(100.0 * a / b, 1) if b else None
    return {
        "reviews": n,
        "cards": len({r.cid for r in reviews}),
        "counts": dict(zip(RATINGS, counts)),
        "pct": dict(zip(RATINGS, [pct(c, n) for c in counts])),
        "good_easy_pct": pct(counts[2] + counts[3], n),
        "again_pct": pct(counts[0], n),
        "first": {"reviews": sum(first), "again_pct": pct(first[0], sum(first)), "good_easy_pct": pct(first[2] + first[3], sum(first)), "counts": dict(zip(RATINGS, first))},
        "repeat": {"reviews": sum(repeat), "again_pct": pct(repeat[0], sum(repeat)), "counts": dict(zip(RATINGS, repeat))},
        "time_total_s": round(sum(times) / 1000, 1),
        "time_avg_s": round(statistics.mean(times) / 1000, 1) if times else None,
        "time_median_s": round(statistics.median(times) / 1000, 1) if times else None,
        "reveal_median_s": round(statistics.median(reveal) / 1000, 1) if reveal else None,
        "reveal_samples": len(reveal),
        "mature_reviews": len(mature),
        "mature_again_pct": pct(sum(1 for r in mature if r.ease == 1), len(mature)),
        "lapses": sum(1 for r in reviews if r.kind == 1 and r.ease == 1),
        "small_sample": n < SMALL_SAMPLE,
    }


def trend(col, reviews: list[Review], now_ms: int | None = None) -> dict:
    """Again % in the last 7 days vs the 7-30 days before (simple, interpretable)."""
    now_ms = now_ms or int(time.time() * 1000)
    d7, d30 = now_ms - 7 * 86400000, now_ms - 30 * 86400000
    recent = [r for r in reviews if r.rid >= d7]
    prior = [r for r in reviews if d30 <= r.rid < d7]
    a = lambda rs: round(100.0 * sum(1 for r in rs if r.ease == 1) / len(rs), 1) if rs else None
    ra, pa = a(recent), a(prior)
    return {"recent_again_pct": ra, "prior_again_pct": pa, "recent_n": len(recent), "prior_n": len(prior),
            "change": (round(ra - pa, 1) if ra is not None and pa is not None else None)}


def daily_series(col, reviews: list[Review]) -> list[dict]:
    days: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # again..easy, ms, unique-placeholder
    cards: dict[int, set] = defaultdict(set)
    for r in reviews:
        d = day_index(col, r.rid)
        days[d][r.ease - 1] += 1
        days[d][4] += r.ms
        cards[d].add(r.cid)
    out = []
    for d in sorted(days):
        v = days[d]
        out.append({"day": date.fromordinal(d).isoformat(), "again": v[0], "hard": v[1], "good": v[2], "easy": v[3],
                    "reviews": sum(v[:4]), "cards": len(cards[d]), "minutes": round(v[4] / 60000, 1)})
    return out


# --------------------------------------------------------------------------- tag groups

def _child_key(tags: list[str], prefix: str) -> list[str]:
    p = prefix.lower()
    out = set()
    for t in tags:
        if t.startswith(p + "::"):
            out.add(p + "::" + t[len(p) + 2:].split("::")[0])
    return sorted(out)


def group_report(col, g: Group, reviews: list[Review], tags: dict[int, list[str]], extras: dict | None = None,
                 drill: str | None = None, trend_src: list[Review] | None = None) -> dict:
    """Metrics for one group plus a breakdown into child tags (or into `drill`'s children).
    Trends use `trend_src` (the last 30 days, independent of the selected range) when given."""
    members = [r for r in reviews if matches(tags.get(r.nid, []), g)]
    t_members = [r for r in trend_src if matches(tags.get(r.nid, []), g)] if trend_src is not None else members
    rep = {"name": g.name, "group": g.__dict__, "metrics": metrics(col, members, extras), "trend": trend(col, t_members), "children": []}
    prefixes = [drill] if drill else (g.include if g.breakdown else [])
    buckets: dict[str, list[Review]] = defaultdict(list)
    t_buckets: dict[str, list[Review]] = defaultdict(list)
    for src, dst in ((members, buckets), (t_members, t_buckets)):
        for r in src:
            for p in prefixes:
                for ck in _child_key(tags.get(r.nid, []), p):
                    dst[ck].append(r)        # overlap allowed per child; group totals stay de-duplicated
    disp = display_case(col) if buckets else {}
    for ck, rs in buckets.items():
        m = metrics(col, rs, extras)
        name = disp.get(ck, ck)  # show the user's own capitalisation
        rep["children"].append({"tag": name, "label": name.split("::")[-1], "metrics": m, "trend": trend(col, t_buckets.get(ck, [])),
                                "has_children": any(_child_key(tags.get(nid, []), ck) for nid in {r.nid for r in rs})})
    rep["children"].sort(key=lambda c: (-(c["metrics"]["again_pct"] or 0), c["label"]))
    return rep


def available_cards(col, g: Group) -> int:
    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace('"', '\\"').replace("*", "\\*").replace("_", "\\_")

    def term(t: str) -> str:
        return '"tag:' + esc(t) + '"'
    if not g.include:
        return 0
    inc = (" ".join(term(t) for t in g.include)) if g.mode == "all" else "(" + " OR ".join(term(t) for t in g.include) + ")"
    exc = " ".join("-" + term(t) for t in g.exclude)
    scope = ""
    if g.deck:
        try:
            scope = '"deck:' + esc(col.decks.name(int(g.deck))) + '"'
        except Exception:
            scope = ""
    try:
        return len(col.find_cards(f"{inc} {exc} {scope} -is:suspended".strip()))
    except Exception:
        return 0


# --------------------------------------------------------------------------- cards & weaknesses

def card_table(col, reviews: list[Review], extras: dict | None = None, flagged: set | None = None) -> list[dict]:
    extras = extras or {}
    by: dict[int, list[Review]] = defaultdict(list)
    for r in reviews:
        if r.nid:  # cards deleted since can't be shown or reviewed
            by[r.cid].append(r)
    all_ms = [r.ms for r in reviews if r.ms > 0]
    med = statistics.median(all_ms) if all_ms else 0
    out = []
    for cid, rs in by.items():
        c = [0, 0, 0, 0]
        for r in rs:
            c[r.ease - 1] += 1
        ms = [r.ms for r in rs if r.ms > 0]
        conf_wrong = sum(1 for r in rs if r.ease == 1 and extras.get(r.rid, {}).get("conf") == 3)
        out.append({"cid": cid, "nid": rs[0].nid, "reviews": len(rs), "again": c[0], "hard": c[1], "good": c[2], "easy": c[3],
                    "lapses": sum(1 for r in rs if r.kind == 1 and r.ease == 1),
                    "mature_lapses": sum(1 for r in rs if r.kind == 1 and r.ease == 1 and r.last_ivl >= MATURE_DAYS),
                    "median_s": round(statistics.median(ms) / 1000, 1) if ms else None,
                    "slow": bool(med and ms and statistics.median(ms) >= SLOW_FACTOR * med),
                    "last_ease": rs[-1].ease, "last_rid": rs[-1].rid, "high_conf_wrong": conf_wrong,
                    "flagged": bool(flagged and cid in flagged)})
    out.sort(key=lambda x: (-x["again"], -x["lapses"], -x["reviews"]))
    return out


def weaknesses(col, rep_children: list[dict], baseline_again: float | None) -> list[dict]:
    """Transparent rules; every item lists the reasons it was flagged."""
    out = []
    for ch in rep_children:
        m, tr = ch["metrics"], ch["trend"]
        if m["reviews"] < SMALL_SAMPLE:
            continue
        reasons = []
        if baseline_again is not None and m["again_pct"] is not None and m["again_pct"] >= baseline_again + 5:
            reasons.append(f"Again {m['again_pct']}% vs your overall {baseline_again}%")
        if m["pct"]["hard"] is not None and m["pct"]["hard"] >= 25:
            reasons.append(f"Hard on {m['pct']['hard']}% of reviews")
        if tr["change"] is not None and tr["change"] >= 5 and tr["recent_n"] >= 10:
            reasons.append(f"Again rose {tr['change']} points in the last 7 days")
        if m["mature_again_pct"] is not None and m["mature_reviews"] >= 10 and m["mature_again_pct"] >= 15:
            reasons.append(f"Mature cards forgotten {m['mature_again_pct']}% of the time")
        if reasons:
            out.append({"tag": ch["tag"], "label": ch["label"], "reviews": m["reviews"], "cards": m["cards"], "reasons": reasons,
                        "score": len(reasons) * 100 + (m["again_pct"] or 0)})
    out.sort(key=lambda w: -w["score"])
    return out


def forecast(col, days: int = 30) -> list[dict]:
    """Native due-card forecast (review queue) for the next `days` days - read only."""
    today = col.sched.today
    dd = "(case when odid != 0 then odue else due end)"   # cards in filtered decks keep their real due day in odue
    rows = dict(col.db.all(f"select {dd} - ?, count() from cards where queue in (2, 3) and {dd} between ? and ? group by {dd}",
                           today, today, today + days))
    overdue = col.db.scalar(f"select count() from cards where queue in (2, 3) and {dd} < ?", today) or 0
    intraday = col.db.scalar("select count() from cards where queue = 1") or 0   # learning cards due today
    return [{"offset": d, "due": rows.get(d, 0) + ((overdue + intraday) if d == 0 else 0)} for d in range(days + 1)]


# --------------------------------------------------------------------------- tag tree

class TagTree:
    def __init__(self, col):
        self.tags = sorted(col.tags.all(), key=str.lower)

    def children(self, prefix: str = "") -> list[dict]:
        p = prefix.lower()
        kids: dict[str, list] = {}
        for t in self.tags:
            tl = t.lower()
            if p and not tl.startswith(p + "::"):
                continue
            rest = t[len(prefix) + 2:] if p else t
            head = rest.split("::")[0]
            full = (prefix + "::" + head) if p else head
            e = kids.setdefault(full.lower(), [full, 0])
            e[1] += 1
        return [{"tag": v[0], "label": v[0].split("::")[-1], "descendants": v[1]} for v in sorted(kids.values(), key=lambda v: v[0].lower())]

    def search(self, q: str, limit: int = 200) -> list[str]:
        ql = q.lower().strip()
        return [t for t in self.tags if ql in t.lower()][:limit] if ql else []


# --------------------------------------------------------------------------- dashboard overview

KIND_NAMES = {0: "Learning", 1: "Review", 2: "Relearning", 3: "Filtered"}


def range_bounds(col, rng: str, start: str = "", end: str = "", session_rids: list | None = None) -> tuple[int, int]:
    """Millisecond bounds for a named range, using Anki's day rollover."""
    cutoff = col.sched.day_cutoff * 1000          # end of today (ms)
    day = 86400000
    today0 = cutoff - day
    if rng == "today":
        return today0, cutoff
    if rng == "yesterday":
        return today0 - day, today0
    if rng in ("7", "30", "90"):
        return today0 - (int(rng) - 1) * day, cutoff
    if rng == "custom" and start:
        try:
            roll = int(col.get_config("rollover", 4))
            s_d = datetime.strptime(start, "%Y-%m-%d").replace(hour=roll)
            e_d = datetime.strptime(end or start, "%Y-%m-%d").replace(hour=roll) + timedelta(days=1)
            return int(s_d.timestamp() * 1000), int(e_d.timestamp() * 1000)   # local time, DST-aware
        except ValueError:
            pass
    if rng == "session" and session_rids:
        return min(session_rids), max(session_rids) + 1
    return 0, cutoff


def overview(col, reviews: list[Review], extras: dict, start_ms: int, end_ms: int) -> dict:
    m = metrics(col, reviews, extras)
    kinds = defaultdict(list)
    for r in reviews:
        kinds[r.kind].append(r)
    by_kind = [{"kind": KIND_NAMES.get(k, str(k)), "reviews": len(v),
                "again_pct": round(100.0 * sum(1 for r in v if r.ease == 1) / len(v), 1)} for k, v in sorted(kinds.items())]
    young = [r for r in reviews if r.kind == 1 and 0 < r.last_ivl < MATURE_DAYS]
    mature = [r for r in reviews if r.kind == 1 and r.last_ivl >= MATURE_DAYS]
    ret = lambda rs: round(100.0 * sum(1 for r in rs if r.ease > 1) / len(rs), 1) if rs else None
    decks: dict[int, list[Review]] = defaultdict(list)
    for r in reviews:
        decks[r.did].append(r)
    deck_rows = []
    for did, rs in decks.items():
        try:
            name = col.decks.name(did) if did else "(cards deleted since)"
        except Exception:
            name = str(did)
        dm = metrics(col, rs)
        deck_rows.append({"did": did, "name": name, "reviews": dm["reviews"], "cards": dm["cards"], "counts": dm["counts"],
                          "again_pct": dm["again_pct"], "minutes": round(dm["time_total_s"] / 60, 1)})
    deck_rows.sort(key=lambda d: -d["reviews"])
    series = daily_series(col, reviews)
    first = start_ms if start_ms > 0 else (reviews[0].rid if reviews else col.sched.day_cutoff * 1000 - 1)
    days_in_range = max(1, day_index(col, min(end_ms, col.sched.day_cutoff * 1000) - 1) - day_index(col, first) + 1)
    studied = {d["day"] for d in series}
    streak = study_streak(col, history_days(col))
    try:
        fsrs = bool(col.get_config("fsrs", False))
    except Exception:
        fsrs = False
    return {"metrics": m, "series": series, "by_kind": by_kind, "decks": deck_rows[:40],
            "retention": {"young": ret(young), "young_n": len(young), "mature": ret(mature), "mature_n": len(mature)},
            "consistency": {"days_studied": len(studied), "days": days_in_range, "streak": streak},
            "fsrs": fsrs}


def top_level_groups(col, reviews: list[Review], tags: dict[int, list[str]], depth: int = 1, limit: int = 30) -> list[Group]:
    """When the student has not configured groups: their most-reviewed tag families (auto, editable)."""
    cnt: dict[str, int] = defaultdict(int)
    for r in reviews:
        seen = set()
        for t in tags.get(r.nid, []):
            k = "::".join(t.split("::")[:depth])
            if k not in seen and k not in ("leech", "marked"):
                cnt[k] += 1
                seen.add(k)
    return [Group(name=k, include=[k]) for k, _ in sorted(cnt.items(), key=lambda kv: -kv[1])[:limit]]


def study_streak(col, day_ids: set[int]) -> int:
    """Consecutive study days ending today (or yesterday, if today has no reviews yet)."""
    d = day_index(col, col.sched.day_cutoff * 1000 - 1)
    if d not in day_ids:
        d -= 1
    n = 0
    while d in day_ids:
        n += 1
        d -= 1
    return n


def display_case(col) -> dict[str, str]:
    """lower-case tag (and every parent prefix) -> the user's own capitalisation."""
    out: dict[str, str] = {}
    for t in col.tags.all():
        parts = t.split("::")
        for i in range(1, len(parts) + 1):
            p = "::".join(parts[:i])
            out.setdefault(p.lower(), p)
    return out


def filter_native(col, reviews: list[Review], flag: str = "", marked: str = "") -> list[Review]:
    """Filter by Anki's current card flag ("", "any", "none", "1".."7") and marked tag ("", "1", "0")."""
    if not flag and marked not in ("0", "1"):
        return reviews
    keep = [r for r in reviews if r.nid]   # cards deleted since have no flag or marked status
    if flag:
        fl = dict(col.db.all("select id, flags & 7 from cards"))
        if flag == "any":
            keep = [r for r in keep if fl.get(r.cid, 0)]
        elif flag == "none":
            keep = [r for r in keep if not fl.get(r.cid, 0)]
        elif flag.isdigit():
            keep = [r for r in keep if fl.get(r.cid, 0) == int(flag)]
    if marked in ("0", "1"):
        mk = set(col.db.list("select id from notes where lower(' ' || tags || ' ') like '% marked %'"))
        keep = [r for r in keep if (r.nid in mk) == (marked == "1")]
    return keep


def history_days(col, days: int = 2000) -> set[int]:
    """Study days (with at least one real rating) over the long-term history, for streaks."""
    since = col.sched.day_cutoff * 1000 - days * 86400000
    return {day_index(col, i) for i in col.db.list("select id from revlog where id >= ? and ease between 1 and 4 and type != 4", since)}


def trend_source(col, deck_ids: list[int] | None = None, now_ms: int | None = None) -> list[Review]:
    """The last 30 days regardless of the selected range, so trends are always comparable."""
    now_ms = now_ms or int(time.time() * 1000)
    return load_reviews(col, now_ms - 30 * 86400000, now_ms + 1, deck_ids)
