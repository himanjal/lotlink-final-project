import csv, hashlib, random, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'azure_container_root')
SYN = os.path.join(ROOT, 'raw', 'synthetic')
def load(n):
    with open(os.path.join(SYN, n + '.csv'), newline='') as f:
        return list(csv.DictReader(f))
so = {r['service_order_id']: r for r in load('service_orders')}
sales = {r['sale_id']: r for r in load('sales')}
inv = {r['inventory_id']: r for r in load('inventory_records')}
veh = {r['vehicle_id']: r for r in load('vehicles')}
dl = {r['dealership_id']: r for r in load('dealerships')}
trades = {r['sale_id']: r for r in load('trade_ins')}
def usd(x): return 'USD {:,.2f}'.format(float(x))

PH = {
 'BRAKES': (["Checked pads, rotors and fluid level.", "Road-tested and measured pad thickness at each wheel.", "Inspected calipers, rotors and brake lines."],
            ["Pad wear near minimum and light rotor scoring.", "Squeal under light braking, pads glazed.", "Uneven pad wear on the front axle."],
            ["Replaced pads and resurfaced rotors; re-check at next visit.", "Fitted new pads and bled the fluid; monitor noise.", "Serviced calipers and fitted pads; advise follow-up if noise returns."]),
 'TIRES': (["Measured tread depth and checked pressures.", "Inspected sidewalls and wheel balance.", "Reviewed tire wear pattern on all four corners."],
           ["Uneven tread wear and low pressure on one tire.", "Minor sidewall cracking, tread near limit.", "Vibration at highway speed from imbalance."],
           ["Rotated, balanced and set pressures; recheck alignment.", "Replaced the worn tire and balanced the set.", "Balanced wheels and advised replacement soon."]),
 'BATTERY': (["Load-tested the battery and charging system.", "Checked terminals, cables and alternator output.", "Ran a cold-crank test."],
             ["Weak cranking and low resting voltage.", "Corroded terminals and reduced capacity.", "Battery failed load test."],
             ["Replaced the battery and cleaned terminals.", "Cleaned terminals and recharged; retest in one month.", "Fitted a new battery and verified charging output."]),
 'ELECTRICAL': (["Scanned for fault codes and traced wiring.", "Checked fuses, grounds and connectors.", "Inspected harness routing and switches."],
                ["Intermittent dash warning and a loose ground.", "Corroded connector causing a flickering circuit.", "Blown fuse linked to an accessory circuit."],
                ["Repaired the connector and cleared codes; monitor.", "Replaced the fuse and secured the ground.", "Re-terminated the wiring; recommend recheck if symptoms return."]),
 'SUSPENSION': (["Lifted the vehicle and checked bushings and joints.", "Road-tested and inspected struts and links.", "Measured ride height and checked mounts."],
                ["Clunk over bumps from a worn link.", "Leaking strut and uneven ride height.", "Worn control arm bushing."],
                ["Replaced the worn link and torqued fasteners.", "Fitted a new strut; alignment recommended.", "Replaced the bushing; re-inspect at next service."]),
 'OIL_CHANGE': (["Drained oil and inspected the filter.", "Checked fluid levels and inspected for leaks.", "Reviewed service interval and oil condition."],
                ["Oil dark and due for change, no leaks.", "Slightly overdue interval, filter clogged.", "Levels low but no visible leak."],
                ["Replaced oil and filter; reset the reminder.", "Fresh oil and filter fitted; topped other fluids.", "Completed oil service; next change per schedule."]),
 'ENGINE': (["Scanned codes and checked compression and belts.", "Inspected ignition, vacuum lines and fluids.", "Road-tested and reviewed engine data."],
            ["Rough idle and a misfire code on one cylinder.", "Slight oil seepage and a rough start.", "Hesitation under load."],
            ["Replaced ignition parts and cleared codes; monitor.", "Resealed the leak and retested; recheck soon.", "Cleaned the intake and updated settings; advise follow-up."]),
}
DEF = (["Performed a general inspection."], ["No further issues observed."], ["Completed the requested service."])

def note(r):
    v = veh[r['vehicle_id']]; d = dl[r['dealership_id']]
    rng = random.Random(int(r['service_order_id']))
    p = PH.get(r['concern_code'], DEF)
    st = r['service_status']
    closed = r['closed_on'] or 'not closed'
    L = ["LotLink FICTIONAL service note",
         f"Service order {r['service_order_id']} | Opened {r['opened_on']} | Closed {closed}",
         f"Dealership: {d['dealership_name']} ({d['dealership_code']})",
         f"Vehicle: {v['model_year']} {v['make']} {v['model']} | VIN {v['vin']} | Vehicle ID {v['vehicle_id']}",
         f"Odometer: {int(r['odometer_miles']):,} miles | Customer ID {r['customer_id']}",
         f"Concern: {r['concern_code']} | Total cost {usd(r['total_cost'])} | Status {st}"]
    L.append(f"Summary on file: {r['service_summary']}")
    prior = None
    for o in so.values():
        if (o['vehicle_id'] == r['vehicle_id'] and o['concern_code'] == r['concern_code']
                and o['dealership_id'] != r['dealership_id'] and o['opened_on'] < r['opened_on']):
            if prior is None or o['opened_on'] > prior['opened_on']: prior = o
    if prior:
        L.append(f"Cross-location history: service order {prior['service_order_id']} on {prior['opened_on']} at {dl[prior['dealership_id']]['dealership_name']} covered the same concern; this looks like a repeat concern.")
    if st == 'CANCELLED':
        ins = "Customer cancelled before work started; no inspection was performed."
        obs = "No findings recorded."
        wk = "No work performed. Cancelled at customer request."
    else:
        ins = rng.choice(p[0]); obs = rng.choice(p[1]); wk = rng.choice(p[2])
        if st == 'OPEN':
            wk = "Work is in progress. " + wk.replace('Replaced', 'Replacing').replace('Fitted', 'Fitting')
    L += [f"Inspection: {ins}", f"Observations: {obs}", f"Work performed / recommendation: {wk}",
          "No real customer or vehicle data is present."]
    return "\n".join(L) + "\n"

def invoice(r):
    i = inv[r['inventory_id']]; v = veh[i['vehicle_id']]; d = dl[i['dealership_id']]
    price = float(r['sale_price']); t = trades.get(r['sale_id'])
    L = ["LotLink FICTIONAL invoice",
         f"Sale ID: {r['sale_id']} | Date: {r['sale_date']}",
         f"Dealership: {d['dealership_name']} ({d['dealership_code']})",
         f"Customer ID: {r['customer_id']}",
         f"Vehicle: {v['model_year']} {v['make']} {v['model']} | VIN {v['vin']} | Inventory ID {r['inventory_id']}",
         "", "Line items:", f"  Vehicle price        {usd(price)}"]
    net = price
    if t:
        c = float(t['credit_amount']); net = price - c
        L.append(f"  Trade-in credit      -{usd(c)} (trade-in vehicle ID {t['trade_in_vehicle_id']})")
    L += [f"  Net amount due       {usd(net)}", "", f"Sale status: {r['sale_status']}",
          "This is a synthetic demo invoice, not a real sales invoice. No real customer or vehicle data is present."]
    return "\n".join(L) + "\n"

path = os.path.join(SYN, 'documents.csv')
with open(path, newline='') as f:
    rd = csv.DictReader(f); fields = rd.fieldnames; rows = list(rd)
ns = ni = 0
for row in rows:
    if row['mime_type'] != 'text/plain': continue
    if row['service_order_id']: txt = note(so[row['service_order_id']]); ns += 1
    elif row['sale_id']: txt = invoice(sales[row['sale_id']]); ni += 1
    else: continue
    data = txt.encode()
    with open(os.path.join(ROOT, row['blob_path']), 'wb') as f: f.write(data)
    row['sha256'] = hashlib.sha256(data).hexdigest()
    words = len(txt.split())
    if row['service_order_id'] and not 80 <= words <= 140: print('WORDS', row['document_id'], words)
with open(path, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields, lineterminator='\r\n'); w.writeheader(); w.writerows(rows)
print('service notes', ns, 'invoices', ni)
