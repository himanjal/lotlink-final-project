"""Business transactions and state transitions, not diagnosis or VIN verification."""
from datetime import date
from decimal import Decimal,InvalidOperation
from uuid import uuid4
import json,joblib
from sqlalchemy import select,func,and_,or_,text
from sklearn.metrics.pairwise import cosine_similarity
from . import db,ml
from .config import ROOT
from .storage import storage,digest

ROLES={'SERVICE':'ADVISOR','SAFETY':'SALES','TRADE_IN':'SALES'}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def entity(s,cls,id,label):
    a=s.get(cls,int(id));require(a is not None,f'Unknown {label}');return a
def actor_name(actor):
    actor=actor.strip();require(0<len(actor)<=80,'Actor name is required (max 80)');return actor
def money(v):
    try:n=Decimal(str(v));require(n.is_finite() and 0<=n<=Decimal('9999999999.99'),'Invalid amount');return n.quantize(Decimal('0.01'))
    except InvalidOperation:raise ValueError('Invalid monetary amount')
def note(v):
    v=v.strip();require(0<len(v)<=12000,'Enter between 1 and 12000 characters');return v
def event(s,w,actor,role,old,new,detail):
    s.add(db.workflow_events(request_id=w.id,actor=actor_name(actor),role=role,from_state=old,to_state=new,at=db.now(),detail=detail))
def source_for(s,dealer):
    x=s.scalar(select(db.source_systems).where(db.source_systems.dealership_id==dealer,db.source_systems.source_kind=='DEALER_DMS'));require(x is not None,'Missing dealership source');return x.source_system_id

def campaign_candidates(s,vehicle,asof,model=None):
    """Indexed normalized year/make/model candidates; never an authoritative VIN match."""
    m=model or db.active_model(s)
    if not m:return []
    C,A,P=db.external_campaigns,db.external_applicability,db.defect_predictions
    sub=select(C.campaign_no,func.max(C.dataset_id).label('max_id')).group_by(C.campaign_no).subquery()
    stmt=(select(C,P).join(sub,and_(C.campaign_no==sub.c.campaign_no,C.dataset_id==sub.c.max_id))
          .join(A,A.campaign_id==C.id).join(P,and_(P.campaign_id==C.id,P.model_id==m.id))
          .where(A.make_key==ml.normalize(vehicle.make),A.model_key==ml.normalize(vehicle.model),A.model_year==vehicle.model_year,C.published_on<=asof)
          .order_by(C.published_on.desc(),C.campaign_no))
    return s.execute(stmt).all()

def publication_lock(s):
    # All request creation/completion and publication acquire this lock first.
    if not db.LOCAL:s.execute(text('SELECT pg_advisory_xact_lock(4210604)'))

def attach(s,w,vehicles):
    active=db.active_model(s);w.model_id=active.id if active else None
    cats=set()
    for v in vehicles:
        for c,p in campaign_candidates(s,v,w.created_at.date(),active):
            labels=json.loads(c.source_labels)
            if c.authoritative_category:cat,basis=c.authoritative_category,'AUTHORITATIVE_LABEL'
            elif not labels:cat,basis=p.category,'ML_TEXT_ONLY'
            else:cat,basis='MANUAL_COMPONENT_REVIEW','AMBIGUOUS_SOURCE_LABEL'
            cats.add(cat)
            s.add(db.review_evidence(request_id=w.id,campaign_id=c.id,prediction_id=p.id,screened_vehicle_id=v.vehicle_id,route_category=cat,route_basis=basis))
    w.route=' / '.join(sorted(cats)) if cats else ('STANDARD_REVIEW_NO_CANDIDATE' if active else 'DATA_UNAVAILABLE')

def extract(body):
    lines=[x.split(':',1)[1].strip() for x in body.splitlines() if x.startswith(('Inspection:','Observations:','Work performed / recommendation:'))]
    return ' '.join(lines) if lines else body.strip()

def retrieve_notes(s,w,query,store):
    d,o=db.documents,db.service_orders
    stmt=(select(d,o).join(o,d.service_order_id==o.service_order_id)
          .where(o.vehicle_id==w.vehicle_id,o.opened_on<w.created_at.date(),d.uploaded_at<=w.created_at,d.mime_type=='text/plain')
          .order_by(o.opened_on.desc(),d.document_id))
    rows=s.execute(stmt).all();docs=[];texts=[]
    for doc,order in rows:
        raw=store.get(doc.blob_path);require(digest(raw)==doc.sha256,'Prior note hash mismatch')
        txt=extract(raw.decode('utf-8')); 
        if txt:docs.append((doc,order));texts.append(txt)
    if not texts:return
    raw=(ROOT/'models/service_note_retriever.joblib').read_bytes();a=joblib.load(ROOT/'models/service_note_retriever.joblib');vec=a['vectorizer']
    sim=cosine_similarity(vec.transform([query]),vec.transform(texts)).ravel()
    for i in sorted(range(len(sim)),key=lambda i:(-sim[i],docs[i][0].document_id))[:5]:
        doc,order=docs[i];s.add(db.note_suggestions(request_id=w.id,prior_service_id=order.service_order_id,prior_document_id=doc.document_id,similarity=round(float(max(0,min(1,sim[i]))),6),model_hash=digest(raw),review_status='PENDING'))

def create_service(vehicle_id,dealer_id,customer_id,odometer,concern,body,actor,store=None):
    store=store or storage();body=note(body);concern=concern.strip().upper();require(0<len(concern)<=30,'Concern code required (max 30)')
    with db.Session.begin() as s:
        publication_lock(s)
        v=entity(s,db.vehicles,vehicle_id,'vehicle');d=entity(s,db.dealerships,dealer_id,'dealership');require(d.status=='ACTIVE','Inactive dealership')
        if customer_id:
            c=entity(s,db.customers,customer_id,'customer');require(c.customer_status=='ACTIVE' and c.created_on<=db.now().date(),'Customer not active')
        # Lock the vehicle row on PostgreSQL before reading prior odometer and creating a visit.
        s.execute(select(db.vehicles).where(db.vehicles.vehicle_id==v.vehicle_id).with_for_update()).first()
        last=s.scalar(select(func.max(db.service_orders.odometer_miles)).where(db.service_orders.vehicle_id==v.vehicle_id));odometer=int(odometer)
        require(0<=odometer<=2147483647 and (last is None or odometer>=last),'Odometer cannot decrease');require(v.created_on<=db.now().date(),'Vehicle not yet created')
        o=db.service_orders(vehicle_id=v.vehicle_id,dealership_id=d.dealership_id,customer_id=int(customer_id) if customer_id else None,source_system_id=4,opened_on=db.now().date(),closed_on=None,odometer_miles=odometer,concern_code=concern,service_summary=body[:200],total_cost=0,service_status='OPEN');s.add(o);s.flush()
        # Content-addressed immutable note; transaction rolls back if storage fails. Failed DB commit can leave an unreferenced blob, never a false document pointer.
        data=body.encode('utf-8');h=digest(data);path=f'part4/notes/{uuid4().hex}-{h[:12]}.txt';store.put(path,data)
        s.add(db.documents(source_system_id=4,sale_id=None,service_order_id=o.service_order_id,vehicle_id=None,blob_path=path,file_name=path.rsplit('/',1)[-1],mime_type='text/plain',uploaded_at=db.now(),sha256=h,is_synthetic=True))
        w=db.workflow_requests(kind='SERVICE',vehicle_id=v.vehicle_id,customer_id=o.customer_id,service_order_id=o.service_order_id,dealership_id=d.dealership_id,created_at=db.now(),state='PENDING',route='STANDARD',request_note=body);s.add(w);s.flush();attach(s,w,[v]);retrieve_notes(s,w,body,store);event(s,w,actor,'ADVISOR',None,'PENDING','New service order and note; review evidence attached');return w.id

def create_safety(vehicle_id,dealer_id,body,actor):
    with db.Session.begin() as s:
        publication_lock(s)
        v=entity(s,db.vehicles,vehicle_id,'vehicle');d=entity(s,db.dealerships,dealer_id,'dealership');require(d.status=='ACTIVE','Inactive dealership')
        w=db.workflow_requests(kind='SAFETY',vehicle_id=v.vehicle_id,dealership_id=d.dealership_id,created_at=db.now(),state='PENDING',route='STANDARD',request_note=note(body));s.add(w);s.flush();attach(s,w,[v]);event(s,w,actor,'SALES',None,'PENDING','Safety screening request created');return w.id

def check_trade(s,inventory_id,customer_id,trade_id,lock=False):
    I=db.inventory_records;V=db.vehicles;S=db.sales
    inv=entity(s,I,inventory_id,'inventory');cv=entity(s,V,trade_id,'trade-in vehicle');c=entity(s,db.customers,customer_id,'customer')
    if lock:
        # Deterministic lock order for competing sale/trade-in operations.
        s.execute(select(V).where(V.vehicle_id.in_([inv.vehicle_id,cv.vehicle_id])).order_by(V.vehicle_id).with_for_update()).all()
        s.refresh(inv,with_for_update=True)
    require(inv.inventory_status=='IN_STOCK' and inv.departure_date is None and inv.arrival_date<=db.now().date(),'Vehicle not available for sale');require(inv.vehicle_id!=cv.vehicle_id,'Sale and trade vehicles must differ');require(c.customer_status=='ACTIVE' and c.created_on<=db.now().date(),'Customer not active')
    require(not s.scalar(select(I.inventory_id).where(I.vehicle_id==cv.vehicle_id,I.departure_date.is_(None)).limit(1)),'Trade-in vehicle already has an open inventory stay')
    prior=s.scalar(select(S).join(I,S.inventory_id==I.inventory_id).where(S.sale_status=='COMPLETED',S.sale_date<=db.now().date(),I.vehicle_id==cv.vehicle_id).order_by(S.sale_date.desc(),S.sale_id.desc()).limit(1));require(prior is not None and prior.customer_id==c.customer_id,'Trade-in must be the latest recorded completed purchase of this returning customer in the demo')
    require(not s.scalar(select(S.sale_id).where(S.inventory_id==inv.inventory_id,S.sale_status.in_(['PENDING','COMPLETED'])).limit(1)),'Inventory already has live sale')
    return inv,cv,c

def create_trade(inventory_id,customer_id,trade_id,sale_price,appraisal,credit,body,actor):
    p,a,cr=money(sale_price),money(appraisal),money(credit);require(cr<=a and cr<=p,'Trade credit cannot exceed appraisal or sale price')
    with db.Session.begin() as s:
        publication_lock(s)
        inv,cv,c=check_trade(s,inventory_id,customer_id,trade_id,True)
        w=db.workflow_requests(kind='TRADE_IN',vehicle_id=inv.vehicle_id,customer_id=c.customer_id,inventory_id=inv.inventory_id,trade_vehicle_id=cv.vehicle_id,dealership_id=inv.dealership_id,created_at=db.now(),state='PENDING',route='STANDARD',request_note=note(body),appraisal=a,sale_price=p,credit=cr);s.add(w);s.flush();attach(s,w,[entity(s,db.vehicles,inv.vehicle_id,'sale vehicle'),cv]);event(s,w,actor,'SALES',None,'PENDING','Human-entered proposed sale and trade values; both vehicles screened');return w.id

def review(req,actor,findings,relevant_ids=(),override_id=None,override_category=None):
    with db.Session.begin() as s:
        w=s.scalar(select(db.workflow_requests).where(db.workflow_requests.id==int(req)).with_for_update());require(w is not None and w.state=='PENDING','Only pending requests can be reviewed')
        suggestions=list(s.scalars(select(db.note_suggestions).where(db.note_suggestions.request_id==w.id)));valid={x.id for x in suggestions};relevant_ids=set(map(int,relevant_ids));require(relevant_ids<=valid,'Invalid note review ID')
        for x in suggestions:x.review_status='REVIEWED_RELEVANT' if x.id in relevant_ids else 'REVIEWED_IRRELEVANT'
        ev=list(s.scalars(select(db.review_evidence).where(db.review_evidence.request_id==w.id)))
        if override_id is not None:
            require(int(override_id) in {x.id for x in ev},'Invalid campaign evidence ID');require(override_category in ml.CLASSES+['MANUAL_COMPONENT_REVIEW'],'Invalid reviewed category')
        for x in ev:
            x.reviewed_category=override_category if override_id is not None and x.id==int(override_id) else x.route_category
            x.review_note='Simulated human override; see event findings' if override_id is not None and x.id==int(override_id) else 'Evidence acknowledged; not VIN verified'
        w.state='REVIEWED';event(s,w,actor,'TECHNICIAN','PENDING','REVIEWED',note(findings));return w.id

def disposition(req,actor,decision,reason,verified=False,incoming_ask=None):
    require(decision in ('COMPLETE','DEFER'),'Invalid disposition')
    with db.Session.begin() as s:
        publication_lock(s)
        w=s.scalar(select(db.workflow_requests).where(db.workflow_requests.id==int(req)).with_for_update());require(w is not None and w.state=='REVIEWED','Technician review is required')
        reason=note(reason)
        if decision=='DEFER':w.state='DEFERRED';event(s,w,actor,'MANAGER','REVIEWED','DEFERRED',reason);return w.id
        require(verified,'Acknowledge this is a fictional human decision, not actual recall verification or mechanical clearance')
        if w.kind in ('SAFETY','TRADE_IN'):
            require(w.model_id is not None,'No external intelligence available when this request was created; defer and create a new request')
            active=db.active_model(s)
            require(active is not None and active.id==w.model_id,'Model version changed; defer and reopen with latest evidence')
            # Ensure source updates since opening are not missed, even when the model remains unchanged.
            newer=s.scalar(select(db.dataset_versions.id).where(db.dataset_versions.received_at>w.created_at).limit(1));require(newer is None,'New source information arrived; defer and reopen with latest evidence')
        if w.kind=='SERVICE':
            o=entity(s,db.service_orders,w.service_order_id,'service order');require(o.service_status=='OPEN','Service order not open');o.closed_on=db.now().date();o.service_status='CLOSED'
        if w.kind=='TRADE_IN':
            inv,cv,c=check_trade(s,w.inventory_id,w.customer_id,w.trade_vehicle_id,True);ask=money(incoming_ask);dt=db.now().date();src=source_for(s,inv.dealership_id)
            sale=db.sales(inventory_id=inv.inventory_id,customer_id=c.customer_id,source_system_id=src,sale_date=dt,sale_price=w.sale_price,sale_status='COMPLETED');s.add(sale);s.flush();w.sale_id=sale.sale_id
            s.add(db.trade_ins(sale_id=sale.sale_id,trade_in_vehicle_id=cv.vehicle_id,appraisal_amount=w.appraisal,credit_amount=w.credit,received_on=dt));inv.inventory_status='SOLD';inv.departure_date=dt
            s.add(db.inventory_records(vehicle_id=cv.vehicle_id,dealership_id=inv.dealership_id,source_system_id=src,arrival_date=dt,departure_date=None,inventory_status='IN_STOCK',acquisition_type='TRADE_IN',acquisition_cost=w.credit,asking_price=ask))
        w.state='COMPLETED';event(s,w,actor,'MANAGER','REVIEWED','COMPLETED','SIMULATED DISPOSITION ONLY: '+reason);return w.id
