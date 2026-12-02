"""Parse 'Reference ranges for blood tests' (English Wikipedia, CC BY-SA 4.0) wikitext into
(test, lower[(value, refs)], upper[(value, refs)], unit) records, keeping per-value citations."""
from __future__ import annotations

import json, re, sys

def clean(s: str) -> str:
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"'''?|&nbsp;", " ", s).strip()

def values_with_refs(cell: str) -> list:
    # split at commas that follow a value+refs group: "135,<ref a/> 137<ref b/><ref c/>"
    cell = re.sub(r"<ref[^>/]*>.*?</ref>", lambda m: "<ref name=" + (re.search(r'name\s*=\s*"?([^"/> ]+)', m.group(0)) or [None, "inline"])[1] + "/>", cell, flags=re.S)
    out = []
    for m in re.finditer(r"([<>≤≥]?\s*[0-9][0-9.,]*(?:\s*[–-]\s*[0-9.]+)?)\s*,?\s*((?:<ref name\s*=\s*\"?[^\"/> ]+\"?\s*/>\s*)*)", cell):
        val = m.group(1).strip().rstrip(",")
        refs = re.findall(r'name\s*=\s*"?([^"/> ]+)', m.group(2))
        if val:
            out.append((val, refs))
    return out

def parse(text: str) -> list:
    recs, test, section = [], None, ""
    for line in text.split("\n"):
        h = re.match(r"^==+\s*([^=]+?)\s*==+$", line)
        if h:
            section = h.group(1)
            continue
        if not line.strip().startswith("|") or line.strip().startswith(("|-", "|}", "{|")):
            continue
        body = line.strip()[1:]
        cells = [c for c in re.split(r"\|\|", body)]
        cells = [re.sub(r"^\s*rowspan=\d+\s*\|", "", c) for c in cells]
        if len(cells) >= 4 and not re.match(r"^\s*[<>≤≥]?\s*[0-9]", clean(cells[0]) or "x"):
            test = clean(cells[0]); lo, hi, unit = cells[1], cells[2], cells[3]
        elif len(cells) >= 3 and test:
            lo, hi, unit = cells[0], cells[1], cells[2]
        else:
            continue
        recs.append({"section": section, "test": test, "lower": values_with_refs(lo), "upper": values_with_refs(hi), "unit": clean(re.sub(r"<ref.*?(/>|</ref>)", "", unit, flags=re.S))})
    return recs

if __name__ == "__main__":
    print(json.dumps(parse(open(sys.argv[1]).read()), ensure_ascii=False, indent=0))
