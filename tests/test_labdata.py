"""Automated validation of the bundled reference-range dataset (python3 tests/test_labdata.py)."""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = json.load(open(os.path.join(ROOT, "src/exam_block_reviewer/labs_dataset.json"), encoding="utf-8"))
prov = json.load(open(os.path.join(ROOT, "tools/labdata/provenance.json"), encoding="utf-8"))
num = re.compile(r"^([<>]?[0-9]+(?:\.[0-9]+)?)–([0-9]+(?:\.[0-9]+)?)")
fails = []
meta = data["meta"]
for k in ("license", "source_url", "attribution", "disclaimer"):
    if not meta.get(k):
        fails.append(f"meta.{k} missing")
if "oldid=" not in meta.get("source_url", ""):
    fails.append("source revision not pinned")
if len(data["rows"]) != len(prov["provenance"]):
    fails.append("rows/provenance count mismatch")
for row, p in zip(data["rows"], prov["provenance"]):
    cat, test, conv, si, indent = row
    for label, val in (("conventional", conv), ("si", si)):
        m = num.match(val)
        if not m:
            fails.append(f"{test}: {label} not a range: {val!r}")
        elif float(m.group(1).lstrip("<>")) > float(m.group(2)):
            fails.append(f"{test}: {label} lower > upper")
    if not p["lower_refs"] or not p["upper_refs"]:
        fails.append(f"{test}: bound without an allowed citation")
    if any(r == "firstaid" for r in p["lower_refs"] + p["upper_refs"]):
        fails.append(f"{test}: exam-prep citation used")
    # recompute the derived column from the source value and documented factor
    if p["conversion"]:
        f = float(p["conversion"].split("→")[0].strip(" ×"))
        lo, hi = (float(x) for x in num.match(p["source_value"]).groups())
        other = conv if si.startswith(p["source_value"].split(" ")[0]) else si
        olo, ohi = (float(x) for x in num.match(other).groups())
        for a, b in ((lo * f, olo), (hi * f, ohi)):
            if abs(a - b) > max(0.051 * max(abs(a), 1e-9), 0.6):
                fails.append(f"{test}: conversion mismatch {a:.3f} vs {b}")
print(f"{len(data['rows'])} rows checked; {len(fails)} failures")
for f in fails:
    print("FAIL", f)
sys.exit(1 if fails else 0)
