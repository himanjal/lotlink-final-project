"""Part III classifier and retrieval, with a stable ontology and versioned updates."""
import io,json
from collections import defaultdict
from datetime import datetime
import joblib,pandas as pd,numpy as np
from sklearn.base import clone
from sklearn.metrics import f1_score,accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select,func
from . import db
from .config import ROOT,DEMO_REPLAY
from .storage import digest,storage
CATEGORY_MAP={
 'FUEL SYSTEM, GASOLINE':'POWERTRAIN_FUEL','ENGINE AND ENGINE COOLING':'POWERTRAIN_FUEL','ENGINE':'POWERTRAIN_FUEL','POWER TRAIN':'POWERTRAIN_FUEL','HYBRID PROPULSION SYSTEM':'POWERTRAIN_FUEL',
 'AIR BAGS':'OCCUPANT_SAFETY','SEAT BELTS':'OCCUPANT_SAFETY','SEATS':'OCCUPANT_SAFETY',
 'ELECTRICAL SYSTEM':'ELECTRONICS_ASSISTANCE','BACK OVER PREVENTION':'ELECTRONICS_ASSISTANCE','FORWARD COLLISION AVOIDANCE':'ELECTRONICS_ASSISTANCE',
 'SERVICE BRAKES, HYDRAULIC':'CHASSIS_BRAKES','STEERING':'CHASSIS_BRAKES','SUSPENSION':'CHASSIS_BRAKES','WHEELS':'CHASSIS_BRAKES',
 'EQUIPMENT':'EQUIPMENT_BODY_VISIBILITY','STRUCTURE':'EQUIPMENT_BODY_VISIBILITY','VISIBILITY':'EQUIPMENT_BODY_VISIBILITY'}
CLASSES=sorted(set(CATEGORY_MAP.values()))
REQUIRED=['CAMPNO','MAKETXT','MODELTXT','YEARTXT','COMPNAME','RCDATE','DESC_DEFECT','CONEQUENCE_DEFECT','CORRECTIVE_ACTION']
REPLAY_MASK='21V922000'
BASELINE='recall_component_classifier_extended.joblib' if DEMO_REPLAY else 'recall_component_classifier_refit_102.joblib'
def normalize(s):return ' '.join(str(s).strip().upper().split())
def category(label):return CATEGORY_MAP.get(normalize(label.split(':')[0]))
def fulltext(c):return ' '.join((c.defect,c.consequence,c.remedy))
def predict(artifact, texts):return artifact['classes'][artifact['pipeline'].predict(np.asarray(texts,dtype=str))]
def pack(artifact):
    f=io.BytesIO();joblib.dump(artifact,f,compress=3);return f.getvalue()
def model_load(s,model,store):
    raw=store.get(model.path)
    if digest(raw)!=model.sha256:raise ValueError('Model integrity mismatch')
    return joblib.load(io.BytesIO(raw))
def bootstrap(s,store):
    m=db.active_model(s)
    if m:return m
    raw=(ROOT/'models'/BASELINE).read_bytes();a=joblib.load(io.BytesIO(raw));h=digest(raw)
    path=f'part4/models/{h}.joblib';store.put(path,raw)
    m=db.model_versions(name=('part3-evaluated-76-replay' if DEMO_REPLAY else 'part3-full-refit-102'),path=path,sha256=h,train_ids=json.dumps(a['train_CAMPNO']),metrics=json.dumps({'evaluation':'Part III historical artifact; no fresh holdout for full refit','reserved_ids':[]}),created_at=db.now(),status='ACTIVE');s.add(m);s.flush();return m

def parse(raw):
    if len(raw)>30_000_000:raise ValueError('Input exceeds 30 MB demo limit')
    f=pd.read_csv(io.BytesIO(raw),dtype=str,keep_default_na=False)
    if not set(REQUIRED)<=set(f.columns) or f.empty:raise ValueError('Missing required columns or no records')
    if f[REQUIRED].apply(lambda c:c.str.len().max()).max()>25000:raise ValueError('Excessive field length')
    records=[]
    for cid,g in f.groupby('CAMPNO',sort=False):
        cid=normalize(cid)
        if not cid or len(cid)>30:raise ValueError('Invalid campaign id')
        r=g.iloc[0];fields=['DESC_DEFECT','CONEQUENCE_DEFECT','CORRECTIVE_ACTION','RCDATE']
        if any(g[k].nunique()!=1 for k in fields):raise ValueError(f'Conflicting campaign descriptions/dates: {cid}')
        if not r.DESC_DEFECT.strip():raise ValueError(f'Empty defect text: {cid}')
        labels=sorted(set(x.strip() for x in g.COMPNAME if x.strip()));mapped={category(x) for x in labels}
        authority=next(iter(mapped)) if len(mapped)==1 and None not in mapped else None
        dt=datetime.strptime(r.RCDATE,'%Y%m%d').date()
        keys=set()
        for q in g.itertuples():
            y=int(q.YEARTXT); mk,mo=normalize(q.MAKETXT),normalize(q.MODELTXT)
            if not 1886<=y<=2100 or not mk or not mo or len(mk)>80 or len(mo)>100:raise ValueError('Invalid applicability')
            keys.add((mk,mo,y))
        flags={k:sorted(set(g[k])) for k in ('DO_NOT_DRIVE','PARK_OUTSIDE') if k in g}
        records.append(dict(campaign_no=cid,published_on=dt,defect=r.DESC_DEFECT,consequence=r.CONEQUENCE_DEFECT,remedy=r.CORRECTIVE_ACTION,source_labels=json.dumps(labels),authoritative_category=authority,safety_flags=json.dumps(flags),keys=sorted(keys)))
    if len({r['campaign_no'] for r in records})!=len(records):raise ValueError('Campaign IDs collide after normalization')
    return len(f),records

def latest(s):
    C=db.external_campaigns
    sub=select(C.campaign_no,func.max(C.dataset_id).label('max_id')).group_by(C.campaign_no).subquery()
    return list(s.scalars(select(C).join(sub,(C.campaign_no==sub.c.campaign_no)&(C.dataset_id==sub.c.max_id))))

def retrain(s,store,active,artifact,campaigns):
    """New campaign IDs only; never use model guesses as labels. Hold gate out of candidate fit."""
    old_ids=set(json.loads(active.train_ids));reserved=set(json.loads(active.metrics).get('reserved_ids',[]))
    # For original baseline training rows retain the Part III convention. Later campaigns use their exact stored source version.
    original=pd.read_csv(ROOT/'data/raw/external/nhtsa_recalls_sample.csv',dtype=str,keep_default_na=False).drop_duplicates('CAMPNO')
    old_metrics=json.loads(active.metrics); prior_sources=old_metrics.get('versioned_training_sources',{})
    known={r.CAMPNO:(' '.join((r.DESC_DEFECT,r.CONEQUENCE_DEFECT,r.CORRECTIVE_ACTION)),category(r.COMPNAME)) for r in original.itertuples() if r.CAMPNO in old_ids and r.CAMPNO not in prior_sources}
    for cid,source_id in prior_sources.items():
        c=s.get(db.external_campaigns,source_id)
        if c and c.campaign_no==cid and c.authoritative_category:known[cid]=(fulltext(c),c.authoritative_category)
    # Retain the exact original training labels and current training IDs; don't silently drop old training samples.
    if not old_ids<=set(known):return active,artifact,{'retrain':'deferred: previous training data incomplete'}
    eligible={c.campaign_no:(fulltext(c),c.authoritative_category) for c in campaigns if c.campaign_no not in old_ids|reserved and c.authoritative_category}
    # Need at least two examples in each class so a stratified new-data evaluation is meaningful.
    counts=pd.Series([v[1] for v in eligible.values()]).value_counts()
    if len(eligible)<10 or any(counts.get(c,0)<2 for c in CLASSES):
        return active,artifact,{'retrain':'deferred: fewer than two new eligible campaigns per class','eligible':len(eligible)}
    ids=sorted(eligible);labs=[eligible[k][1] for k in ids]
    new_train,gate=train_test_split(ids,test_size=max(len(CLASSES),round(len(ids)*.4)),random_state=42,stratify=labs)
    training={**known,**{k:eligible[k] for k in new_train}}
    if set(training)&set(gate):raise ValueError('Training/evaluation overlap')
    x=[training[k][0] for k in sorted(training)];y=np.asarray([training[k][1] for k in sorted(training)])
    classes=np.asarray(artifact['classes']);yidx=np.searchsorted(classes,y)
    pipeline=clone(artifact['pipeline']).fit(x,yidx)
    candidate={'pipeline':pipeline,'classes':classes,'input':artifact['input'],'train_CAMPNO':sorted(training)}
    truth=[eligible[k][1] for k in gate];xx=[eligible[k][0] for k in gate]
    p0=predict(artifact,xx);p1=predict(candidate,xx)
    f0=float(f1_score(truth,p0,labels=CLASSES,average='macro',zero_division=0));f1=float(f1_score(truth,p1,labels=CLASSES,average='macro',zero_division=0))
    # Gate evaluates all five classes. Do not promote if chassis/brakes recall deteriorates on gate.
    from sklearn.metrics import recall_score
    r0=float(recall_score(truth,p0,labels=['CHASSIS_BRAKES'],average='macro',zero_division=0));r1=float(recall_score(truth,p1,labels=['CHASSIS_BRAKES'],average='macro',zero_division=0))
    promote=f1>=f0 and r1>=r0
    metrics={'retrain':'candidate promoted' if promote else 'candidate rejected; prior model retained','evaluation':'exploratory replay, previously inspected campaigns' if DEMO_REPLAY else 'new campaign gate not in active/candidate training; small sample', 'new_training_ids':sorted(new_train),'gate_ids':sorted(gate),'reserved_ids':sorted(reserved|set(gate)),'baseline_macro_f1':f0,'candidate_macro_f1':f1,'baseline_accuracy':float(accuracy_score(truth,p0)),'candidate_accuracy':float(accuracy_score(truth,p1)),'baseline_brake_recall':r0,'candidate_brake_recall':r1,'train_n':len(training),'gate_n':len(gate),'original_snapshot_sha256':digest((ROOT/'data/raw/external/nhtsa_recalls_sample.csv').read_bytes()),'versioned_training_sources':{**prior_sources,**{c.campaign_no:c.id for c in campaigns if c.campaign_no in new_train}},'gate_source_ids':{c.campaign_no:c.id for c in campaigns if c.campaign_no in gate}}
    raw=pack(candidate);h=digest(raw);path=f'part4/models/{h}.joblib';store.put(path,raw)
    if promote:active.status='RETIRED';s.flush()
    m=db.model_versions(name='v4-'+h[:16],path=path,sha256=h,train_ids=json.dumps(sorted(training)),metrics=json.dumps(metrics),created_at=db.now(),status='ACTIVE' if promote else 'REJECTED');s.add(m);s.flush()
    if promote:return m,candidate,metrics
    # Reserve evaluation IDs even when candidate rejected, and avoid repeatedly evaluating same batch.
    active.metrics=json.dumps({**json.loads(active.metrics),'reserved_ids':metrics['reserved_ids'],'last_rejected_candidate':m.name})
    return active,artifact,metrics
