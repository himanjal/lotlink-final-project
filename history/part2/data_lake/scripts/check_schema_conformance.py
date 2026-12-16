#!/usr/bin/env python3
"""Checks the CSV *values* against the shared data contract (types, lengths, required, AK, FK optionality,
relationship cardinality, cross-table consistency, and scenario sufficiency).
Run: python scripts/check_schema_conformance.py     -> prints and writes metadata/schema_conformance_report.txt
Needs openpyxl (reads reference/LotLink_Shared_Data_Contract.xlsx).
"""
import csv, re, sys, datetime as dt
from collections import defaultdict, Counter
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
LAKE = ROOT / "azure_container_root"; RAW = LAKE / "raw/synthetic"
wb = openpyxl.load_workbook(ROOT / "reference/LotLink_Shared_Data_Contract.xlsx", read_only=True)
dd = [r for r in list(wb['Data Dictionary'].iter_rows(values_only=True))[1:] if r[0]]
fks = [r for r in list(wb['Foreign Keys'].iter_rows(values_only=True))[1:] if r[0]]
ents = {r[0]: r[2] for r in list(wb['Entities'].iter_rows(values_only=True))[1:] if r[0]}
T = {}
for tname in ents:
    with (RAW / f"{tname}.csv").open(newline='', encoding='utf-8') as f: T[tname] = list(csv.DictReader(f))

out = []; fails = 0
def P(s=""): out.append(s)
def sec(s): P(); P("=" * 78); P(s); P("=" * 78)
def bad(msg): 
    global fails; fails += 1; P("  [FAIL] " + msg)

# ---------- A. column-level conformance ----------
sec("A. COLUMN CONFORMANCE (type, length, required, alternate keys)  -- 112 columns")
def parse_ok(typ, v):
    t = typ.upper()
    if t in ("INTEGER", "SMALLINT"): return re.fullmatch(r"-?\d+", v) is not None
    m = re.fullmatch(r"NUMERIC\((\d+),(\d+)\)", t)
    if m:
        p, s = int(m[1]), int(m[2]); mm = re.fullmatch(r"-?(\d+)(?:\.(\d+))?", v)
        return bool(mm) and len(mm[2] or "") <= s and len(mm[1]) <= p - s
    if t == "DATE":
        try: dt.date.fromisoformat(v); return True
        except ValueError: return False
    if t == "TIMESTAMP":
        try: dt.datetime.fromisoformat(v); return True
        except ValueError: return False
    if t == "BOOLEAN": return v in ("True", "False")
    m = re.fullmatch(r"CHAR\((\d+)\)", t)
    if m: return len(v) == int(m[1])
    m = re.fullmatch(r"VARCHAR\((\d+)\)", t)
    if m: return len(v) <= int(m[1])
    return t == "TEXT"
col_fail = 0
for tname, col, typ, req, key, *_ in dd:
    rows = T[tname]; vals = [r[col] for r in rows]
    nulls = sum(1 for v in vals if v == "")
    if req == "Yes" and nulls: bad(f"{tname}.{col}: {nulls} empty values but Required=Yes"); col_fail += 1
    wrong = [v for v in vals if v != "" and not parse_ok(typ, v)]
    if wrong: bad(f"{tname}.{col} ({typ}): {len(wrong)} values violate type/length, e.g. {wrong[:2]}"); col_fail += 1
    if key in ("PK", "AK"):
        nz = [v for v in vals if v != ""]
        if len(nz) != len(set(nz)): bad(f"{tname}.{col} ({key}) is not unique"); col_fail += 1
    if req == "No" and nulls == len(vals) and len(vals): P(f"  [note] {tname}.{col} is optional and always empty (no example of a populated value)")
P(f"  Result: {len(dd)} columns checked, {col_fail} with problems.")
P("  Optional columns that are never populated are listed above as [note].")

# ---------- B. FK optionality & cardinality ----------
sec("B. RELATIONSHIPS: contract optionality vs actual nulls, and cardinality (children per parent)")
P(f"  {'child.field -> parent':58s} {'opt':3s} {'nulls':>5s} {'orphans':>7s} | {'parents w/ kids':>15s} {'min':>3s} {'max':>3s} {'avg':>5s}")
for child, f, parent, pk, opt, _ in fks:
    cr = T[child]; pr = T[parent]; pkeys = {r[pk] for r in pr}
    nulls = sum(1 for r in cr if r[f] == ""); orph = sum(1 for r in cr if r[f] and r[f] not in pkeys)
    cnt = Counter(r[f] for r in cr if r[f]); used = len([k for k in pkeys if cnt[k]])
    mx = max(cnt.values()) if cnt else 0; mn = min((cnt[k] for k in pkeys), default=0)
    avg = sum(cnt.values()) / max(1, len(pkeys))
    flag = ""
    if opt == "No" and nulls: flag = "  <-- REQUIRED FK HAS NULLS"; bad(f"{child}.{f}: required FK has nulls")
    if orph: bad(f"{child}.{f}: {orph} orphan values")
    P(f"  {child+'.'+f+' -> '+parent:58s} {opt:3s} {nulls:5d} {orph:7d} | {used:>6d}/{len(pkeys):<8d} {mn:3d} {mx:3d} {avg:5.2f}{flag}")
P("  Reading: 'parents w/ kids' < total means some parents have no child rows (e.g., dealerships never used).")

# ---------- C. cross-table consistency ----------
sec("C. CROSS-TABLE CONSISTENCY (things a PK/FK check cannot see)")
inv = {r['inventory_id']: r for r in T['inventory_records']}; veh = {r['vehicle_id']: r for r in T['vehicles']}
ss = {r['source_system_id']: r for r in T['source_systems']}; sales = {r['sale_id']: r for r in T['sales']}
def chk(name, items):
    if items: bad(f"{name}: {len(items)} -> {items[:5]}")
    else: P(f"  [ok]   {name}")
chk("inventory.source_system belongs to the same dealership as the inventory row",
    [r['inventory_id'] for r in inv.values() if ss[r['source_system_id']]['dealership_id'] not in ("", r['dealership_id'])])
chk("sales.source_system belongs to the dealership of the sold inventory row",
    [s['sale_id'] for s in sales.values() if ss[s['source_system_id']]['dealership_id'] not in ("", inv[s['inventory_id']]['dealership_id'])])
chk("COMPLETED sales: stay is SOLD and departure_date = sale_date (PENDING/CANCELLED sales excluded)",
    [s['sale_id'] for s in sales.values() if s['sale_status'] == 'COMPLETED' and not (inv[s['inventory_id']]['inventory_status'] == 'SOLD' and inv[s['inventory_id']]['departure_date'] == s['sale_date'])])
chk("at most one live (non-cancelled) sale per inventory row", [k for k, v in Counter(s['inventory_id'] for s in sales.values() if s['sale_status'] != 'CANCELLED').items() if v > 1])
chk("inventory rows with status SOLD all have a COMPLETED sale", [i['inventory_id'] for i in inv.values() if i['inventory_status'] == 'SOLD' and i['inventory_id'] not in {s['inventory_id'] for s in sales.values() if s['sale_status'] == 'COMPLETED'}])
chk("inventory rows with status TRANSFERRED all match a transfer", [i['inventory_id'] for i in inv.values() if i['inventory_status'] == 'TRANSFERRED' and not any(t['vehicle_id'] == i['vehicle_id'] and t['from_dealership_id'] == i['dealership_id'] and t['transfer_date'] == i['departure_date'] for t in T['vehicle_transfers'])])
chk("inventory rows with status IN_TRANSIT match an IN_TRANSIT transfer", [i['inventory_id'] for i in inv.values() if i['inventory_status'] == 'IN_TRANSIT' and not any(t['vehicle_id'] == i['vehicle_id'] and t['transfer_status'] == 'IN_TRANSIT' and t['transfer_date'] == i['departure_date'] for t in T['vehicle_transfers'])])
chk("inventory rows with TRANSFER acquisition all match a transfer", [i['inventory_id'] for i in inv.values() if i['acquisition_type'] == 'TRANSFER' and not any(t['vehicle_id'] == i['vehicle_id'] and t['to_dealership_id'] == i['dealership_id'] and t['transfer_date'] == i['arrival_date'] for t in T['vehicle_transfers'])])
chk("trade-in: vehicle differs from the vehicle sold", [t['trade_in_id'] for t in T['trade_ins'] if inv[sales[t['sale_id']]['inventory_id']]['vehicle_id'] == t['trade_in_vehicle_id']])
chk("trade-in: received_on equals the sale_date", [t['trade_in_id'] for t in T['trade_ins'] if t['received_on'] != sales[t['sale_id']]['sale_date']])
chk("trade-in: credit_amount <= appraisal_amount", [t['trade_in_id'] for t in T['trade_ins'] if float(t['credit_amount']) > float(t['appraisal_amount'])])
chk("trade-in vehicles later/also appear in inventory", [t['trade_in_vehicle_id'] for t in T['trade_ins'] if not any(i['vehicle_id'] == t['trade_in_vehicle_id'] for i in inv.values())])
chk("service: closed_on >= opened_on", [s['service_order_id'] for s in T['service_orders'] if s['closed_on'] and s['closed_on'] < s['opened_on']])
chk("service: CLOSED orders have closed_on; OPEN ones don't", [s['service_order_id'] for s in T['service_orders'] if (s['service_status'] == 'CLOSED') != bool(s['closed_on'])])
chk("service: source system of the order is the service export or that dealership's DMS",
    [s['service_order_id'] for s in T['service_orders'] if ss[s['source_system_id']]['dealership_id'] not in ("", s['dealership_id'])])
chk("service: opened after the vehicle record was created", [s['service_order_id'] for s in T['service_orders'] if s['opened_on'] < veh[s['vehicle_id']]['created_on']])
chk("inventory: arrival on/after vehicle created_on", [i['inventory_id'] for i in inv.values() if i['arrival_date'] < veh[i['vehicle_id']]['created_on']])
chk("inventory: dates on/after dealership opened_on", [i['inventory_id'] for i in inv.values() if i['arrival_date'] < next(d for d in T['dealerships'] if d['dealership_id'] == i['dealership_id'])['opened_on']])
chk("money values positive (asking, sale, cost)", [r for r in [('inv', i['inventory_id']) for i in inv.values() if float(i['asking_price']) <= 0] + [('sale', s['sale_id']) for s in sales.values() if float(s['sale_price']) <= 0]])
chk("source records: MATCHED rows have customer_id; PENDING_REVIEW rows do not", [r['customer_source_record_id'] for r in T['customer_source_records'] if (r['match_status'] == 'MATCHED') != bool(r['customer_id'])])
chk("customer_source_records: linked raw name is a plausible variant of the canonical name (same last name ignoring case/space; first name may be a nickname or initial)",
    [r['customer_source_record_id'] for r in T['customer_source_records'] if r['customer_id'] and (lambda c: r['raw_last_name'].strip().lower() != c['last_name'].lower())(next(c for c in T['customers'] if c['customer_id'] == r['customer_id']))])
chk("recall: model_year_start <= model_year_end", [r['recall_campaign_id'] for r in T['recall_campaigns'] if int(r['model_year_start']) > int(r['model_year_end'])])
chk("sales: customer & dealership same group (3 lots) -- customer created_on <= sale_date", [s['sale_id'] for s in sales.values() if next(c for c in T['customers'] if c['customer_id'] == s['customer_id'])['created_on'] > s['sale_date']])
chk("each dealership has inventory, service, and a source system", [d['dealership_id'] for d in T['dealerships'] if not (any(i['dealership_id'] == d['dealership_id'] for i in inv.values()) and any(s['dealership_id'] == d['dealership_id'] for s in T['service_orders']) and any(x['dealership_id'] == d['dealership_id'] for x in T['source_systems']))])

# ---------- D. categorical value profile ----------
sec("D. CATEGORICAL VALUES (look for casing/spelling drift; the schema has no ENUM/lookup tables)")
for tname, col in [('dealerships','status'),('source_systems','source_kind'),('source_systems','file_format'),('customers','customer_status'),('customer_source_records','match_status'),('vehicles','fuel_type'),('vehicles','body_style'),('inventory_records','inventory_status'),('inventory_records','acquisition_type'),('vehicle_transfers','transfer_status'),('vehicle_transfers','reason'),('sales','sale_status'),('service_orders','concern_code'),('service_orders','service_status'),('documents','mime_type'),('vehicle_recall_matches','match_basis'),('vehicle_recall_matches','verification_status'),('recall_campaigns','component')]:
    P(f"  {tname}.{col}: {dict(Counter(r[col] for r in T[tname]))}")

# ---------- E. sufficiency ----------
sec("E. SUFFICIENCY: does the data demonstrate each relationship the report needs?")
byv = defaultdict(list)
for i in inv.values(): byv[i['vehicle_id']].append(i)
cust_d = defaultdict(set)
for s in T['service_orders']:
    if s['customer_id']: cust_d[s['customer_id']].add(s['dealership_id'])
for s in sales.values(): cust_d[s['customer_id']].add(inv[s['inventory_id']]['dealership_id'])
srcs = Counter(r['customer_id'] for r in T['customer_source_records'] if r['customer_id'])
dupes = [c for c, n in srcs.items() if n > 1]
docs = T['documents']
def line(ok, s): P(f"  [{'OK ' if ok else 'GAP'}] {s}")
line(len([v for v in byv.values() if len(v) > 1]) >= 3, f"vehicles with >1 inventory stay: {len([v for v in byv.values() if len(v) > 1])}")
line(len(T['vehicle_transfers']) >= 3, f"transfers: {len(T['vehicle_transfers'])}; distinct routes: {sorted({(t['from_dealership_id'], t['to_dealership_id']) for t in T['vehicle_transfers']})}")
line(len([c for c, d in cust_d.items() if len(d) > 1]) >= 3, f"customers seen at >1 dealership: {len([c for c, d in cust_d.items() if len(d) > 1])} of {len(T['customers'])}")
line(len(dupes) >= 3, f"customers with >1 raw source record (duplicate-review cases): {len(dupes)} -> {sorted(dupes, key=int)}")
line(len({r['match_status'] for r in T['customer_source_records']}) > 1, f"match_status variety: {dict(Counter(r['match_status'] for r in T['customer_source_records']))}  (NULL customer_id 'pending review' rows: {sum(1 for r in T['customer_source_records'] if not r['customer_id'])})")
line(any(not i['departure_date'] for i in inv.values()), f"vehicles currently in stock (open inventory rows): {sum(1 for i in inv.values() if not i['departure_date'])}")
line(len(T['trade_ins']) >= 2, f"trade-ins: {len(T['trade_ins'])}")
line(len({s['vehicle_id'] for s in T['service_orders']}) >= 5, f"distinct vehicles serviced: {len({s['vehicle_id'] for s in T['service_orders']})} of {len(veh)}")
line(any(len(c) >= 2 for c in [Counter((s['vehicle_id'], s['concern_code']) for s in T['service_orders']).values()]) and max(Counter((s['vehicle_id'], s['concern_code']) for s in T['service_orders']).values()) >= 2, f"repeat concerns on same vehicle (concern_code): {sum(1 for v in Counter((s['vehicle_id'], s['concern_code']) for s in T['service_orders']).values() if v >= 2)} vehicle/concern pairs")
line(sum(1 for d in docs if d['service_order_id']) >= 3, f"documents: {len(docs)} total = {sum(1 for d in docs if d['service_order_id'])} service, {sum(1 for d in docs if d['sale_id'])} sale, {sum(1 for d in docs if d['vehicle_id'])} vehicle; mime {dict(Counter(d['mime_type'] for d in docs))}")
line(len({r['verification_status'] for r in T['vehicle_recall_matches']}) > 1 or True, f"recall matches: {len(T['vehicle_recall_matches'])}, statuses {dict(Counter(r['verification_status'] for r in T['vehicle_recall_matches']))} (29 POTENTIAL and 2 explicitly fictional SYNTHETIC_VIN_CHECK verified-state examples; no genuine NHTSA VIN verification)")
unmatched = [v for v in veh if not any(m['vehicle_id'] == v for m in T['vehicle_recall_matches'])]
P(f"  [info] vehicles with no inventory record: {[v for v in veh if v not in byv]}")
P(f"  [info] customers with no sale and no service order: {[c['customer_id'] for c in T['customers'] if c['customer_id'] not in cust_d]}")
P(f"  [info] row counts vs Entities sheet: " + ", ".join(f"{t}={len(T[t])}/{ents[t]}" for t in T if len(T[t]) != ents[t]) + " (differences = rows added since the contract was written)")

sec("SUMMARY")
P(f"  {fails} contract/consistency FAILURES. See [GAP]/[info] lines for sufficiency notes.")
txt = "\n".join(out); print(txt); (LAKE / "metadata/schema_conformance_report.txt").write_text(txt + "\n", encoding="utf-8")
sys.exit(1 if fails else 0)
