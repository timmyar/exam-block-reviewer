"""Independent plausibility check of the bundled dataset against a separately compiled table of
commonly cited adult reference intervals (general clinical-chemistry/hematology conventions).
Flags any bound deviating >20% (or outside an absolute tolerance for near-zero / narrow ranges)."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ds = json.load(open(os.path.join(ROOT, "src/exam_block_reviewer/labs_dataset.json"), encoding="utf-8"))
# name -> (lo, hi) in the dataset's SI column units
REF = {
 "Sodium": (135, 145), "Potassium": (3.5, 5.1), "Chloride": (98, 107), "Total CO₂ (venous)": (22, 29),
 "Calcium, total": (2.15, 2.55), "Calcium, ionized": (1.12, 1.32), "Magnesium": (0.70, 1.00), "Urea": (2.5, 7.1),
 "Creatinine": (53, 106), "Osmolality": (275, 295), "Glucose, plasma (fasting)": (3.9, 5.6), "Lactate (venous)": (0.5, 2.2),
 "Ammonia": (11, 35), "ALT": (7, 56), "AST": (0.17, 0.67), "Alkaline phosphatase": (0.73, 2.1), "GGT": (9, 48),
 "Protein, total": (60, 83), "Amylase": (30, 110), "Lipase": (10, 140), "Creatine kinase": (30, 200),
 "LDL cholesterol (target)": (0, 3.4), "Iron (male)": (11.6, 31.3), "Iron (female)": (9.0, 30.4), "TIBC": (45, 81),
 "Transferrin": (2.0, 3.6), "Transferrin saturation": (20, 50), "Ferritin (male / postmenopausal)": (20, 300),
 "Ferritin (premenopausal)": (12, 150), "TSH": (0.4, 4.0), "Free T4": (10, 23), "Cortisol (morning)": (140, 690),
 "Hemoglobin (male)": (135, 175), "Hematocrit (male)": (0.41, 0.53), "MCV": (80, 100), "MCH": (27, 33), "RDW": (11.5, 14.5),
 "Red blood cells (male)": (4.3, 5.9), "White blood cells": (4.0, 11.0), "Platelets": (150, 400), "Reticulocytes (absolute)": (25, 125),
 "Mean platelet volume": (7.5, 11.5), "Prothrombin time": (11, 13.5), "aPTT": (25, 40), "Fibrinogen": (2.0, 4.0),
 "pH": (7.35, 7.45), "PaO₂": (10.7, 13.3), "PaCO₂": (4.7, 6.0), "O₂ saturation": (95, 100),
}
num = re.compile(r"^([0-9.]+)–([0-9.]+)")
flags, ok = [], 0
for cat, test, conv, si, _ in ds["rows"]:
    m = num.match(si)
    lo, hi = float(m.group(1)), float(m.group(2))
    rlo, rhi = REF[test]
    span = rhi - rlo
    def off(a, b):
        return abs(a - b) > max(0.20 * abs(b), 0.10 * span, 1e-9)
    bad = [f"{'lower' if i == 0 else 'upper'} {a:g} vs {b:g}" for i, (a, b) in enumerate(((lo, rlo), (hi, rhi))) if off(a, b)]
    if bad: flags.append((test, si, "; ".join(bad)))
    else: ok += 1
print(f"{ok}/{len(ds['rows'])} within tolerance; {len(flags)} flagged")
for f in flags: print("FLAG", " | ".join(f))
