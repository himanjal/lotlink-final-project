#!/usr/bin/env python3
"""LotLink data validation (Emily). Extends the starter validate_samples.py.

Run from anywhere:   python scripts/validate_lotlink.py
Writes:              azure_container_root/metadata/validation_report.txt
Exit code 1 if any check FAILS (WARN does not fail).
Needs: Python 3.8+; openpyxl only for the optional header-vs-contract check.
"""
import csv, hashlib, sys, datetime as dt
from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parent.parent
LAKE = ROOT / "azure_container_root"
RAW = LAKE / "raw" / "synthetic"
CONTRACT = ROOT / "reference" / "LotLink_Shared_Data_Contract.xlsx"

PK = {'dealerships':'dealership_id','source_systems':'source_system_id','customers':'customer_id',
 'customer_source_records':'customer_source_record_id','vehicles':'vehicle_id','inventory_records':'inventory_id',
 'vehicle_transfers':'transfer_id','sales':'sale_id','trade_ins':'trade_in_id','service_orders':'service_order_id',
 'documents':'document_id','recall_campaigns':'recall_campaign_id','vehicle_recall_matches':'vehicle_recall_match_id'}
FK = [('source_systems','dealership_id','dealerships','dealership_id'),('customer_source_records','customer_id','customers','customer_id'),
 ('customer_source_records','source_system_id','source_systems','source_system_id'),('inventory_records','vehicle_id','vehicles','vehicle_id'),
 ('inventory_records','dealership_id','dealerships','dealership_id'),('inventory_records','source_system_id','source_systems','source_system_id'),
 ('vehicle_transfers','vehicle_id','vehicles','vehicle_id'),('vehicle_transfers','from_dealership_id','dealerships','dealership_id'),
 ('vehicle_transfers','to_dealership_id','dealerships','dealership_id'),('sales','inventory_id','inventory_records','inventory_id'),
 ('sales','customer_id','customers','customer_id'),('sales','source_system_id','source_systems','source_system_id'),
 ('trade_ins','sale_id','sales','sale_id'),('trade_ins','trade_in_vehicle_id','vehicles','vehicle_id'),
 ('service_orders','vehicle_id','vehicles','vehicle_id'),('service_orders','dealership_id','dealerships','dealership_id'),
 ('service_orders','customer_id','customers','customer_id'),('service_orders','source_system_id','source_systems','source_system_id'),
 ('documents','source_system_id','source_systems','source_system_id'),('documents','sale_id','sales','sale_id'),
 ('documents','service_order_id','service_orders','service_order_id'),('documents','vehicle_id','vehicles','vehicle_id'),
 ('recall_campaigns','source_system_id','source_systems','source_system_id'),('vehicle_recall_matches','vehicle_id','vehicles','vehicle_id'),
 ('vehicle_recall_matches','recall_campaign_id','recall_campaigns','recall_campaign_id')]

ASOF = dt.date(2026, 11, 15)
ALLOWED = {
 ('dealerships','status'): {'ACTIVE'},
 ('customers','customer_status'): {'ACTIVE','INACTIVE','MERGED'},
 ('customer_source_records','match_status'): {'MATCHED','PENDING_REVIEW'},
 ('inventory_records','inventory_status'): {'IN_STOCK','SALE_PENDING','IN_TRANSIT','TRANSFERRED','SOLD','WHOLESALED'},
 ('inventory_records','acquisition_type'): {'AUCTION','TRANSFER','TRADE_IN'},
 ('vehicle_transfers','transfer_status'): {'PLANNED','IN_TRANSIT','COMPLETED','CANCELLED'},
 ('sales','sale_status'): {'PENDING','COMPLETED','CANCELLED'},
 ('service_orders','service_status'): {'OPEN','CLOSED','CANCELLED'},
 ('vehicle_recall_matches','verification_status'): {'POTENTIAL','VERIFIED_AFFECTED','VERIFIED_NOT_AFFECTED'},
 ('vehicle_recall_matches','match_basis'): {'YEAR_MAKE_MODEL','SYNTHETIC_VIN_CHECK'},
}
results = []   # (status, check, detail)
def rec(ok, check, detail="", warn=False):
    results.append(("PASS" if ok else ("WARN" if warn else "FAIL"), check, detail))

def load():
    t = {}
    for n in PK:
        p = RAW / f"{n}.csv"
        if not p.exists():
            rec(False, f"file exists: {n}.csv", f"missing {p}"); continue
        with p.open(newline='', encoding='utf-8') as f: t[n] = list(csv.DictReader(f))
    return t

def main():
    t = load()
    if len(t) < len(PK):
        report(); return 1
    # 1. headers match the frozen data contract
    try:
        import openpyxl
        ws = openpyxl.load_workbook(CONTRACT, read_only=True)['Data Dictionary']
        spec = defaultdict(list)
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if r[0]: spec[r[0]].append(r[1])
        for n in PK:
            with (RAW/f"{n}.csv").open(newline='', encoding='utf-8') as f: hdr = next(csv.reader(f))
            rec(hdr == spec[n], f"headers match contract: {n}", "" if hdr == spec[n] else f"extra={set(hdr)-set(spec[n])} missing={set(spec[n])-set(hdr)} (or order differs)")
    except Exception as e:
        rec(False, "header-vs-contract check", f"skipped ({e})", warn=True)
    # 2. PK unique / non-empty
    for n, pk in PK.items():
        v = [r[pk] for r in t[n]]
        rec(bool(v) and all(v) and len(v) == len(set(v)), f"PK unique & non-empty: {n}.{pk}", f"{len(v)} rows")
    # 3. FK roles
    for c, fk, p, pk in FK:
        keys = {r[pk] for r in t[p]}
        bad = [r[fk] for r in t[c] if r[fk] and r[fk] not in keys]
        rec(not bad, f"FK {c}.{fk} -> {p}.{pk}", f"orphans: {sorted(set(bad))}" if bad else "")
    # 4. business rules (status-aware)
    inv = t['inventory_records']; byv = defaultdict(list)
    for i in inv: byv[i['vehicle_id']].append(i)
    invd = {i['inventory_id']: i for i in inv}
    rec(all((not i['departure_date']) or i['departure_date'] >= i['arrival_date'] for i in inv), "inventory: departure >= arrival")
    act = [i['vehicle_id'] for i in inv if not i['departure_date']]
    rec(len(act) == len(set(act)), "inventory: at most one active (open) stay per vehicle")
    ov = []
    for v, l in byv.items():
        l = sorted(l, key=lambda r: r['arrival_date'])
        for a, b in zip(l, l[1:]):
            if not a['departure_date'] or a['departure_date'] > b['arrival_date']: ov.append((v, a['inventory_id'], b['inventory_id']))
    rec(not ov, "inventory: no overlapping stays for one vehicle", str(ov) if ov else "")
    rec(all(x['from_dealership_id'] != x['to_dealership_id'] for x in t['vehicle_transfers']), "transfers: source != destination")
    bad = []
    for x in t['vehicle_transfers']:
        dep = any(i['dealership_id'] == x['from_dealership_id'] and i['departure_date'] == x['transfer_date'] for i in byv[x['vehicle_id']])
        arr = any(i['dealership_id'] == x['to_dealership_id'] and i['arrival_date'] == x['transfer_date'] for i in byv[x['vehicle_id']])
        stt = x['transfer_status']
        ok = (dep and arr) if stt == 'COMPLETED' else (dep and not arr) if stt == 'IN_TRANSIT' else (not dep and not arr)  # REQUESTED / CANCELLED change no inventory
        if not ok: bad.append((x['transfer_id'], stt))
    rec(not bad, "transfers: inventory rows agree with transfer_status (COMPLETED=out+in, IN_TRANSIT=out only, PLANNED/CANCELLED=none)", str(bad) if bad else "")
    bad = [s['sale_id'] for s in t['sales'] if not (invd[s['inventory_id']]['arrival_date'] <= s['sale_date'] <= (invd[s['inventory_id']]['departure_date'] if s['sale_status'] == 'COMPLETED' else '9999'))]
    rec(not bad, "sales: sale_date falls inside the inventory stay", str(bad) if bad else "")
    comp = {s['inventory_id'] for s in t['sales'] if s['sale_status'] == 'COMPLETED'}
    bad = [s['sale_id'] for s in t['sales'] if s['sale_status'] == 'COMPLETED' and not (invd[s['inventory_id']]['inventory_status'] == 'SOLD' and invd[s['inventory_id']]['departure_date'] == s['sale_date'])]
    rec(not bad, "sales: COMPLETED sale <-> stay is SOLD with departure = sale_date", str(bad) if bad else "")
    bad = [i['inventory_id'] for i in inv if (i['inventory_status'] == 'SOLD') != (i['inventory_id'] in comp)]
    rec(not bad, "inventory: SOLD exactly when a COMPLETED sale exists", str(bad) if bad else "")
    pend = {s['inventory_id'] for s in t['sales'] if s['sale_status'] == 'PENDING'}
    bad = [i['inventory_id'] for i in inv if (i['inventory_status'] == 'SALE_PENDING') != (i['inventory_id'] in pend)]
    rec(not bad, "inventory: SALE_PENDING exactly when a PENDING sale exists", str(bad) if bad else "")
    rec(all(i['departure_date'] for i in inv if i['inventory_status'] in ('SOLD', 'WHOLESALED', 'TRANSFERRED', 'IN_TRANSIT')) and not any(i['departure_date'] for i in inv if i['inventory_status'] in ('IN_STOCK', 'SALE_PENDING')), "inventory: departure_date present iff stay has ended/left")
    cnt = Counter(s['inventory_id'] for s in t['sales'] if s['sale_status'] != 'CANCELLED')
    rec(all(v == 1 for v in cnt.values()), "sales: at most one live (non-cancelled) sale per stay")
    # vocabularies: transfer/sale/service/customer/verification values CONFIRMED by James (Nov 18); the rest are our proposals
    for (tb, col), allowed in ALLOWED.items():
        used = {r[col] for r in t[tb]}
        rec(used <= allowed, f"vocabulary: {tb}.{col} uses only proposed values", f"unexpected {sorted(used - allowed)}" if used - allowed else "")
        rec(allowed <= used, f"coverage: every proposed {tb}.{col} value has an example row", f"unused: {sorted(allowed - used)}" if allowed - used else "", warn=True)
    # aging (as-of export date)
    ages = [(ASOF - dt.date.fromisoformat(i['arrival_date'])).days for i in inv if i['inventory_status'] in ('IN_STOCK', 'SALE_PENDING')]
    rec(max(ages) <= 365, "timeline: no active unit older than 365 days at the as-of date (2026-11-15)", f"oldest {max(ages)} d, median {sorted(ages)[len(ages)//2]} d, n={len(ages)}")
    rec(max(max(i['arrival_date'], i['departure_date'] or '') for i in inv) <= str(ASOF) and max(r['opened_on'] for r in t['service_orders']) <= str(ASOF), "timeline: no event dated after the as-of date")
    # 5. service-order realism and ownership
    bad, fast = [], []
    for v in {r['vehicle_id'] for r in t['service_orders']}:
        s = sorted([r for r in t['service_orders'] if r['vehicle_id'] == v], key=lambda r: (r['opened_on'], int(r['service_order_id'])))
        for a, b in zip(s, s[1:]):
            d = max(1, (dt.date.fromisoformat(b['opened_on']) - dt.date.fromisoformat(a['opened_on'])).days)
            diff = int(b['odometer_miles']) - int(a['odometer_miles'])
            if diff < 0: bad.append((v, a['service_order_id'], b['service_order_id']))
            elif diff / d > 150: fast.append((v, a['service_order_id'], b['service_order_id']))
    rec(not bad, "service_orders: odometer never decreases per vehicle (by date)", str(bad) if bad else "")
    rec(not fast, "service_orders: odometer growth <= 150 mi/day", str(fast) if fast else "")
    buyer = {invd[s['inventory_id']]['vehicle_id']: s for s in t['sales'] if s['sale_status'] == 'COMPLETED'}
    noown = [r['service_order_id'] for r in t['service_orders'] if r['vehicle_id'] not in buyer]
    rec(not noown, "service_orders: every serviced vehicle has a COMPLETED sale (no customer service on unsold stock)", str(noown) if noown else "")
    mism = [r['service_order_id'] for r in t['service_orders'] if r['vehicle_id'] in buyer and buyer[r['vehicle_id']]['customer_id'] != r['customer_id']]
    rec(not mism, "service_orders: customer_id = buyer of the vehicle (ownership rule)", str(mism) if mism else "")
    early = [r['service_order_id'] for r in t['service_orders'] if r['vehicle_id'] in buyer and r['opened_on'] < buyer[r['vehicle_id']]['sale_date']]
    rec(not early, "service_orders: opened on/after the sale date", str(early) if early else "")
    rec(all((r['closed_on'] != '') == (r['service_status'] == 'CLOSED') for r in t['service_orders']) and all(not r['closed_on'] or r['closed_on'] >= r['opened_on'] for r in t['service_orders']), "service_orders: closed_on present iff CLOSED, and >= opened_on")
    # 6. documents <-> files
    bad_t, miss, hashbad = [], [], []
    for d in t['documents']:
        if sum(bool(d[k]) for k in ('sale_id', 'service_order_id', 'vehicle_id')) != 1: bad_t.append(d['document_id'])
        p = LAKE / d['blob_path']
        if not p.exists(): miss.append(d['blob_path'])
        elif hashlib.sha256(p.read_bytes()).hexdigest() != d['sha256']: hashbad.append(d['blob_path'])
    rec(not bad_t, "documents: exactly one of sale/service_order/vehicle set", str(bad_t) if bad_t else "")
    rec(not miss, "documents: every blob_path exists in container layout", str(miss) if miss else f"{len(t['documents'])} paths")
    rec(not hashbad, "documents: sha256 matches file bytes", str(hashbad) if hashbad else "")
    on_disk = {str(p.relative_to(LAKE)).replace('\\', '/') for p in (LAKE / 'unstructured').rglob('*') if p.is_file()}
    orphans = on_disk - {d['blob_path'] for d in t['documents']}
    rec(not orphans, "unstructured files all registered in documents.csv", str(sorted(orphans)) if orphans else "", warn=True)
    # 7. recall handling
    rc = {r['recall_campaign_id']: r for r in t['recall_campaigns']}; vh = {v['vehicle_id']: v for v in t['vehicles']}
    badr = [m['vehicle_recall_match_id'] for m in t['vehicle_recall_matches'] if (m['match_basis'] == 'YEAR_MAKE_MODEL') != (m['verification_status'] == 'POTENTIAL')]
    rec(not badr, "recall matches: a year/make/model match is only ever POTENTIAL; verified statuses need a VIN-level basis", str(badr) if badr else "")
    badr = [m['vehicle_recall_match_id'] for m in t['vehicle_recall_matches'] if m['verification_status'] != 'POTENTIAL' and 'FICTIONAL' not in m['notes']]
    rec(not badr, "recall matches: verified examples are labeled FICTIONAL (never presented as NHTSA)", str(badr) if badr else "")
    rec(all(r['is_synthetic'] == 'True' and r['campaign_number'].startswith('DEMO-') for r in rc.values()), "recall campaigns: labeled synthetic / DEMO-")
    badm = [m['vehicle_recall_match_id'] for m in t['vehicle_recall_matches'] if not (
        vh[m['vehicle_id']]['make'] == rc[m['recall_campaign_id']]['make'] and vh[m['vehicle_id']]['model'] == rc[m['recall_campaign_id']]['model'] and
        int(rc[m['recall_campaign_id']]['model_year_start']) <= int(vh[m['vehicle_id']]['model_year']) <= int(rc[m['recall_campaign_id']]['model_year_end']))]
    rec(not badm, "recall matches: vehicle really fits campaign make/model/year", str(badm) if badm else "")
    pairs = [(m['vehicle_id'], m['recall_campaign_id']) for m in t['vehicle_recall_matches']]
    rec(len(pairs) == len(set(pairs)), "recall matches: no repeated vehicle/campaign pair")
    curv = {i['vehicle_id'] for i in inv if i['inventory_status'] in ('IN_STOCK', 'SALE_PENDING', 'IN_TRANSIT')}
    rec(len({m['vehicle_id'] for m in t['vehicle_recall_matches']} & curv) >= 2, "recall matches: current-inventory vehicles are screened (supports the DIKW example)", f"{len({m['vehicle_id'] for m in t['vehicle_recall_matches']} & curv)} current vehicles flagged")
    # 8. synthetic-data hygiene
    vins = [v['vin'] for v in t['vehicles']]
    rec(len(vins) == len(set(vins)) and all(len(v) == 17 for v in vins), "vehicles: VINs unique, 17 chars")
    rec(all(v.startswith('ZZZ') for v in vins), "vehicles: all VINs are obviously synthetic (ZZZ prefix)")
    emails = [r['raw_email'] for r in t['customer_source_records'] if r['raw_email']]
    rec(all(e.endswith('@example.test') for e in emails), "customer emails use reserved example.test domain")
    # 9. coverage of the showcase scenario (vehicle 8)
    v8 = byv['8']; sv = [s for s in t['service_orders'] if s['vehicle_id'] == '8']
    rec(len(v8) >= 2 and any(x['vehicle_id'] == '8' for x in t['vehicle_transfers']) and any(s['customer_id'] == '1' and invd[s['inventory_id']]['vehicle_id'] == '8' for s in t['sales']) and {'2', '3'} <= {s['dealership_id'] for s in sv},
        "showcase scenario: vehicle 8 transfer + sale to customer 1 + service at LOT-B and LOT-C")
    n_multi = sum(len(v) > 1 for v in byv.values())
    rec(n_multi >= 1, "coverage: vehicles with multiple inventory stays", f"{n_multi} vehicles")
    cats = Counter(r['dealership_id'] for r in t['service_orders'])
    rec(len(cats) >= 2, "coverage: service in more than one dealership", str(dict(cats)))
    return report()

def report():
    cnt = Counter(s for s, _, _ in results)
    lines = [f"LotLink validation report - generated {dt.datetime.now().isoformat(timespec='seconds')}", f"Container layout checked: {LAKE}", ""]
    for s, c, d in results: lines.append(f"[{s}] {c}" + (f"  -- {d}" if d else ""))
    lines += ["", f"SUMMARY: {cnt['PASS']} pass, {cnt['WARN']} warn, {cnt['FAIL']} fail"]
    out = "\n".join(lines); print(out)
    (LAKE / "metadata").mkdir(exist_ok=True); (LAKE / "metadata" / "validation_report.txt").write_text(out + "\n", encoding="utf-8")
    return 1 if cnt['FAIL'] else 0

if __name__ == "__main__":
    sys.exit(main())
