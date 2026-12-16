"""Single independent worker; atomic publication with immutable source/artifact paths."""
import argparse,json,time,logging,os,re
from sqlalchemy import select,text
from . import db,ml
from .storage import storage,digest
from .config import DEMO_REPLAY
RUN_NAMESPACE=os.getenv('LOTLINK_RUN_NAMESPACE','default')
if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}',RUN_NAMESPACE):raise ValueError('Invalid run namespace')
PREFIX=f'part4/replay/{RUN_NAMESPACE}/incoming' if DEMO_REPLAY else 'part4/live/incoming'

def ingest(path,store=None):
    store=store or storage();start=db.now();sha=None;validation_rejected=False
    try:
        raw=store.get(path);sha=digest(raw)
        with db.Session.begin() as s:
            if not db.LOCAL:s.execute(text('SELECT pg_advisory_xact_lock(4210604)'))
            existing=s.scalar(select(db.dataset_versions).where(db.dataset_versions.sha256==sha))
            if existing:return {'status':'SKIPPED','dataset_id':existing.id,'reason':'already published content'}
            previous=s.scalars(select(db.pipeline_runs).where(db.pipeline_runs.sha256==sha,db.pipeline_runs.status=='FAILED')).all()
            if any(not json.loads(x.detail).get('retryable',True) for x in previous):
                return {'status':'SKIPPED','reason':'previously rejected immutable content'}
            try:n,records=ml.parse(raw)
            except (ValueError,UnicodeError,TypeError,KeyError) as exc:
                validation_rejected=True;raise
            ds=db.dataset_versions(sha256=sha,path=path,source_kind='REPLAY_REAL_SNAPSHOT' if DEMO_REPLAY else 'EXTERNAL_SOURCE',received_at=db.now(),row_count=n);s.add(ds);s.flush()
            active=ml.bootstrap(s,store);artifact=ml.model_load(s,active,store)
            # One incoming campaign revision replaces its prior applicability as a unit. Files are append-only.
            for rec in records:
                keys=rec.pop('keys');c=db.external_campaigns(dataset_id=ds.id,**rec);s.add(c);s.flush()
                s.add_all([db.external_applicability(campaign_id=c.id,make_key=mk,model_key=mo,model_year=y) for mk,mo,y in keys])
            s.flush();latest=ml.latest(s)
            active,artifact,metrics=ml.retrain(s,store,active,artifact,latest)
            # Recompute all latest campaign predictions for the active model; immutable old versions remain referenced.
            pmap=set(s.execute(select(db.defect_predictions.campaign_id,db.defect_predictions.model_id)).all())
            cs=[c for c in latest if (c.id,active.id) not in pmap]
            if cs:
                for c,p in zip(cs,ml.predict(artifact,[ml.fulltext(c) for c in cs])):
                    s.add(db.defect_predictions(campaign_id=c.id,model_id=active.id,category=str(p),created_at=db.now()))
            result={'status':'PUBLISHED','dataset_id':ds.id,'rows':n,'incoming_campaigns':len(records),'latest_campaigns':len(latest),'active_model':active.name,'new_predictions':len(cs),**metrics}
            s.add(db.pipeline_runs(path=path,sha256=sha,dataset_id=ds.id,model_id=active.id,started_at=start,finished_at=db.now(),status='PUBLISHED',detail=json.dumps(result)))
        return result
    except Exception as e:
        result={'status':'FAILED','retryable':not validation_rejected,'error':str(e)[:500] if validation_rejected else type(e).__name__+' (see authorized runtime logs; retry on next poll)'}
        with db.Session.begin() as s:s.add(db.pipeline_runs(path=path,sha256=sha,started_at=start,finished_at=db.now(),status='FAILED',detail=json.dumps(result)))
        return result

def poll():
    st=storage();return [(p,ingest(p,st)) for p in st.list(PREFIX)]

def main():
    p=argparse.ArgumentParser();p.add_argument('--watch',type=int,default=0);p.add_argument('--path');a=p.parse_args()
    if a.path:
        r=ingest(a.path);print(json.dumps(r,indent=2));return 1 if r['status']=='FAILED' else 0
    while True:
        try:results=poll();print(json.dumps(results,indent=2),flush=True)
        except Exception as e:print('Poll failed:',str(e)[:300],flush=True);results=[]
        if not a.watch:return 1 if any(r['status']=='FAILED' for _,r in results) else 0
        time.sleep(max(2,a.watch))
if __name__=='__main__':raise SystemExit(main())
