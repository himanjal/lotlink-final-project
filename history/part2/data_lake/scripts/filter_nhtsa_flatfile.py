#!/usr/bin/env python3
"""Shrink the REAL NHTSA recall flat file to just the make/model/year combos that appear in vehicles.csv.

1. Download from https://static.nhtsa.gov/odi/ffdd/rcl/ :  FLAT_RCL_POST_2010.zip  (14 MB), unzip -> FLAT_RCL_POST_2010.txt
   and the data dictionary RCL.txt (documentation).  Put the .txt files in azure_container_root/raw/external/
2. Run:  python scripts/filter_nhtsa_flatfile.py path/to/FLAT_RCL_POST_2010.txt
   Output: azure_container_root/raw/external/nhtsa_recalls_sample.csv  (+ prints a preview to eyeball)

NOT TESTED AGAINST THE REAL FILE (I could only test the logic on a fake file). The flat file is tab-delimited with NO header row.
Column positions below (0=RECORD_ID, 1=CAMPNO, 2=MAKETXT, 3=MODELTXT, 4=YEARTXT, ...) are from memory of RCL.txt:
CHECK the preview against RCL.txt. If make/model/year look wrong, override with --make-col/--model-col/--year-col.
Standard library only. The file is Windows-1252/latin-1 encoded.
"""
import argparse, csv, sys
from pathlib import Path
LAKE = Path(__file__).resolve().parent.parent / "azure_container_root"
NAMES = ["RECORD_ID", "CAMPNO", "MAKETXT", "MODELTXT", "YEARTXT", "MFGCAMPNO", "COMPNAME", "MFGNAME", "BGMAN", "ENDMAN", "RCLTYPECD", "POTAFF", "ODATE",
         "INFLUENCED_BY", "MFGTXT", "RCDATE", "DATEA", "RPNO", "FMVSS", "DESC_DEFECT", "CONEQUENCE_DEFECT", "CORRECTIVE_ACTION", "NOTES", "RCL_CMPT_ID", "MFR_COMP_NAME", "MFR_COMP_DESC", "MFR_COMP_PTNO", "DO_NOT_DRIVE", "PARK_OUTSIDE"]

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("flatfile"); ap.add_argument("--make-col", type=int, default=2); ap.add_argument("--model-col", type=int, default=3); ap.add_argument("--year-col", type=int, default=4)
ap.add_argument("--out", default=str(LAKE / "raw/external/nhtsa_recalls_sample.csv")); a = ap.parse_args()

want = set()
with (LAKE / "raw/synthetic/vehicles.csv").open(newline="", encoding="utf-8") as f:
    for v in csv.DictReader(f): want.add((v["make"].strip().upper(), v["model"].strip().upper(), v["model_year"].strip()))
print(f"{len(want)} make/model/year combos wanted from vehicles.csv")
rows, total, width = [], 0, 0
with open(a.flatfile, encoding="latin-1", newline="") as f:
    for line in f:
        parts = line.rstrip("\r\n").split("\t"); total += 1; width = max(width, len(parts))
        if len(parts) <= max(a.make_col, a.model_col, a.year_col): continue
        if (parts[a.make_col].strip().upper(), parts[a.model_col].strip().upper(), parts[a.year_col].strip()) in want: rows.append(parts)
print(f"scanned {total} records ({width} columns); {len(rows)} match our vehicles")
if not rows: sys.exit("No matches: check the column positions against RCL.txt (try --make-col/--model-col/--year-col) or the file name.")
hdr = [NAMES[i] if i < len(NAMES) else f"COL_{i}" for i in range(width)]
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
with open(a.out, "w", newline="", encoding="utf-8") as h:
    w = csv.writer(h, lineterminator="\r\n"); w.writerow(hdr); w.writerows([r + [""] * (width - len(r)) for r in rows])
print("wrote", a.out)
for r in rows[:5]: print("  preview:", [r[i][:28] for i in (1, a.make_col, a.model_col, a.year_col)])
print("Check the preview: campaign no. + make/model/year should be sensible. Then run scripts/build_catalog.py and re-upload.")
