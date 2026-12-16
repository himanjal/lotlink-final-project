"""Descriptive *synthetic-sample* analytics for LotLink's Part III report.
Not evidence of actual dealership KPIs. Snapshot date matches Part II data contract.
"""
from pathlib import Path
import json
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/raw/synthetic'
read=lambda n:pd.read_csv(DATA/f'{n}.csv')
d=read('dealerships'); iv=read('inventory_records'); so=read('service_orders'); vt=read('vehicle_transfers'); sales=read('sales'); v=read('vehicles'); docs=read('documents'); cust=read('customers'); source=read('customer_source_records')
asof=pd.Timestamp('2026-11-15')
iv['arrival_date']=pd.to_datetime(iv.arrival_date)
iv['departure_date']=pd.to_datetime(iv.departure_date)
iv['days_in_stay']=(iv['departure_date'].fillna(asof)-iv['arrival_date']).dt.days.clip(lower=0)
x=iv.merge(d[['dealership_id','dealership_name']],on='dealership_id')
summary=x.groupby('dealership_name').agg(inventory_stays=('inventory_id','count'),mean_days=('days_in_stay','mean'),median_days=('days_in_stay','median'),max_days=('days_in_stay','max')).round(1).reset_index()
summary.to_csv(ROOT/'outputs/synthetic_inventory_aging_by_lot.csv',index=False)
fig,ax=plt.subplots(figsize=(9,4.8))
ax.bar(summary.dealership_name,summary.mean_days)
ax.set_title('Illustrative inventory time in stock by lot (synthetic data)')
ax.set_ylabel('Mean days per inventory stay (as of 2026-11-15)')
ax.tick_params(axis='x',rotation=15)
fig.tight_layout();fig.savefig(ROOT/'figures/synthetic_inventory_aging.png',dpi=180);plt.close(fig)
svc=so.concern_code.value_counts().rename_axis('concern_code').reset_index(name='count');svc.to_csv(ROOT/'outputs/synthetic_service_issue_counts.csv',index=False)
fig,ax=plt.subplots(figsize=(8,4.5));svc.sort_values('count').plot.barh(x='concern_code',y='count',ax=ax,legend=False)
ax.set_title('Synthetic service-order concerns (127 service orders)');ax.set_xlabel('Records');ax.set_ylabel('Concern code')
fig.tight_layout();fig.savefig(ROOT/'figures/synthetic_service_concerns.png',dpi=170);plt.close(fig)
from collections import Counter
s=source.merge(read('source_systems')[['source_system_id','dealership_id']],on='source_system_id',how='left')
locs=s.groupby('customer_id').dealership_id.nunique(dropna=True)
count_cross=int((locs>1).sum())
vehicle8=so[so.vehicle_id==8].sort_values('opened_on')
results={'as_of_date':'2026-11-15','synthetic_relational_records':int(sum(len(read(n)) for n in [p.stem for p in DATA.glob('*.csv')])),
    'dealerships':int(len(d)),'vehicles':int(len(v)),'inventory_stays':int(len(iv)),
    'customers':int(len(cust)),'customer_source_records':int(len(source)), 'source_customers_multiple_dealerships':count_cross,
    'sales':int(len(sales)),'service_orders':int(len(so)),'transfers':int(len(vt)),'documents':int(len(docs)),
    'vehicle8_service_orders':vehicle8[['service_order_id','opened_on','concern_code','dealership_id']].to_dict('records'),
    'inventory_summary':summary.to_dict('records'), 'service_concern_counts':svc.to_dict('records'),
    'interpretation':'Descriptive numbers only for fictional, nonrandom generated operations. No population or causal inference.'}
(ROOT/'outputs/synthetic_operational_summary.json').write_text(json.dumps(results,indent=2,default=str))
print('Operational audit: records',results['synthetic_relational_records'],'cross-location source customers',count_cross)
