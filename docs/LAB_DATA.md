# Reference-range data: provenance, validation, limitations

## What ships

`labs_dataset.json` contains **48 analytes in 8 original categories**, each with a conventional and an SI column. Its license is CC BY-SA 4.0 (see `LICENSE-DATA.md`), separate from the AGPL code. The Labs panel keeps:
- search across categories and category tabs;
- the SI column;
- **CSV import**, which overrides the bundled data until cleared;
- an optional link to NBME's official page <https://www.nbme.org/laboratory-values>, opened in the browser. No NBME values are included.

## Source selection

| Candidate | License | Decision |
|---|---|---|
| Wikipedia, "Reference ranges for blood tests" (revision **1374126566**, 2026-09-10) | CC BY-SA 4.0 (Wikipedia text license) | **Used**, pinned revision. The raw wikitext is stored in `tools/labdata/source/` for reproducibility. |
| LabQAR (figshare 10.6084/m9.figshare.29189894) | CC BY 4.0 | Not used. Its guidelines name a commercial textbook and the ABIM reference table as the upstream sources. |
| OpenStax Anatomy & Physiology 2e | CC BY-NC-SA 4.0, with an AI-use restriction | Not used. NonCommercial and ShareAlike terms, plus the AI-use restriction. |
| Open RN (NCBI NBK613071) | Not verifiable (bot check) | Not used. |
| NBME / exam tables | All rights reserved | Not used. Link only. |

## Build and verification (`tools/labdata/build_dataset.py`)

- Every bound in the dataset must appear in **that analyte's own row** of the pinned revision, immediately followed by at least one citation.
- That citation must **not** be an exam-prep source (`firstaid`) or one of Wikipedia's own unit-conversion notes.
- Supporting citation keys are recorded per bound in `tools/labdata/provenance.json`.
- The second unit is **computed** from documented factors, for example glucose ×18.016, calcium ×4.008, Mg ×2.431, urea → BUN ×2.801, creatinine ÷88.42, free T4 ÷12.87, cortisol ÷27.59, iron ×0.1791, and mmHg ÷7.50062 → kPa.

## Excluded (documented discrepancies)

| Analyte | Reason |
|---|---|
| Phosphate | Lower bound cited only by a derived note |
| Total and direct bilirubin | Mixed-unit rows; supported values ambiguous |
| LDH | Cited 50–150 U/L conflicts with commonly reported higher ranges; excluded rather than shipped |
| INR | Row values not separable from PT in the source table |
| Uric acid, inorganic phosphorus | Cited only to an exam-prep source |
| LDL cholesterol | A treatment target, not a population reference range |

## Independent consensus check (`python3 tools/labdata/consensus_check.py`)

Each range is compared with a separately compiled table of commonly cited adult reference intervals; any bound off by more than 20% is flagged. The first pass flagged AST, GGT, CK and LDL. They were replaced with other values **cited in the same source row** (AST 0.25–0.60 μkat/L, GGT 8–40 U/L, CK 38–174 U/L) or removed (LDL). Result: 47/48 within tolerance. AST's lower bound (15 U/L vs 10) is within normal inter-lab variation and is kept.

## Automated validation (`python3 tests/test_labdata.py`): 48/48 pass

The test checks:
- each range is ordered (lower ≤ upper), and both unit columns exist;
- each bound has an allowed citation, and no exam-prep citation is used;
- the computed column matches source × factor within rounding;
- the license, attribution, disclaimer and pinned revision are present.

## Limitations

- These are general adult ranges. Some are sex-specific: hemoglobin, hematocrit and RBC are shown for males only; iron and ferritin by sex.
- Values may differ from any exam's table. The panel says this and links to the official NBME page.
- **Clinical review:** the automated checks above don't replace review by a qualified clinician. Status: pending (`meta.validation.clinical_review`).
