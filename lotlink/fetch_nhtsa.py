"""Optional genuine update producer: fetch official vehicle-scoped NHTSA API data.
Network and Azure access are required. Never use in replay mode. Complete roster snapshot
per campaign, not a VIN check. Fail closed if any request is unsuccessful.
"""
import argparse,io,json,time
from datetime import datetime
import requests,pandas as pd
from .config import ROOT,DEMO_REPLAY
from .storage import storage,digest
from .ml import REQUIRED
from . import db
from sqlalchemy import select
API='https://api.nhtsa.gov/recalls/recallsByVehicle'
def parse_recall_response(res):
    """Accept the observed empty NHTSA 400 only for a zero count and empty array."""
    if res.status_code != 400:
        res.raise_for_status()
    try:
        obj = res.json()
    except ValueError:
        res.raise_for_status()
        raise
    count = obj.get('Count') if isinstance(obj, dict) else None
    results = obj.get('results') if isinstance(obj, dict) else None
    if isinstance(count, str) and count.isascii() and count.isdecimal():
        count = int(count)
    if res.status_code == 400 and not (type(count) is int and count == 0 and results == []):
        res.raise_for_status()
    if type(count) is not int or not isinstance(results, list) or count != len(results):
        raise ValueError('Invalid NHTSA response')
    return obj

def fetch():
    if DEMO_REPLAY:raise ValueError('Live collection is disabled in replay mode')
    with db.Session() as s:
        roster=sorted(set(s.execute(select(db.vehicles.make,db.vehicles.model,db.vehicles.model_year)).all()))
    responses=[];rows=[];http=requests.Session()
    for make,model,year in roster:
        q={'make':make,'model':model,'modelYear':year};res=http.get(API,params=q,timeout=30)
        obj=parse_recall_response(res)
        obj['results']=sorted(obj['results'],key=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=False));responses.append({'query':q,'response':obj})
        for r in obj['results']:
            # NHTSA API ReportReceivedDate is rendered DD/MM/YYYY (e.g. 30/10/2025).
            dt=datetime.strptime(r['ReportReceivedDate'],'%d/%m/%Y').strftime('%Y%m%d')
            rows.append(dict(CAMPNO=r['NHTSACampaignNumber'],MAKETXT=r['Make'],MODELTXT=r['Model'],YEARTXT=str(r['ModelYear']),COMPNAME=r.get('Component') or '',RCDATE=dt,DESC_DEFECT=r['Summary'],CONEQUENCE_DEFECT=r.get('Consequence') or '',CORRECTIVE_ACTION=r.get('Remedy') or '',DO_NOT_DRIVE=str(r.get('parkIt')),PARK_OUTSIDE=str(r.get('parkOutSide'))))
        time.sleep(.15)
    if not rows:raise ValueError('Empty aggregate response; not publishing')
    st=storage();raw=json.dumps({'source':API,'responses':responses},sort_keys=True,ensure_ascii=False).encode();h=digest(raw);rawpath=f'part4/live/raw/{h}.json';st.put(rawpath,raw)
    f=pd.DataFrame(rows).drop_duplicates().sort_values(REQUIRED).reset_index(drop=True);f['SOURCE_JSON_PATH']=rawpath;f['SOURCE_JSON_SHA256']=h
    data=f.to_csv(index=False).encode();sha=digest(data);existing=next((p for p in st.list('part4/live/incoming') if p.endswith('-'+sha+'.csv')),None)
    stamp=db.now().strftime('%Y%m%dT%H%M%S%fZ');path=existing or f'part4/live/incoming/{stamp}-{sha}.csv';st.put(path,data)
    return {'path':path,'rows':len(f),'unique_campaigns':f.CAMPNO.nunique(),'raw_path':rawpath}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--watch',type=int,default=0);a=p.parse_args()
    while True:
        try:print(json.dumps(fetch()),flush=True)
        except Exception as e:
            print('Fetch failed, no snapshot published:',str(e)[:300],flush=True)
            if not a.watch:raise
        if not a.watch:break
        time.sleep(max(60,a.watch))
