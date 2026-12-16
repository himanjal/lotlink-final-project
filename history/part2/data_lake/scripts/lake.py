#!/usr/bin/env python3
"""Upload / list / verify the LotLink Azure Blob data lake.

Setup (once):   pip install azure-storage-blob
                export AZURE_STORAGE_CONNECTION_STRING="<from Portal > Storage account > Security + networking > Access keys>"
                (Windows PowerShell:  $env:AZURE_STORAGE_CONNECTION_STRING="...")
Usage:          python scripts/lake.py upload --dry-run      # preview only, no Azure calls
                python scripts/lake.py upload                # create PRIVATE container (if needed) and upload everything
                python scripts/lake.py list                  # list blobs (good screenshot)
                python scripts/lake.py verify                # download each blob, compare sha256 to documents.csv + catalog (evidence)
Container name defaults to lotlink-lake (override with --container). Never commit the connection string.
"""
import argparse, csv, hashlib, mimetypes, os, sys
from pathlib import Path
LAKE = Path(__file__).resolve().parent.parent / "azure_container_root"
EXCLUDE = {".DS_Store", "Thumbs.db"}

def files():
    return sorted(p for p in LAKE.rglob("*") if p.is_file() and p.name not in EXCLUDE and not p.name.startswith("."))
def blob_name(p): return str(p.relative_to(LAKE)).replace("\\", "/")
def sha(b): return hashlib.sha256(b).hexdigest()

def client(a):
    try: from azure.storage.blob import BlobServiceClient
    except ImportError: sys.exit("Run: pip install azure-storage-blob")
    cs = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
    if not cs: sys.exit("Set AZURE_STORAGE_CONNECTION_STRING first (see header of this file).")
    return BlobServiceClient.from_connection_string(cs).get_container_client(a.container)

def upload(a):
    fs = files()
    if a.dry_run:
        for p in fs: print(f"[dry-run] {blob_name(p):75s} {p.stat().st_size:>8} bytes")
        print(f"{len(fs)} files would be uploaded to container '{a.container}' (private)."); return
    from azure.storage.blob import ContentSettings
    c = client(a)
    try: c.create_container()          # default public_access=None -> PRIVATE
    except Exception as e:
        if "ContainerAlreadyExists" not in str(e): raise
    for p in fs:
        ct = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        with p.open("rb") as h: c.upload_blob(blob_name(p), h, overwrite=True, content_settings=ContentSettings(content_type=ct))
        print("uploaded", blob_name(p))
    print(f"Done: {len(fs)} blobs in private container '{a.container}'.")

def lst(a):
    c = client(a); n = 0
    for b in c.list_blobs():
        n += 1; print(f"{b.name:75s} {b.size:>8} bytes  {b.last_modified:%Y-%m-%d %H:%M:%S}Z")
    print(f"{n} blobs in '{a.container}'")

def verify(a):
    c = client(a); expected = {}
    with (LAKE / "raw/synthetic/documents.csv").open(newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f): expected[r["blob_path"]] = r["sha256"]
    with (LAKE / "metadata/dataset_catalog.csv").open(newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f): expected.setdefault(r["azure_blob_path"], r["sha256"])
    bad = 0
    print(f"{'blob_path':75s} result")
    for path, want in sorted(expected.items()):
        try: got = sha(c.get_blob_client(path).download_blob().readall())
        except Exception as e: print(f"{path:75s} MISSING ({type(e).__name__})"); bad += 1; continue
        ok = got == want; bad += (not ok); print(f"{path:75s} {'OK sha256 match' if ok else 'HASH MISMATCH'}")
    print(f"\n{len(expected)-bad}/{len(expected)} catalog & document blobs verified in Azure."); sys.exit(1 if bad else 0)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["upload", "list", "verify"]); ap.add_argument("--container", default=os.environ.get("LOTLINK_CONTAINER", "lotlink-lake"))
    ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    {"upload": upload, "list": lst, "verify": verify}[a.command](a)
