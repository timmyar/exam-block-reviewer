"""Fast unit tests for analytics.py (no Anki GUI). Run: python3 tests/test_analytics_unit.py
Covers the calendar/timezone rules and SQL semantics that the GUI suites can't easily vary."""
import importlib.util
import os
import sqlite3
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("analytics", os.path.join(HERE, "..", "src", "exam_block_reviewer", "analytics.py"))
an = importlib.util.module_from_spec(spec)
sys.modules["analytics"] = an   # dataclasses look the module up while the class is being built
spec.loader.exec_module(an)

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if not ok else ""))
    if not ok:
        FAILS.append(name)


class DB:
    def __init__(self):
        self.c = sqlite3.connect(":memory:")
        self.c.executescript("""
          create table cards (id integer primary key, nid int, did int, odid int default 0, due int, odue int default 0, queue int, flags int default 0);
          create table notes (id integer primary key, tags text);
          create table revlog (id integer primary key, cid int, ease int, time int, type int, lastIvl int);""")

    def all(self, q, *a): return self.c.execute(q, a).fetchall()
    def scalar(self, q, *a): r = self.c.execute(q, a).fetchone(); return r[0] if r else None
    def list(self, q, *a): return [r[0] for r in self.c.execute(q, a)]
    def execute(self, q, *a): return self.c.execute(q, a)
    def executemany(self, q, rows): return self.c.executemany(q, rows)


class Col:
    def __init__(self, roll=4, today=100, cutoff=None):
        self.db = DB()
        self._roll = roll
        self.sched = type("S", (), {"today": today, "day_cutoff": cutoff or int(time.time()) + 3600})()
        self.decks = type("D", (), {"name": staticmethod(lambda did: f"Deck{did}")})()
        self.tags = type("T", (), {"all": staticmethod(lambda: ["topic::a"])})()

    def get_config(self, k, d=None): return self._roll if k == "rollover" else d


def ms(y, mo, d, h, mi=0):
    return int(datetime(y, mo, d, h, mi).timestamp() * 1000)


HAS_TZ = hasattr(time, "tzset")  # not available on Windows: time-zone cases are skipped there


def tz(name):
    if HAS_TZ:
        os.environ["TZ"] = name
        time.tzset()
    an._DAYS.clear(); an._ROLL[0] = None


if HAS_TZ:
    # 1. day boundaries across DST (America/New_York, rollover 4)
    tz("America/New_York")
    col = Col(roll=4)
    d = lambda t: an.date.fromordinal(an.day_index(col, t)).isoformat()
    check("DST spring: 2026-03-08 04:30 belongs to 03-08", d(ms(2026, 3, 8, 4, 30)) == "2026-03-08", d(ms(2026, 3, 8, 4, 30)))
    check("DST spring: 2026-03-08 03:30 belongs to 03-07", d(ms(2026, 3, 8, 3, 30)) == "2026-03-07", d(ms(2026, 3, 8, 3, 30)))
    check("DST fall: 2026-11-01 03:30 belongs to 10-31", d(ms(2026, 11, 1, 3, 30)) == "2026-10-31", d(ms(2026, 11, 1, 3, 30)))
    check("DST fall: 2026-11-01 04:30 belongs to 11-01", d(ms(2026, 11, 1, 4, 30)) == "2026-11-01", d(ms(2026, 11, 1, 4, 30)))

    # 2. labels east of UTC+12 (Pacific/Auckland, +13 in November)
    tz("Pacific/Auckland")
    col = Col(roll=4)
    db = col.db
    db.execute("insert into cards values (1, 10, 1, 0, 0, 0, 2, 0)")
    db.execute("insert into notes values (10, ' a ')")
    db.execute("insert into revlog values (?, 1, 3, 4000, 1, 5)", ms(2026, 11, 20, 10))
    series = an.daily_series(col, an.load_reviews(col, 0, ms(2027, 1, 1, 0)))
    check("Auckland: daily label is the local study date", series and series[0]["day"] == "2026-11-20", series)
    # half-hour zone
    tz("Asia/Kolkata")
    col = Col(roll=4)
    check("Kolkata (+5:30): 04:15 after rollover, 03:45 before", an.date.fromordinal(an.day_index(col, ms(2026, 6, 2, 4, 15))).isoformat() == "2026-06-02"
          and an.date.fromordinal(an.day_index(col, ms(2026, 6, 2, 3, 45))).isoformat() == "2026-06-01")

    # 3. custom range honours the rollover hour
    tz("America/New_York")
    col = Col(roll=4)
    s, e = an.range_bounds(col, "custom", "2026-11-01", "2026-11-07")
    check("custom range starts at rollover on the first day", s == ms(2026, 11, 1, 4), (s, ms(2026, 11, 1, 4)))
    check("custom range ends at rollover after the last day (inclusive)", e == ms(2026, 11, 8, 4), (e, ms(2026, 11, 8, 4)))

else:
    print('SKIP time-zone cases (no time.tzset on this platform)')

# 4. forecast: filtered-deck cards use odue; intraday learning counted today
col = Col(roll=4, today=100)
db = col.db
db.executemany("insert into cards (id, nid, did, odid, due, odue, queue) values (?,?,?,?,?,?,?)", [
    (1, 1, 1, 0, 100, 0, 2),        # due today
    (2, 2, 9, 1, -5000, 103, 2),    # in a filtered deck, really due in 3 days
    (3, 3, 1, 0, 95, 0, 2),         # overdue
    (4, 4, 1, 0, 0, 0, 1),          # intraday learning
])
fc = {x["offset"]: x["due"] for x in an.forecast(col, 5)}
check("forecast: filtered-deck card counted on its real due day (+3), not as overdue", fc[3] == 1 and fc[0] == 3, fc)

# 5. deck filter uses the home deck for cards in filtered decks
col = Col()
db = col.db
db.executemany("insert into cards (id, nid, did, odid, due, queue) values (?,?,?,?,?,?)", [(1, 1, 5, 0, 0, 2), (2, 2, 6, 7, 0, 2), (3, 3, 7, 0, 0, 2)])
db.executemany("insert into notes values (?, ?)", [(1, " x "), (2, " x "), (3, " x ")])
db.executemany("insert into revlog values (?,?,?,?,?,?)", [(1000, 1, 3, 1, 1, 1), (2000, 2, 3, 1, 1, 1), (3000, 3, 3, 1, 1, 1)])
got = sorted(r.cid for r in an.load_reviews(col, 0, 10**13, [6]))
check("deck filter: a card sitting in filtered deck 6 but belonging to deck 7 is not counted for deck 6", got == [], got)
got = sorted(r.cid for r in an.load_reviews(col, 0, 10**13, [7]))
check("deck filter: that card counts for its home deck 7", got == [2, 3], got)

# 6. native filters drop reviews of deleted cards; LEFT JOIN keeps them in totals
db.execute("insert into revlog values (4000, 99, 1, 1, 1, 1)")   # card 99 deleted
allr = an.load_reviews(col, 0, 10**13)
check("totals include reviews of deleted cards", len(allr) == 4 and any(r.nid == 0 for r in allr))
check("'no flag' filter excludes deleted cards (status unknown)", all(r.nid for r in an.filter_native(col, allr, "none", "")))

# 7. trend uses its own source (independent of the selected range)
now = int(time.time() * 1000)
revs_range = [an.Review(now - 1000 * i, 1, 1, 5, 1, 1000, 1, 1) for i in range(1, 5)]          # 'today' range only
tsrc = [an.Review(now - 86400000 * k, 1, 1, 5, 1 if k < 7 else 3, 1000, 1, 1) for k in range(1, 30)]  # 30-day history
tags = {1: ["topic::a"]}
rep = an.group_report(col, an.Group(name="t", include=["topic"]), revs_range, tags, trend_src=tsrc)
check("trend on a short range still compares the last 7 days with the 23 before", rep["trend"]["prior_n"] > 0 and rep["trend"]["change"] is not None, rep["trend"])

# 8. tag matching: no false prefix matches, case-insensitive, descendants
check("tag 'cardio' does not match 'cardiology'", not an.matches(["cardiology::x"], an.Group(name="c", include=["Cardio"])))
check("parent tag matches descendants (case-insensitive)", an.matches(["#res::cardio::hf"], an.Group(name="c", include=["#Res::Cardio"])))

print(f"== unit: {'0 failures' if not FAILS else str(len(FAILS)) + ' failures'}")
sys.exit(1 if FAILS else 0)
