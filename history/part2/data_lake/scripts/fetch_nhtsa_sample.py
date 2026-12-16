#!/usr/bin/env python3
"""OPTIONAL: pull a small REAL NHTSA recall sample for the vehicle make/model/years in vehicles.csv.
Output goes to azure_container_root/raw/external/ so real data stays separate from synthetic data.
Needs internet; standard library only.  NOTE: written without network access - run it, eyeball the output, and
check the endpoint against https://www.nhtsa.gov/nhtsa-datasets-and-apis if it errors.
"""
import csv, json, urllib.parse, urllib.request, datetime as dt
from pathlib import Path
LAKE = Path(__file__).resolve().parent.parent / "azure_container_root"
BASE = "https://api.nhtsa.gov/recalls/recallsByVehicle"
MAX_COMBOS = 6   # keep it small: this is a *sample*
combos = []
for v in csv.DictReader((LAKE / "raw/synthetic/vehicles.csv").open(newline='', encoding='utf-8')):
    k = (v["make"], v["model"], v["model_year"])
    if k not in combos: combos.append(k)
out = {"retrieved_at_utc": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z", "source": BASE,
       "note": "Real NHTSA data, retrieved by query make/model/modelYear. Model-level only; NOT matched to any VIN.", "results": []}
for make, model, year in combos[:MAX_COMBOS]:
    url = f"{BASE}?{urllib.parse.urlencode({'make': make, 'model': model, 'modelYear': year})}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r: data = json.load(r)
        out["results"].append({"query": {"make": make, "model": model, "modelYear": year}, "count": data.get("Count", len(data.get("results", []))), "recalls": data.get("results", [])})
        print(f"{make} {model} {year}: {out['results'][-1]['count']} recalls")
    except Exception as e:
        print(f"{make} {model} {year}: FAILED ({e})")
dest = LAKE / "raw/external/nhtsa_recalls_sample.json"; dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
print("wrote", dest, "- now re-run build_catalog.py and add a source note in your report")
