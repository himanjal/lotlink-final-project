"""AP2. One decision per request, including decisions awaiting a rating."""
from datetime import date, timedelta
from sqlalchemy import select, func, case, update
from . import db

F,W,E,H = db.decision_feedback, db.workflow_requests, db.review_evidence, db.workflow_events
R,A = db.decision_ratings,db.corrective_actions
D,M = db.dealerships, db.model_versions

def require(ok):
    if not ok:
        raise ValueError('Check the decision status, required fields and prior submissions.')

def record(s, key, data, followup=False):
    actor = data.get('actor','').strip()
    require(0 < len(actor) <= 80)
    w = s.scalar(select(W).where(W.id==key).with_for_update())
    require(w and w.state in ('COMPLETED','DEFERRED') and
            s.scalar(select(E.id).where(E.request_id==key).limit(1)) and
            s.scalar(select(H.id).where(H.request_id==key,H.role=='MANAGER',H.to_state==w.state).limit(1)))
    if followup:
        basis = data.get('basis','').strip()
        require(basis and data.get('outcome') in ('SUPPORTED','UNSUPPORTED'))
        result = s.execute(update(F).where(F.request_id==key,F.outcome.is_(None)).values(
            outcome=data['outcome'],outcome_basis=basis,assessed_at=db.now(),assessed_by=actor))
        require(result.rowcount==1)
    else:
        require(data.get('score') in ('1','2','3','4','5') and data.get('fit') in ('YES','PARTLY','NO')
                and data.get('influence') in ('YES','NO') and not s.scalar(select(F.id).where(F.request_id==key)))
        require(data.get('decision') in ('1','2','3','4','5'))
        s.add(F(request_id=key,usefulness_score=int(data['score']),suitability=data['fit'],
                influenced=data['influence']=='YES',notes=data.get('notes','').strip(),rated_by=actor,rated_at=db.now()))
        s.flush()
        s.add(R(request_id=key,score=int(data['decision'])))

def count_if(expr):
    return func.count(case((expr,1)))

def cohort(q):
    ml = E.route_basis=='ML_TEXT_ONLY'
    evidence = select(E.request_id,count_if(ml & E.reviewed_category.is_not(None)).label('reviewed'),
        count_if(ml & (E.reviewed_category!=E.route_category)).label('changed'),
        count_if(ml).label('ml'),count_if(E.route_basis=='AMBIGUOUS_SOURCE_LABEL').label('manual')
        ).group_by(E.request_id).subquery()
    e = evidence.c
    decisions = select(H.request_id,func.max(H.at).label('at')).where(H.role=='MANAGER',
        H.to_state.in_(['COMPLETED','DEFERRED'])).group_by(H.request_id).subquery()
    at = decisions.c.at
    source = case((e.ml>0,'Includes ML'),(e.manual>0,'Manual / official'),else_='Official only')
    stmt = select(W.id,W.kind,W.state,D.dealership_name.label('dealer'),M.name.label('model'),
        at,source.label('source'),e.reviewed,e.changed,F.usefulness_score.label('score'),
        R.score.label("decision"),A.category,A.owner,A.closed_at,A.impact,F.suitability,F.influenced,F.outcome).select_from(W).join(evidence,e.request_id==W.id
        ).join(decisions,decisions.c.request_id==W.id).join(D,D.dealership_id==W.dealership_id
        ).outerjoin(M,M.id==W.model_id).outerjoin(F,F.request_id==W.id).outerjoin(R,R.request_id==W.id).outerjoin(A,A.request_id==W.id).where(W.state.in_(['COMPLETED','DEFERRED']))
    for key,col in [('dealer',W.dealership_id),('model',W.model_id),('kind',W.kind),('source',source)]:
        if q.get(key):
            stmt=stmt.where(col==(int(q[key]) if key in ('dealer','model') else q[key]))
    if q.get('start'):
        stmt=stmt.where(at>=date.fromisoformat(q['start']))
    if q.get('end'):
        stmt=stmt.where(at<date.fromisoformat(q['end'])+timedelta(days=1))
    require(not (q.get('start') and q.get('end') and q['start']>q['end']))
    return stmt.subquery()

def summary(group):
    c=group.c
    return select(func.count().label('eligible'),func.count(c.score).label('rated'),
        func.avg(c.decision).label("quality"),func.count(c.decision).label("scored"),func.avg(c.score).label('mean'),count_if(c.suitability=='YES').label('fit'),
        count_if(c.influenced).label('influenced'),func.count(c.outcome).label('assessed'),
        count_if(c.outcome=='SUPPORTED').label('supported'),func.sum(c.reviewed).label('reviewed'),
        func.sum(c.changed).label('changed')).select_from(group)

CATEGORIES={'MODEL':'Review model routing','DATA':'Verify source data','WORKFLOW':'Adjust workflow'}
IMPACTS={'IMPROVED':'Improved','UNCHANGED':'Unchanged','WORSE':'Worse','UNCLEAR':'Unclear'}

def intervene(s,key,step,data):
    def value(k,limit=4000):
        v=data.get(k,'').strip()
        require(0<len(v)<=limit)
        return v
    require(s.scalar(select(F.id).where(F.request_id==key).with_for_update()))
    stmt=update(A).where(A.request_id==key)
    if step=='open':
        require(data.get('category') in CATEGORIES and not s.scalar(select(A.id).where(A.request_id==key)))
        s.add(A(request_id=key,category=data['category'],owner=value('owner',80),plan=value('plan'),opened_at=db.now()))
        return
    if step=='close':
        stmt=stmt.where(A.closed_at.is_(None)).values(closed_by=value('closer',80),resolution=value('resolution'),closed_at=db.now())
    else:
        require(step=='check' and data.get('impact') in IMPACTS)
        stmt=stmt.where(A.closed_at.is_not(None),A.impact.is_(None)).values(checked_by=value('checker',80),
            basis=value('proof'),impact=data['impact'],checked_at=db.now())
    require(s.execute(stmt).rowcount==1)

def flags(x):
    reasons=[]
    if x.decision is not None and x.decision<=2:reasons.append('Low decision score')
    if x.score is not None and x.score<=2:reasons.append('Low usefulness')
    if x.outcome=='UNSUPPORTED':reasons.append('Unsupported decision')
    if x.changed:reasons.append('ML correction')
    return reasons
