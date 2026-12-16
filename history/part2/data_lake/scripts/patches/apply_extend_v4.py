#!/usr/bin/env python3
"""ONE-TIME patch (Nov 18, night): second, larger extension (~+50%). Same rules as v3. DO NOT RE-RUN.
Pre-extension copies: reference/pre_v4_snapshot/. Row log: docs/fixes_v4_log.csv.
Order: customers/vehicles -> inventory + transfers -> sales + trade-ins -> service orders -> raw customer records -> documents -> recall matches.
Every new row takes its foreign keys from rows that already exist; headers, existing IDs, statuses and the 2026-11-15 as-of date are unchanged.
"""
import csv, random, hashlib, datetime as dt
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; LAKE = ROOT / "azure_container_root"; RAW = LAKE / "raw/synthetic"
if (ROOT / "docs/fixes_v4_log.csv").exists(): raise SystemExit("v4 already applied - refusing to run twice")
ASOF = dt.date(2026, 11, 15); CUT = dt.date(2026, 11, 5); D = dt.date.fromisoformat; td = dt.timedelta; DT = dt.date; rng = random.Random(20261119)
def rd(n): return list(csv.DictReader((RAW / f"{n}.csv").open(newline='', encoding='utf-8')))
def wr(n, rows):
    f = list(rows[0].keys())
    with (RAW / f"{n}.csv").open('w', newline='', encoding='utf-8') as h:
        w = csv.DictWriter(h, fieldnames=f, lineterminator='\r\n'); w.writeheader(); w.writerows(rows)
def rdate(a, b): return a + td(days=rng.randint(0, (b - a).days))
NAMES = ['dealerships','source_systems','customers','customer_source_records','vehicles','inventory_records','vehicle_transfers','sales','trade_ins','service_orders','documents','recall_campaigns','vehicle_recall_matches']
T = {n: rd(n) for n in NAMES}; log = []
def L(t, k, a, d=""): log.append((t, k, a, d))
inv = {r['inventory_id']: r for r in T['inventory_records']}; veh = {r['vehicle_id']: r for r in T['vehicles']}
tmpl = defaultdict(list)
for v in T['vehicles']: tmpl[(v['make'], v['model'])].append(v)
COMBOS = sorted(tmpl)
nxt = {n: max(int(r[list(r.keys())[0]]) for r in T[n]) + 1 for n in ('customers','vehicles','inventory_records','vehicle_transfers','sales','trade_ins','service_orders','customer_source_records','documents','vehicle_recall_matches')}
FIRST_NEW_VEH = nxt['vehicles']
def mkveh(arrival, years=(2018, 2024)):
    make, model = rng.choice(COMBOS); yr = rng.randint(*years); t = rng.choice(tmpl[(make, model)]); vid = nxt['vehicles']; nxt['vehicles'] += 1
    r = {'vehicle_id': str(vid), 'vin': f"ZZZ{vid:014d}", 'make': make, 'model': model, 'model_year': str(yr), 'trim': t['trim'], 'body_style': t['body_style'], 'fuel_type': t['fuel_type'], 'created_on': str(arrival - td(days=rng.randint(2, 3)))}
    T['vehicles'].append(r); veh[r['vehicle_id']] = r; L('vehicles', vid, 'new vehicle', f"{yr} {make} {model} {r['vin']}"); return r
def mkinv(vid, dl, arr, dep, status, acq, cost, ask):
    iid = nxt['inventory_records']; nxt['inventory_records'] += 1
    r = {'inventory_id': str(iid), 'vehicle_id': vid, 'dealership_id': dl, 'source_system_id': dl, 'arrival_date': str(arr), 'departure_date': str(dep) if dep else '', 'inventory_status': status, 'acquisition_type': acq, 'acquisition_cost': f"{cost}.00", 'asking_price': f"{ask}.00"}
    T['inventory_records'].append(r); inv[str(iid)] = r; L('inventory_records', iid, 'new stay', f"vehicle {vid} @L{dl} {arr}->{dep or 'open'} {status}"); return r
def asking(): a = rng.randint(14000, 29500); return a, int(a * rng.uniform(.82, .90))
sales_plan = []; late_inv = []
# 3 transfer chains (AUCTION at A -> TRANSFER to B -> sold)
for _ in range(3):
    d1, d2 = rng.sample('123', 2); a1 = rdate(DT(2025, 11, 3), DT(2026, 4, 30)); tdate = a1 + td(days=rng.randint(28, 60)); sd = min(tdate + td(days=rng.randint(30, 90)), DT(2026, 10, 31))
    v = mkveh(a1); ask, cost = asking()
    mkinv(v['vehicle_id'], d1, a1, tdate, 'TRANSFERRED', 'AUCTION', cost, ask); s2 = mkinv(v['vehicle_id'], d2, tdate, None, 'IN_STOCK', 'TRANSFER', cost, ask)
    T['vehicle_transfers'].append({'transfer_id': str(nxt['vehicle_transfers']), 'vehicle_id': v['vehicle_id'], 'from_dealership_id': d1, 'to_dealership_id': d2, 'transfer_date': str(tdate), 'reason': rng.choice(['Inventory balancing', 'Customer request', 'Inventory balancing']), 'transfer_status': 'COMPLETED'})
    L('vehicle_transfers', nxt['vehicle_transfers'], 'new transfer', f"vehicle {v['vehicle_id']} L{d1}->L{d2} {tdate}"); nxt['vehicle_transfers'] += 1; sales_plan.append((s2, sd))
# 12 ordinary single-stay sales + 3 late ones that will carry trade-ins
for k in range(15):
    late = k >= 12
    arr = rdate(DT(2026, 5, 20), DT(2026, 8, 10)) if late else rdate(DT(2025, 11, 3), DT(2026, 8, 20))
    sd = min(arr + td(days=rng.randint(35, 100) if late else rng.randint(25, 120)), DT(2026, 11, 10)); sd = max(sd, arr + td(days=3))
    v = mkveh(arr); ask, cost = asking(); r = mkinv(v['vehicle_id'], rng.choice('123'), arr, None, 'IN_STOCK', 'AUCTION', cost, ask); sales_plan.append((r, sd))
    if late: late_inv.append(r['inventory_id'])
# 8 new in-stock units
for k in range(8):
    arr = rdate(DT(2026, 8, 1), DT(2026, 11, 12)); v = mkveh(arr, (2020, 2024)); ask, cost = asking(); mkinv(v['vehicle_id'], '123'[k % 3], arr, None, 'IN_STOCK', 'AUCTION', cost, ask)
# 4 existing in-stock units are sold too
has_sale = {s['inventory_id'] for s in T['sales']}
elig = sorted([i for i in inv.values() if i['inventory_status'] == 'IN_STOCK' and i['inventory_id'] not in has_sale and i['arrival_date'] >= '2026-06-01' and int(i['vehicle_id']) < FIRST_NEW_VEH], key=lambda r: (r['arrival_date'], int(r['inventory_id'])))
for i in elig[:4]:
    a = D(i['arrival_date']); sd = min(a + td(days=rng.randint(14, 50)), DT(2026, 11, 12)); assert sd >= a + td(days=2); sales_plan.append((i, sd))
# customers + sales
FN = ['Tatum','Marlowe','Ellis','Remy','Kendall','Frankie','Oakley','Lane','Shiloh','Arden','Briar','Cleo','Emery','Gray','Indigo','Jules','Kit','Lux','Monroe','Nova','Orion','Phoenix','Rory','Sutton']
LN = ['Bishop','Castillo','Dalton','Ellison','Fleming','Griffin','Hammond','Ibarra','Jennings','Keller','Lowe','Mendez','Norris','Ochoa','Pruitt','Quincy','Rhodes','Salazar','Tran','Underwood','Vargas','Whitaker','Yates','Zimmer']
existing_last = {c['last_name'] for c in T['customers']}; assert not existing_last & set(LN)
sales_plan.sort(key=lambda x: (x[1], int(x[0]['inventory_id']))); assert len(sales_plan) <= len(FN)
newsales = []; late_sales = []
for k, (i, sd) in enumerate(sales_plan):
    cid = nxt['customers']; nxt['customers'] += 1; fn, ln = FN[k], LN[k]
    T['customers'].append({'customer_id': str(cid), 'first_name': fn, 'last_name': ln, 'email': f"{fn.lower()}.{ln.lower()}@example.test", 'phone': f"555-{1000+cid}", 'created_on': str(min(DT(2025, 11, 24) + td(days=6 * k), sd - td(days=7))), 'customer_status': 'ACTIVE'}); L('customers', cid, 'new customer', f"{fn} {ln}")
    price = int(float(i['asking_price']) * rng.uniform(.94, .99)); sid = nxt['sales']; nxt['sales'] += 1
    s = {'sale_id': str(sid), 'inventory_id': i['inventory_id'], 'customer_id': str(cid), 'source_system_id': i['dealership_id'], 'sale_date': str(sd), 'sale_price': f"{price}.00", 'sale_status': 'COMPLETED'}
    assert i['arrival_date'] <= s['sale_date']; T['sales'].append(s); newsales.append(s)
    if i['inventory_id'] in late_inv: late_sales.append(s)
    i['inventory_status'] = 'SOLD'; i['departure_date'] = s['sale_date']; L('sales', sid, 'new sale', f"inv {i['inventory_id']} vehicle {i['vehicle_id']} -> customer {cid} {sd}"); L('inventory_records', i['inventory_id'], 'status -> SOLD', s['sale_date'])
# 3 trade-ins on the late sales
for s in late_sales:
    sd = D(s['sale_date']); v = mkveh(sd, (2018, 2020)); app = rng.randint(6000, 9500); cr = app - rng.choice([300, 350, 400])
    mkinv(v['vehicle_id'], inv[s['inventory_id']]['dealership_id'], sd, None, 'IN_STOCK', 'TRADE_IN', cr, app + rng.randint(1500, 2500))
    T['trade_ins'].append({'trade_in_id': str(nxt['trade_ins']), 'sale_id': s['sale_id'], 'trade_in_vehicle_id': v['vehicle_id'], 'appraisal_amount': f"{app}.00", 'credit_amount': f"{cr}.00", 'received_on': s['sale_date']}); L('trade_ins', nxt['trade_ins'], 'new trade-in', f"sale {s['sale_id']} vehicle {v['vehicle_id']}"); nxt['trade_ins'] += 1
# service orders
CODES = ['BRAKES','TIRES','BATTERY','ELECTRICAL','SUSPENSION','OIL_CHANGE','ENGINE']
COST = {'OIL_CHANGE':(45,110),'TIRES':(380,980),'BRAKES':(220,640),'BATTERY':(150,320),'ELECTRICAL':(180,720),'SUSPENSION':(300,1100),'ENGINE':(450,1800)}
completed = {inv[s['inventory_id']]['vehicle_id']: s for s in T['sales'] if s['sale_status'] == 'COMPLETED'}
by_veh = defaultdict(list)
for r in T['service_orders']: by_veh[r['vehicle_id']].append(r)
new_so = []
def gen(vid, n, prev=None):
    s = completed[vid]; sd = D(s['sale_date']); sdl = inv[s['inventory_id']]['dealership_id']; v = veh[vid]
    if prev: pd_, podo = D(prev['opened_on']), int(prev['odometer_miles'])
    else: pd_, podo = sd, max(8000, (2026 - int(v['model_year'])) * 6000) + rng.randint(-2000, 3000)
    out = []
    for k in range(n):
        d = pd_ + td(days=rng.randint(55, 120)) if (prev or out) else sd + td(days=rng.randint(25, 60))
        if d > CUT: break
        if prev or out:
            last = out[-1] if out else prev; dl = rng.choice([x for x in '123' if x != last['dealership_id']]); code = last['concern_code'] if rng.random() < .45 else rng.choice(CODES)
        else:
            dl = rng.choice([x for x in '123' if x != sdl]) if rng.random() < .7 else sdl; code = rng.choice(CODES); last = None
        rep = last is not None and code == last['concern_code'] and dl != last['dealership_id']
        odo = podo + int((d - pd_).days * rng.uniform(12, 22))
        r = {'service_order_id': '', 'vehicle_id': vid, 'dealership_id': dl, 'customer_id': s['customer_id'], 'source_system_id': '4', 'opened_on': str(d), 'closed_on': str(d + td(days=rng.randint(1, 4))), 'odometer_miles': str(odo), 'concern_code': code,
             'service_summary': (f"Repeat {code.lower().replace('_',' ')} reported; review prior service notes" if rep else f"Inspect {code.lower().replace('_',' ')} concerns; routine diagnostic"), 'total_cost': f"{rng.randint(*COST[code])}.00", 'service_status': 'CLOSED'}
        out.append(r); pd_, podo = d, odo
    return out
for s in newsales:
    vid = inv[s['inventory_id']]['vehicle_id']
    if vid in by_veh: continue
    new_so += gen(vid, rng.choice([1, 2, 2, 3, 3]) if int(vid) >= FIRST_NEW_VEH else rng.choice([1, 2]))
last_of = lambda vid: max(by_veh[vid], key=lambda r: (r['opened_on'], int(r['service_order_id'])))
follow = [vid for vid in sorted(by_veh, key=int) if vid in completed and D(last_of(vid)['opened_on']) + td(days=55) <= CUT]
for vid in rng.sample(follow, min(14, len(follow))): new_so += gen(vid, rng.choice([1, 2]), prev=last_of(vid))
opened = 0
for vid in sorted({r['vehicle_id'] for r in new_so}, key=int):
    if opened >= 2: break
    mine = [r for r in new_so if r['vehicle_id'] == vid]; last = max(mine, key=lambda r: r['opened_on']); od = DT(2026, 11, 12 + opened)
    if D(last['opened_on']) >= od: continue
    new_so.append({'service_order_id': '', 'vehicle_id': vid, 'dealership_id': last['dealership_id'], 'customer_id': last['customer_id'], 'source_system_id': '4', 'opened_on': str(od), 'closed_on': '', 'odometer_miles': str(int(last['odometer_miles']) + (od - D(last['opened_on'])).days * 15), 'concern_code': 'OIL_CHANGE', 'service_summary': 'Inspect oil change concerns; vehicle in service', 'total_cost': '95.00', 'service_status': 'OPEN'}); opened += 1
new_so.sort(key=lambda r: (r['opened_on'], int(r['vehicle_id'])))
for r in new_so: r['service_order_id'] = str(nxt['service_orders']); nxt['service_orders'] += 1
T['service_orders'] += new_so; L('service_orders', f"{new_so[0]['service_order_id']}-{new_so[-1]['service_order_id']}", f"{len(new_so)} new service orders", 'new vehicles, newly sold units, follow-up visits; 2 OPEN')
# raw customer records
csr = T['customer_source_records']; cust = {c['customer_id']: c for c in T['customers']}; keyl = {'1': 'A', '2': 'B', '3': 'C'}
trans = defaultdict(set)
for s in T['sales']:
    if s['sale_status'] == 'COMPLETED': trans[s['customer_id']].add(inv[s['inventory_id']]['dealership_id'])
for r in T['service_orders']: trans[r['customer_id']].add(r['dealership_id'])
have = {(r['customer_id'], r['source_system_id']) for r in csr if r['customer_id']}
VAR = ['lower','nick','upper','initial','trail','email_init','no_email']; vi = 3
def addraw(cid, dl, f, l, em, st, link):
    rid = nxt['customer_source_records']; nxt['customer_source_records'] += 1
    csr.append({'customer_source_record_id': str(rid), 'customer_id': link, 'source_system_id': dl, 'source_customer_key': f"{keyl[dl]}-C{rid:04d}", 'raw_first_name': f, 'raw_last_name': l, 'raw_email': em, 'match_status': st, 'captured_at': f"2026-11-15T{10 + rid % 8:02d}:15:00"})
    L('customer_source_records', rid, 'new raw record', f"customer {cid or 'PENDING'} at system {dl}: {f!r} {l!r} {em!r} {st}")
for cid in sorted(trans, key=int):
    for dl in sorted(trans[cid]):
        if (cid, dl) in have: continue
        c = cust[cid]; f, l, em = c['first_name'], c['last_name'], c['email']; var = VAR[vi % len(VAR)]; vi += 1
        if var == 'lower': f = f.lower()
        elif var == 'nick': f = f[:3] if len(f) > 3 else f.lower()
        elif var == 'upper': l = l.upper()
        elif var == 'initial': f = f[0] + '.'; em = ''
        elif var == 'trail': l = l + ' '
        elif var == 'email_init': em = f[0].lower() + l.lower() + '@example.test'
        elif var == 'no_email': em = ''
        addraw(cid, dl, f, l, em, 'MATCHED', cid)
c1, c2, c3 = (cust[str(int(x))] for x in (nxt['customers'] - 22, nxt['customers'] - 15, nxt['customers'] - 8))
for dl, f, l, em in [('2', c1['first_name'], 'Reyes', f"{c1['first_name'].lower()}.reyes@example.test"), ('3', c2['first_name'][0] + '.', c2['last_name'], ''), ('1', 'Tess', c3['last_name'], '')]: addraw('', dl, f, l, em, 'PENDING_REVIEW', '')
# documents
docs = T['documents']
def adddoc(sysid, sale, so, vid, rel, text):
    p = LAKE / rel; p.parent.mkdir(parents=True, exist_ok=True); assert not p.exists(), rel; p.write_text(text, encoding='utf-8', newline='\n')
    did = nxt['documents']; nxt['documents'] += 1
    docs.append({'document_id': str(did), 'source_system_id': sysid, 'sale_id': sale, 'service_order_id': so, 'vehicle_id': vid, 'blob_path': rel, 'file_name': p.name, 'mime_type': 'text/plain', 'uploaded_at': '2026-11-15T17:00:00', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'is_synthetic': 'True'}); L('documents', did, 'new document', rel)
reps = [r for r in new_so if r['service_summary'].startswith('Repeat')]; others = [r for r in new_so if r not in reps]
for r in (reps[:5] + others[:3]):
    adddoc('4', '', r['service_order_id'], '', f"unstructured/service_notes/service_order_{int(r['service_order_id']):03d}.txt",
           f"LotLink FICTIONAL service note\nService order: {r['service_order_id']}\nVehicle: DEMO-Vehicle-{r['vehicle_id']}\nDate: {r['opened_on']}\nCustomer reported intermittent {r['concern_code'].lower().replace('_',' ')} problem.\nTechnician recommendation: inspect condition, check service history, explain any repeated concern at other locations.\nNo real customer or vehicle data is present.\n")
for s in newsales[:6]:
    adddoc(s['source_system_id'], s['sale_id'], '', '', f"unstructured/invoices/invoice_sale_{int(s['sale_id']):03d}.txt",
           f"LotLink FICTIONAL invoice placeholder\nSale ID: {s['sale_id']}\nDate: {s['sale_date']}\nDemo customer ID: {s['customer_id']}\nAmount: USD {s['sale_price']}\nThis is a text-format demo invoice, not a real sales invoice.\n")
for vid in [str(FIRST_NEW_VEH), str(FIRST_NEW_VEH + 3), str(FIRST_NEW_VEH + 9)]:
    dl = max((i for i in inv.values() if i['vehicle_id'] == vid), key=lambda r: r['arrival_date'])['dealership_id']
    adddoc(dl, '', '', vid, f"unstructured/vehicle_notes/vehicle_note_{int(vid):03d}.txt", f"LotLink FICTIONAL vehicle note\nVehicle: DEMO-Vehicle-{vid}\nNote: Free-text condition and history note kept outside the relational tables.\nNo real customer or vehicle data is present.\n")
# recall screening of current inventory
camp = T['recall_campaigns']; cur = [i for i in inv.values() if i['inventory_status'] in ('IN_STOCK', 'SALE_PENDING', 'IN_TRANSIT')]
pairs = {(m['vehicle_id'], m['recall_campaign_id']) for m in T['vehicle_recall_matches']}
for i in sorted(cur, key=lambda r: int(r['vehicle_id'])):
    v = veh[i['vehicle_id']]
    for c in camp:
        if v['make'] == c['make'] and v['model'] == c['model'] and int(c['model_year_start']) <= int(v['model_year']) <= int(c['model_year_end']) and (v['vehicle_id'], c['recall_campaign_id']) not in pairs:
            mid = nxt['vehicle_recall_matches']; nxt['vehicle_recall_matches'] += 1
            T['vehicle_recall_matches'].append({'vehicle_recall_match_id': str(mid), 'vehicle_id': v['vehicle_id'], 'recall_campaign_id': c['recall_campaign_id'], 'match_basis': 'YEAR_MAKE_MODEL', 'verification_status': 'POTENTIAL', 'checked_on': str(ASOF), 'notes': 'Fictional model-level screening of current inventory; never verified at VIN level'})
            pairs.add((v['vehicle_id'], c['recall_campaign_id'])); L('vehicle_recall_matches', mid, 'new POTENTIAL match', f"vehicle {v['vehicle_id']} {v['make']} {v['model']} {v['model_year']} / {c['campaign_number']}")
for n in NAMES: wr(n, T[n])
with (ROOT / 'docs/fixes_v4_log.csv').open('w', newline='', encoding='utf-8') as h:
    w = csv.writer(h, lineterminator='\r\n'); w.writerow(['table', 'key', 'action', 'detail']); w.writerows(log)
print(len(log), "actions logged"); print({n: len(T[n]) for n in NAMES})
