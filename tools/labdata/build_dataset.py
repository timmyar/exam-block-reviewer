"""Build src/exam_block_reviewer/labs_dataset.json from a pinned Wikipedia revision.

    python3 tools/labdata/build_dataset.py WIKITEXT.txt REV.json

Source: "Reference ranges for blood tests", English Wikipedia (CC BY-SA 4.0).
Rules:
* every bound used here must appear in that analyte's row of the pinned revision, directly
  followed by >=1 citation that is NOT an exam-prep source and NOT a Wikipedia-derived
  conversion note; otherwise the analyte is excluded and reported;
* categories, selection and order are this project's own;
* the second unit is computed here from documented conversion factors (not copied).
"""
from __future__ import annotations

import json, os, re, sys

EXCLUDED_REFS = {"firstaid"}                       # exam-prep book: never used as support
DERIVED = re.compile(r"(-molar|-mass|-derived)$")  # Wikipedia's own unit-conversion notes

# (category, display name, wiki row key, lo, hi, si_unit, factor, conv_unit, conv_decimals, note)
# conventional = SI * factor   (factor None => same unit, no conversion)
SPEC = [
 ("Electrolytes & kidney", "Sodium", "Sodium", "137", "145", "mmol/L", 1, "mEq/L", 0, ""),
 ("Electrolytes & kidney", "Potassium", "Potassium", "3.5", "5.0", "mmol/L", 1, "mEq/L", 1, ""),
 ("Electrolytes & kidney", "Chloride", "Chloride", "98", "106", "mmol/L", 1, "mEq/L", 0, ""),
 ("Electrolytes & kidney", "Total CO₂ (venous)", "Absolute content of carbon dioxide", "23", "30", "mmol/L", 1, "mEq/L", 0, ""),
 ("Electrolytes & kidney", "Calcium, total", "Total calcium", "2.2", "2.5", "mmol/L", 4.008, "mg/dL", 1, ""),
 ("Electrolytes & kidney", "Calcium, ionized", "Ionized calcium", "1.10", "1.30", "mmol/L", 4.008, "mg/dL", 2, ""),
 ("Electrolytes & kidney", "Magnesium", "Magnesium", "0.7", "0.95", "mmol/L", 2.431, "mg/dL", 1, ""),
 ("Electrolytes & kidney", "Urea", "Urea", "3.0", "7.0", "mmol/L", 2.801, "mg/dL (as BUN)", 0, ""),
 ("Electrolytes & kidney", "Creatinine", "Creatinine", "60", "90", "μmol/L", 1 / 88.42, "mg/dL", 2, ""),
 ("Electrolytes & kidney", "Osmolality", "Osmolality", "280", "296", "mOsm/kg", 1, "mOsm/kg", 0, ""),
 ("Glucose & metabolism", "Glucose, plasma (fasting)", "Plasma glucose (fasting)", "4.0", "6.0", "mmol/L", 18.016, "mg/dL", 0, ""),
 ("Glucose & metabolism", "Lactate (venous)", "Lactate (Venous)", "4.5", "19.8", "mg/dL", 1 / 9.008, "mmol/L", 1, "SI computed from mg/dL"),
 ("Glucose & metabolism", "Ammonia", "Ammonia", "10", "35", "μmol/L", 1.703, "μg/dL", 0, ""),
 ("Liver & pancreas", "ALT", "Alanine transaminase", "7", "56", "U/L", 1, "U/L", 0, ""),
 ("Liver & pancreas", "AST", "Aspartate transaminase", "0.25", "0.60", "μkat/L", 60, "U/L", 0, ""),
 ("Liver & pancreas", "Alkaline phosphatase", "Alkaline phosphatase", "0.6", "1.8", "μkat/L", 60, "U/L", 0, ""),
 ("Liver & pancreas", "GGT", "Gamma glutamyl transferase", "8", "40", "U/L", 1, "U/L", 0, ""),
 ("Liver & pancreas", "Protein, total", "Serum total protein", "63", "84", "g/L", 0.1, "g/dL", 1, ""),
 ("Liver & pancreas", "Amylase", "Amylase", "30", "110", "U/L", 1, "U/L", 0, ""),
 ("Liver & pancreas", "Lipase", "Lipase", "10", "150", "U/L", 1, "U/L", 0, ""),
 ("Liver & pancreas", "Creatine kinase", "Creatine kinase", "38", "174", "U/L", 1, "U/L", 0, ""),
 ("Iron studies", "Iron (male)", "Total serum iron (TSI) – male", "65", "176", "μg/dL", 0.1791, "μmol/L", 1, "SI computed from μg/dL"),
 ("Iron studies", "Iron (female)", "Total serum iron (TSI) – female", "50", "170", "μg/dL", 0.1791, "μmol/L", 1, "SI computed from μg/dL"),
 ("Iron studies", "TIBC", "Total iron-binding capacity", "240", "450", "μg/dL", 0.1791, "μmol/L", 0, "SI computed from μg/dL"),
 ("Iron studies", "Transferrin", "Transferrin", "204", "360", "mg/dL", 0.01, "g/L", 2, "SI computed from mg/dL"),
 ("Iron studies", "Transferrin saturation", "Transferrin saturation", "20", "50", "%", 1, "%", 0, ""),
 ("Iron studies", "Ferritin (male / postmenopausal)", "Ferritin – Males and postmenopausal", "12", "300", "μg/L", 1, "ng/mL", 0, ""),
 ("Iron studies", "Ferritin (premenopausal)", "Ferritin – premenopausal", "12", "150", "μg/L", 1, "ng/mL", 0, ""),
 ("Thyroid & adrenal", "TSH", "Thyroid stimulating hormone", "0.4", "4.0", "mU/L", 1, "μU/mL", 1, ""),
 ("Thyroid & adrenal", "Free T4", "Free thyroxine", "10", "23", "pmol/L", 1 / 12.87, "ng/dL", 2, ""),
 ("Thyroid & adrenal", "Cortisol (morning)", "Cortisol", "140", "700", "nmol/L", 1 / 27.59, "μg/dL", 0, ""),
 ("Blood count", "Hemoglobin (male)", "Hemoglobin (Hb)", "132", "162", "g/L", 0.1, "g/dL", 1, ""),
 ("Blood count", "Hematocrit (male)", "Hematocrit (Hct)", "0.39", "0.50", "L/L", 100, "%", 0, ""),
 ("Blood count", "MCV", "Mean corpuscular volume", "82", "102", "fL", 1, "μm³", 0, ""),
 ("Blood count", "MCH", "Mean cell hemoglobin (MCH)", "27", "33", "pg", 1, "pg/cell", 0, ""),
 ("Blood count", "RDW", "Red blood cell distribution width", "11.5", "14.5", "%", 1, "%", 1, ""),
 ("Blood count", "Red blood cells (male)", "Erythrocytes/Red blood cells", "4.3", "5.7", "×10¹²/L", 1, "million/mm³", 1, ""),
 ("Blood count", "White blood cells", "White Blood Cell Count", "3.5", "10.0", "×10⁹/L", 1000, "/mm³", 0, ""),
 ("Blood count", "Platelets", "Thrombocyte/Platelet count", "150", "450", "×10⁹/L", 1000, "/mm³", 0, ""),
 ("Blood count", "Reticulocytes (absolute)", "Reticulocytes", "26", "130", "×10⁹/L", 1000, "/mm³", 0, ""),
 ("Blood count", "Mean platelet volume", "Mean platelet volume", "7.4", "10.4", "fL", 1, "fL", 1, ""),
 ("Coagulation", "Prothrombin time", "Prothrombin time", "11", "13.5", "s", 1, "s", 1, ""),
 ("Coagulation", "aPTT", "Activated partial thromboplastin time", "30", "45", "s", 1, "s", 0, ""),
 ("Coagulation", "Fibrinogen", "Fibrinogen", "2.0", "4.2", "g/L", 100, "mg/dL", 0, ""),
 ("Blood gases (arterial)", "pH", "pH", "7.34", "7.44", "", 1, "", 2, ""),
 ("Blood gases (arterial)", "PaO₂", "Oxygen partial pressure", "75", "100", "mmHg", 1 / 7.50062, "kPa", 1, "SI computed from mmHg"),
 ("Blood gases (arterial)", "PaCO₂", "Carbon dioxide partial pressure", "35", "45", "mmHg", 1 / 7.50062, "kPa", 1, "SI computed from mmHg"),
 ("Blood gases (arterial)", "O₂ saturation", "Oxygen saturation", "95", "100", "%", 1, "%", 0, ""),
]
SI_FIRST = {"mg/dL", "μg/dL", "mmHg"}  # rows whose source unit is conventional (SI column computed)


def _plain(line: str) -> str:
    line = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", line)
    line = re.sub(r"\{\{[^{}]*\}\}", "", line)
    return re.sub(r"\s+", " ", line)


def row_block(text: str, key: str) -> str | None:
    pos, i = 0, -1
    for line in text.split("\n"):
        if key in _plain(line) and line.lstrip().startswith("|"):
            i = pos
            break
        pos += len(line) + 1
    if i < 0:
        return None
    # The analyte's own row plus at most its continuation rows (alternate units), stopping at the
    # next analyte / table end, so a value can never be "supported" by a neighbouring row.
    lines = text[i:].split("\n")
    out = [lines[0]]
    for ln in lines[1:8]:
        t = ln.strip()
        if t.startswith("|}") or "rowspan" in t or "{{Anchor" in t:
            break
        if t.startswith("|-"):
            continue
        cells = t.lstrip("|").split("||")
        if len(cells) >= 4 and re.search(r"[A-Za-z]{3,}", _plain(cells[0])):
            break  # a new analyte row
        out.append(ln)
    return "\n".join(out)


def supported(block: str, val: str) -> list[str]:
    """Refs directly following `val` in the row; [] if none acceptable."""
    for m in re.finditer(r"(?<![0-9.])" + re.escape(val) + r"(?![0-9])\s*,?\s*((?:<ref[^>]*?(?:/>|>.*?</ref>)\s*)+)", block, re.S):
        refs = re.findall(r'name\s*=\s*"?([^"/> ]+)', m.group(1)) or (["inline"] if "<ref" in m.group(1) else [])
        ok = [r for r in refs if r not in EXCLUDED_REFS and not DERIVED.search(r)]
        if ok:
            return ok
    return []


def fmt(x: float, d: int) -> str:
    s = f"{x:.{d}f}"
    return s


def main() -> int:
    text = open(sys.argv[1], encoding="utf-8").read()
    rev = json.load(open(sys.argv[2]))
    rows, prov, excluded = [], [], []
    for cat, name, key, lo, hi, unit, factor, cunit, dec, note in SPEC:
        block = row_block(text, key)
        if block is None:
            excluded.append((name, "row not found"))
            continue
        rlo, rhi = supported(block, lo), supported(block, hi)
        if not rlo or not rhi:
            cands = sorted({m.group(1) for m in re.finditer(r"(?<![0-9.])([0-9]+(?:\.[0-9]+)?)(?![0-9])", block) if supported(block, m.group(1))}, key=float)
            excluded.append((name, f"bound not supported by an allowed citation (lo={bool(rlo)}, hi={bool(rhi)}); supported values in row: {cands[:12]}"))
            continue
        flo, fhi = float(lo), float(hi)
        assert flo <= fhi, name
        u = f" {unit}" if unit else ""
        cu = f" {cunit}" if cunit else ""
        src_txt = f"{lo}–{hi}{u}"
        other = f"{fmt(flo * factor, dec)}–{fmt(fhi * factor, dec)}{cu}"
        if unit in SI_FIRST:          # source unit is conventional; computed column is SI
            conventional, si = src_txt, other
        else:
            si, conventional = src_txt, other
        rows.append([cat, name, conventional, si, 0])
        prov.append({"test": name, "wikipedia_row": key, "source_value": src_txt, "lower_refs": rlo, "upper_refs": rhi,
                     "conversion": None if factor == 1 and unit == cunit else f"×{factor:.6g} → {cunit}", "note": note})
    url = f"https://en.wikipedia.org/w/index.php?title=Reference_ranges_for_blood_tests&oldid={rev['revid']}"
    meta = {
        "name": "Exam Block reference ranges",
        "version": f"1.0 (Wikipedia rev {rev['revid']})",
        "license": "CC BY-SA 4.0",
        "attribution": "Adapted from “Reference ranges for blood tests”, Wikipedia contributors",
        "source_url": url,
        "source_revision_timestamp": rev["timestamp"],
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "changes": "Selected analytes, original categories/order, second unit computed from documented factors; values used only where cited to a non-exam-prep source.",
        "disclaimer": "General adult reference ranges. Labs, methods and populations differ. Not exam-specific, not for clinical decisions.",
        "validation": {"automated": "see docs/LAB_DATA.md", "clinical_review": "pending"},
        "schema": "rows: [category, test, conventional, si, indent(0|1)]",
    }
    out = os.path.join(os.path.dirname(__file__), "..", "..", "src", "exam_block_reviewer", "labs_dataset.json")
    json.dump({"meta": meta, "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"meta": meta, "provenance": prov, "excluded": excluded},
              open(os.path.join(os.path.dirname(__file__), "provenance.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"included {len(rows)} analytes; excluded {len(excluded)}")
    for e in excluded:
        print("  EXCLUDED:", e[0], "-", e[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
