#!/usr/bin/env python3
"""Builds azure_container_root/metadata/dataset_catalog.csv (the 'dataset catalog' deliverable).
Re-run any time a file changes:  python scripts/build_catalog.py
Hashes/sizes/row counts are computed from the real files, so the catalog cannot drift from them.
"""
import csv, hashlib, os
from pathlib import Path
LAKE = Path(__file__).resolve().parent.parent / "azure_container_root"
CONTAINER = os.environ.get("LOTLINK_CONTAINER", "lotlink-lake")

SYN = "SYNTHETIC (locally generated; Mockaroo-compatible schema)"
TBL = {  # table -> (contents, purpose / linked tables)
 'dealerships': ("Three fictional dealership locations (LOT-A Queens, LOT-B Brooklyn, LOT-C Jersey City)", "Parent entity for inventory, transfers, service orders"),
 'source_systems': ("Origin systems that contributed records (3 dealer DMS exports, service export, synthetic recall demo, NHTSA reference)", "Provenance for every record; referenced by 6 child tables"),
 'customers': ("Canonical customer identities (fictional; example.test emails)", "Parent of sales, service orders, customer_source_records"),
 'customer_source_records': ("Raw per-system customer rows incl. near-duplicates (e.g., name casing) kept unmerged", "Duplicate-review workflow; preserves original source entries"),
 'vehicles': ("One row per vehicle identity; synthetic ZZZ... VINs (not genuine)", "Parent of inventory, service, recall matches, trade-ins"),
 'inventory_records': ("Dated stays of vehicles at dealerships; vehicles appear in multiple stays", "Location history without losing earlier stays"),
 'vehicle_transfers': ("Transfers of a vehicle between two dealerships", "Explains inventory hand-offs (departure/arrival match)"),
 'sales': ("Completed sales linking an inventory stay to a canonical customer", "Anchors invoices and trade-ins"),
 'trade_ins': ("Trade-in vehicles taken against a sale", "Sales <-> vehicles (second vehicle role)"),
 'service_orders': ("Service visits across all three locations, incl. repeat brake concern on vehicle 8", "Cross-location service history; anchors service notes"),
 'documents': ("Metadata for every unstructured file: blob_path, mime_type, sha256, target record", "Pointer between PostgreSQL and Azure objects"),
 'recall_campaigns': ("FICTIONAL recall campaigns (DEMO-RCL-...), labeled synthetic", "External-data pattern for the DIKW recall example"),
 'vehicle_recall_matches': ("Year/make/model screening matches; all status POTENTIAL", "Model-level match is NOT VIN-level verification"),
}
DOC_KIND = {'service_notes': "Fictional technician note/report tied to a service_order_id", 'invoices': "Fictional sales invoice tied to a sale_id", 'vehicle_notes': "Fictional free-text vehicle note tied to a vehicle_id"}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
rows = []
for p in sorted((LAKE / "raw" / "synthetic").glob("*.csv")):
    n = sum(1 for _ in csv.DictReader(p.open(newline='', encoding='utf-8')))
    c, u = TBL[p.stem]
    rows.append([p.name, "raw/synthetic/" + p.name, "CSV", n, p.stat().st_size, sha(p), SYN, "Local Python generation (starter kit), reviewed/patched by Emily", c, u])
EXT = {
 'nhtsa_recalls_sample.csv': ("REAL (public)", "NHTSA recall flat file FLAT_RCL_POST_2010 (static.nhtsa.gov/odi/ffdd/rcl/), filtered by scripts/filter_nhtsa_flatfile.py", "Real NHTSA recall records (one row per recalled component) for the make/model/years in vehicles.csv; 29 columns per RCL.txt", "External reference for the recall/DIKW example; model-level only, not linked to any VIN; kept separate from synthetic recall_campaigns"),
 'RCL.txt': ("REAL (public)", "NHTSA (static.nhtsa.gov/odi/ffdd/rcl/RCL.txt)", "NHTSA data dictionary for the recall flat file", "Documentation for nhtsa_recalls_sample.csv"),
 'Import_Instructions_Recalls.pdf': ("REAL (public)", "NHTSA (static.nhtsa.gov/odi/ffdd/rcl/Import_Instructions_Recalls.pdf)", "NHTSA import instructions for the recall files", "Documentation for nhtsa_recalls_sample.csv"),
 'SOURCE_NOTE.txt': ("PROJECT DOCUMENT (describes real data)", "Written by the project team", "Source, retrieval date, processing steps and limits of the NHTSA sample", "Provenance record for raw/external/"),
}
for p in sorted((LAKE / "raw" / "external").glob("*")):
    if p.is_file():
        prov, src, cont, purp = EXT.get(p.name, ("REAL (public)", "see SOURCE_NOTE.txt", "", ""))
        n = sum(1 for _ in csv.DictReader(p.open(newline='', encoding='utf-8'))) if p.suffix == '.csv' else ""
        rows.append([p.name, "raw/external/" + p.name, p.suffix.lstrip('.').upper(), n, p.stat().st_size, sha(p), prov, src, cont, purp])
for p in sorted((LAKE / "unstructured").rglob("*")):
    if p.is_file():
        kind = p.parent.name; rel = str(p.relative_to(LAKE)).replace("\\", "/")
        rows.append([p.name, rel, p.suffix.lstrip('.').upper(), "", p.stat().st_size, sha(p), "SYNTHETIC (authored/generated, labeled fictional)", "Written for class project", DOC_KIND.get(kind, ""), "Registered in documents.csv via blob_path"])
hdr = ["dataset_name", "azure_blob_path", "format", "row_count", "size_bytes", "sha256", "provenance", "source", "contents", "purpose_and_links"]
out = LAKE / "metadata" / "dataset_catalog.csv"
with out.open("w", newline='', encoding='utf-8') as f:
    w = csv.writer(f, lineterminator="\r\n"); w.writerow(["azure_container"] + hdr)
    for r in rows: w.writerow([CONTAINER] + r)
print(f"Wrote {out} ({len(rows)} datasets/files, container='{CONTAINER}')")
