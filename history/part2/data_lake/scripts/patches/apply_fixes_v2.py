#!/usr/bin/env python3
"""ONE-TIME patch applied Nov 18 (after the odometer/ownership patch). DO NOT RE-RUN on already-patched data.
Pre-fix copies of every CSV are in reference/pre_fix_v1_snapshot/. Full action log -> docs/fixes_v2_log.csv.
Keeps every ID and header frozen; only adds rows / changes values. As-of (export) date = 2026-11-15.
Fixes: (1) cross-location duplicate customers, (2) realistic timeline/aging, (3) wider service history,
       (4) ownership consistency (service customer = buyer), (5) status-value variety.
"""
import csv, random, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; RAW = ROOT / "azure_container_root/raw/synthetic"
ASOF = dt.date(2026, 11, 15); D = dt.date.fromisoformat; rng = random.Random(1118)
def rd(n): return list(csv.DictReader((RAW / f"{n}.csv").open(newline='', encoding='utf-8')))
def wr(n, rows):
    f = list(rows[0].keys())
    with (RAW / f"{n}.csv").open('w', newline='', encoding='utf-8') as h:
        w = csv.DictWriter(h, fieldnames=f, lineterminator='\r\n'); w.writeheader(); w.writerows(rows)
T = {n: rd(n) for n in ['dealerships','customers','customer_source_records','vehicles','inventory_records','vehicle_transfers','sales','service_orders','recall_campaigns','vehicle_recall_matches']}
log = []
def L(table, key, action, detail=""): log.append((table, key, action, detail))
inv = {r['inventory_id']: r for r in T['inventory_records']}; veh = {r['vehicle_id']: r for r in T['vehicles']}
cust = {r['customer_id']: r for r in T['customers']}

# ---- (1a) canonical emails: drop the numeric suffix so raw and canonical can actually match
for c in T['customers']:
    old = c['email']; c['email'] = old.split('@')[0].rstrip('0123456789') + '@' + old.split('@')[1]
    L('customers', c['customer_id'], 'email suffix removed', f"{old} -> {c['email']}")
assert len({c['email'] for c in T['customers']}) == len(T['customers'])

# ---- (2/4) sales plan: sell/wholesale/restamp the aged stock
SOLD = [  # inventory_id, sale_date, buyer
 ('22','2025-08-26','14'),('29','2025-09-10','21'),('46','2025-09-05','2'),('15','2025-09-26','17'),('48','2025-10-22','20'),
 ('17','2025-10-14','3'),('18','2025-11-06','5'),('20','2025-12-12','6'),('23','2026-01-20','8'),('24','2026-02-27','9'),
 ('26','2026-04-09','12'),('28','2026-05-21','15'),('30','2026-07-02','18'),('32','2026-08-18','11')]
EXTRA = [('21','2026-09-04','11','CANCELLED'),('27','2026-11-10','15','PENDING')]
new_sales = []
for iid, d, buyer in SOLD: new_sales.append((iid, d, buyer, 'COMPLETED'))
for iid, d, buyer, st in EXTRA: new_sales.append((iid, d, buyer, st))
new_sales.sort(key=lambda x: (x[1], x[0])); sid = 14; sale_rows = []
for iid, d, buyer, st in new_sales:
    i = inv[iid]; price = int(float(i['asking_price']) * (1 - rng.uniform(0.01, 0.06)))
    assert i['arrival_date'] <= d, (iid, d)
    sale_rows.append({'sale_id': str(sid), 'inventory_id': iid, 'customer_id': buyer, 'source_system_id': i['dealership_id'], 'sale_date': d, 'sale_price': f"{price}.00", 'sale_status': st})
    L('sales', sid, 'new sale', f"inv {iid} vehicle {i['vehicle_id']} -> customer {buyer} {st} {d}")
    if st == 'COMPLETED': i['inventory_status'] = 'SOLD'; i['departure_date'] = d; L('inventory_records', iid, 'status IN_STOCK -> SOLD', d)
    elif st == 'PENDING': i['inventory_status'] = 'SALE_PENDING'; L('inventory_records', iid, 'status IN_STOCK -> SALE_PENDING')
    sid += 1
T['sales'] += sale_rows
for iid, d in [('14','2026-01-12'),('16','2026-02-03'),('19','2026-03-10'),('45','2025-08-12'),('47','2025-09-18')]:
    inv[iid]['inventory_status'] = 'WHOLESALED'; inv[iid]['departure_date'] = d; L('inventory_records', iid, 'status IN_STOCK -> WHOLESALED', d)
RESTAMP = {'21':('2026-06-03','1'),'25':('2026-06-24','2'),'27':('2026-07-15','1'),'31':('2026-08-05','2'),'33':('2026-08-26','1'),'34':('2026-09-16','3')}
for iid, (arr, dl) in RESTAMP.items():
    i = inv[iid]; L('inventory_records', iid, 'arrival restamped', f"{i['arrival_date']}@L{i['dealership_id']} -> {arr}@L{dl}")
    i['arrival_date'] = arr; i['dealership_id'] = dl; i['source_system_id'] = dl
    veh[i['vehicle_id']]['created_on'] = str(D(arr) - dt.timedelta(days=2))
n_inv = 49
for vid, dl, arr in [('39','1','2026-10-02'),('40','2','2026-10-14'),('41','3','2026-10-28'),('42','1','2026-11-04')]:
    ask = rng.randint(14000, 29000); T['inventory_records'].append({'inventory_id': str(n_inv), 'vehicle_id': vid, 'dealership_id': dl, 'source_system_id': dl, 'arrival_date': arr, 'departure_date': '', 'inventory_status': 'IN_STOCK', 'acquisition_type': 'AUCTION', 'acquisition_cost': f"{int(ask*rng.uniform(.88,.94))}.00", 'asking_price': f"{ask}.00"})
    veh[vid]['created_on'] = str(D(arr) - dt.timedelta(days=3)); L('inventory_records', n_inv, 'new stay for previously unused vehicle', f"vehicle {vid} @L{dl} {arr}"); inv[str(n_inv)] = T['inventory_records'][-1]; n_inv += 1

# ---- (5) transfers with non-COMPLETED statuses
T['vehicle_transfers'] += [
 {'transfer_id':'11','vehicle_id':'25','from_dealership_id':'2','to_dealership_id':'1','transfer_date':'2026-09-10','reason':'Customer request','transfer_status':'CANCELLED'},
 {'transfer_id':'12','vehicle_id':'31','from_dealership_id':'2','to_dealership_id':'3','transfer_date':'2026-11-12','reason':'Inventory balancing','transfer_status':'IN_TRANSIT'},
 {'transfer_id':'13','vehicle_id':'33','from_dealership_id':'1','to_dealership_id':'2','transfer_date':'2026-11-14','reason':'Inventory balancing','transfer_status':'PLANNED'}]
inv['31']['departure_date'] = '2026-11-12'; inv['31']['inventory_status'] = 'IN_TRANSIT'
for t in ('CANCELLED #11 vehicle 25', 'IN_TRANSIT #12 vehicle 31 (departed, not yet arrived)', 'PLANNED #13 vehicle 33'): L('vehicle_transfers', t.split('#')[1].split()[0], 'new transfer', t)

# ---- (3/4) service orders: ownership + cross-location + more vehicles
completed = {}
for s in T['sales']:
    if s['sale_status'] == 'COMPLETED': completed[inv[s['inventory_id']]['vehicle_id']] = s
for so_id, dl in [('14','2'),('26','3'),('15','1'),('27','3'),('10','1'),('28','2'),('17','3')]:
    r = next(x for x in T['service_orders'] if x['service_order_id'] == so_id); L('service_orders', so_id, 'dealership changed (cross-location)', f"{r['dealership_id']} -> {dl}"); r['dealership_id'] = dl
for r in T['service_orders']:
    b = completed.get(r['vehicle_id'])
    if b and r['customer_id'] != b['customer_id']: L('service_orders', r['service_order_id'], 'customer -> buyer', f"{r['customer_id']} -> {b['customer_id']}"); r['customer_id'] = b['customer_id']
CODES = ['BRAKES','TIRES','BATTERY','ELECTRICAL','SUSPENSION','OIL_CHANGE','ENGINE']
COST = {'OIL_CHANGE':(45,110),'TIRES':(380,980),'BRAKES':(220,640),'BATTERY':(150,320),'ELECTRICAL':(180,720),'SUSPENSION':(300,1100),'ENGINE':(450,1800)}
PLAN = {'2':2,'3':1,'4':2,'5':1,'6':2,'7':1,'9':2,'10':1,'11':2,'12':1,'13':2,'17':2,'18':2,'20':2,'23':1,'24':1,'38':2}
new = []
for vid, n in PLAN.items():
    s = completed[vid]; sd = D(s['sale_date']); sdl = inv[s['inventory_id']]['dealership_id']
    base = max(8000, (2026 - int(veh[vid]['model_year'])) * 6000) + rng.randint(-2000, 3000); rate = rng.uniform(12, 22)
    d = sd + dt.timedelta(days=rng.randint(25, 60)); prev = None; used = []
    for k in range(n):
        if d > ASOF - dt.timedelta(days=10): break
        others = [x for x in '123' if x != sdl]; dl = rng.choice(others) if (k == 0 and rng.random() < .7) or k > 0 else sdl
        if prev and rng.random() < .45: code = prev['concern_code']; dl = rng.choice([x for x in '123' if x != prev['dealership_id']])
        else: code = rng.choice(CODES)
        rep = prev and code == prev['concern_code'] and dl != prev['dealership_id']
        r = {'service_order_id': '', 'vehicle_id': vid, 'dealership_id': dl, 'customer_id': s['customer_id'], 'source_system_id': '4', 'opened_on': str(d), 'closed_on': str(d + dt.timedelta(days=rng.randint(1, 4))), 'odometer_miles': str(int(base + (d - sd).days * rate)), 'concern_code': code,
             'service_summary': (f"Repeat {code.lower().replace('_',' ')} reported; review prior service notes" if rep else f"Inspect {code.lower().replace('_',' ')} concerns; routine diagnostic"), 'total_cost': f"{rng.randint(*COST[code])}.00", 'service_status': 'CLOSED'}
        new.append(r); prev = r; d += dt.timedelta(days=rng.randint(55, 120))
for vid, dl, od, code, st in [('30','3','2026-11-10','BRAKES','OPEN'),('32','2','2026-11-12','OIL_CHANGE','OPEN'),('28','1','2026-11-13','TIRES','OPEN'),('26','2','2026-10-20','ELECTRICAL','CANCELLED')]:
    s = completed[vid]; sd = D(s['sale_date']); base = max(8000, (2026 - int(veh[vid]['model_year'])) * 6000) + rng.randint(-2000, 3000)
    prior = [x for x in new if x['vehicle_id'] == vid and x['opened_on'] < od]; floor = max([int(x['odometer_miles']) for x in prior], default=base)
    new.append({'service_order_id': '', 'vehicle_id': vid, 'dealership_id': dl, 'customer_id': s['customer_id'], 'source_system_id': '4', 'opened_on': od, 'closed_on': '', 'odometer_miles': str(max(floor + 200, int(base + (D(od) - sd).days * 17))), 'concern_code': code,
        'service_summary': f"Inspect {code.lower().replace('_',' ')} concerns; " + ('customer cancelled before work started' if st == 'CANCELLED' else 'vehicle in service'), 'total_cost': '0.00' if st == 'CANCELLED' else f"{rng.randint(*COST[code])}.00", 'service_status': st})
new.sort(key=lambda r: (r['opened_on'], r['vehicle_id'])); nid = 33
for r in new: r['service_order_id'] = str(nid); nid += 1
# odometer must rise with date per vehicle across old+new: verify later in validator
T['service_orders'] += new; L('service_orders', f"33-{nid-1}", f'{len(new)} new service orders', 'across dealerships; buyer as customer; incl. 3 OPEN, 1 CANCELLED')

# ---- (5) customer status: leads with no activity become INACTIVE
active_c = {s['customer_id'] for s in T['sales']} | {r['customer_id'] for r in T['service_orders'] if r['customer_id']}
for c in T['customers']:
    if c['customer_id'] not in active_c: c['customer_status'] = 'INACTIVE'; L('customers', c['customer_id'], 'status ACTIVE -> INACTIVE', 'no sale or service order')

# ---- recall: screen CURRENT inventory (as-of date), then add VIN-level verified examples
camp = T['vehicle_recall_campaigns'] if 'vehicle_recall_campaigns' in T else T['recall_campaigns']
cur = [i for i in inv.values() if i['inventory_status'] in ('IN_STOCK','SALE_PENDING','IN_TRANSIT')]
have = {(m['vehicle_id'], m['recall_campaign_id']) for m in T['vehicle_recall_matches']}; mid = 11; added = []
for i in sorted(cur, key=lambda r: int(r['vehicle_id'])):
    v = veh[i['vehicle_id']]
    for c in camp:
        if v['make'] == c['make'] and v['model'] == c['model'] and int(c['model_year_start']) <= int(v['model_year']) <= int(c['model_year_end']) and (v['vehicle_id'], c['recall_campaign_id']) not in have:
            m = {'vehicle_recall_match_id': str(mid), 'vehicle_id': v['vehicle_id'], 'recall_campaign_id': c['recall_campaign_id'], 'match_basis': 'YEAR_MAKE_MODEL', 'verification_status': 'POTENTIAL', 'checked_on': str(ASOF), 'notes': 'Fictional model-level screening of current inventory; never verified at VIN level'}
            T['vehicle_recall_matches'].append(m); added.append(m); have.add((v['vehicle_id'], c['recall_campaign_id'])); L('vehicle_recall_matches', mid, 'new POTENTIAL match (current inventory)', f"vehicle {v['vehicle_id']} {v['make']} {v['model']} {v['model_year']} / campaign {c['campaign_number']}"); mid += 1
cands = [m for m in added]
for m, st in zip(cands[:2], ['VERIFIED_AFFECTED', 'VERIFIED_NOT_AFFECTED']):
    c = next(x for x in camp if x['recall_campaign_id'] == m['recall_campaign_id'])
    m['match_basis'] = 'SYNTHETIC_VIN_CHECK'; m['verification_status'] = st
    m['notes'] = f"FICTIONAL VIN-level check against synthetic campaign {c['campaign_number']}; not an NHTSA determination"
    L('vehicle_recall_matches', m['vehicle_recall_match_id'], f'upgraded to {st}', m['notes'])

# ---- (1b) customer_source_records: one raw record per (customer, dealership system) where they transact
csr = T['customer_source_records']; keyl = {'1': 'A', '2': 'B', '3': 'C'}
trans = {}
for s in T['sales']: trans.setdefault(s['customer_id'], set()).add(inv[s['inventory_id']]['dealership_id'])
for r in T['service_orders']:
    if r['customer_id']: trans.setdefault(r['customer_id'], set()).add(r['dealership_id'])
NICK = {'Jordan':'Jordie','Avery':'Ave','Sam':'Sammy','Alex':'Alexander','Taylor':'Tay','Morgan':'Morgie','Riley':'Ry','Cameron':'Cam','Drew':'Andrew','Casey':'KC','Parker':'Park','Jamie':'Jaime','Reese':'Reece','Kai':'Kye','Lena':'Lenna','Robin':'Rob','Nico':'Nicolas','Quinn':'Quin','Skyler':'Sky','Ari':'Ariel','Devon':'Dev','Maya':'Maia','Noah':'Noa','Sasha':'Sash'}
rid = len(csr) + 1; pend_left = 3; VAR = ['lower', 'nick', 'upper', 'initial', 'trail', 'email_init', 'no_email']; vi = 0
for cid in sorted(trans, key=int):
    c = cust[cid]; have_sys = {r['source_system_id'] for r in csr if r['customer_id'] == cid}
    for dl in sorted(trans[cid]):
        if dl in have_sys: continue
        f, l, em, st, link = c['first_name'], c['last_name'], c['email'], 'MATCHED', cid
        if cid == '1': var = 'initial' if dl == '1' else 'upper'
        else: var = VAR[vi % len(VAR)]; vi += 1
        if var == 'lower': f = f.lower()
        elif var == 'nick': f = NICK.get(f, f.lower())
        elif var == 'upper': l = l.upper(); em = (f[0] + l.lower() + '@example.test') if cid == '1' else em
        elif var == 'initial': f = f[0] + '.'; em = ''
        elif var == 'trail': l = l + ' '
        elif var == 'email_init': em = f[0].lower() + l.lower() + '@example.test'
        elif var == 'no_email': em = ''
        if var == 'initial' and cid != '1' and int(cid) > 6 and pend_left: st, link, pend_left = 'PENDING_REVIEW', '', pend_left - 1
        csr.append({'customer_source_record_id': str(rid), 'customer_id': link, 'source_system_id': dl, 'source_customer_key': f"{keyl[dl]}-C{rid:04d}", 'raw_first_name': f, 'raw_last_name': l, 'raw_email': em, 'match_status': st, 'captured_at': f"2026-11-15T{10 + rid % 8:02d}:15:00"})
        L('customer_source_records', rid, f'new raw record ({var})', f"customer {cid} at system {dl}: {f!r} {l!r} {em!r} {st}"); rid += 1

for n, rows in T.items(): wr(n, rows)
with (ROOT / 'docs/fixes_v2_log.csv').open('w', newline='', encoding='utf-8') as h:
    w = csv.writer(h, lineterminator='\r\n'); w.writerow(['table', 'key', 'action', 'detail']); w.writerows(log)
print(len(log), "actions logged")
