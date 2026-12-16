"""Capture actual plans for application query shapes, not a claimed performance uplift."""
import argparse,json,time
from pathlib import Path
from sqlalchemy import select,func,and_,text,event
from sqlalchemy.schema import CreateTable,CreateIndex
from sqlalchemy.dialects import postgresql
from sqlalchemy import MetaData
from lotlink import db,ml
from lotlink.config import ROOT

def statements(s):
    O,D=db.service_orders,db.documents
    prior=(select(O.service_order_id,D.document_id,D.blob_path).join(D,D.service_order_id==O.service_order_id).where(O.vehicle_id==8,O.opened_on<db.now().date(),D.mime_type=='text/plain').order_by(O.opened_on.desc()))
    C,A,P=db.external_campaigns,db.external_applicability,db.defect_predictions
    sub=select(C.campaign_no,func.max(C.dataset_id).label('max_id')).group_by(C.campaign_no).subquery()
    active=db.active_model(s)
    cand=select(C.campaign_no,P.category).join(sub,and_(C.campaign_no==sub.c.campaign_no,C.dataset_id==sub.c.max_id)).join(A,A.campaign_id==C.id).join(P,and_(P.campaign_id==C.id,P.model_id==active.id)).where(A.make_key=='FORD',A.model_key=='ESCAPE',A.model_year==2022,C.published_on<=db.now().date())
    E=db.review_evidence
    evidence=select(E,C,P).join(C,C.id==E.campaign_id).join(P,P.id==E.prediction_id).where(E.request_id==2)
    from lotlink import assessment as ap
    return {'prior_service_lookup':prior,'external_candidate_lookup':cand,'request_evidence_join':evidence,'decision_effectiveness':ap.summary(ap.cohort({}))}
def physical_sql():
    """Export reviewable PostgreSQL DDL from the same ORM metadata (including references)."""
    metadata=MetaData()
    def schema_for(table,to_schema,constraint,referred_schema):
        target=constraint.elements[0].target_fullname.split('.')[-2]
        return 'lotlink' if target in db.TABLES else 'lotlink_v4'
    for t in db.md.tables.values():
        t.to_metadata(metadata,schema='lotlink' if t.name in db.TABLES else 'lotlink_v4',referred_schema_fn=schema_for)
    lines=['-- Generated from the Part IV ORM model. Run only on fresh v4 schema.','CREATE SCHEMA IF NOT EXISTS lotlink_v4;']
    for t in metadata.sorted_tables:
        if t.schema!='lotlink_v4':continue
        lines.append(str(CreateTable(t).compile(dialect=postgresql.dialect())).strip()+';')
        for i in sorted(t.indexes,key=lambda i:i.name):lines.append(str(CreateIndex(i).compile(dialect=postgresql.dialect())).strip()+';')
    return '\n\n'.join(lines)+'\n'
def run(out):
    result={'backend':db.engine.dialect.name,'method':'Actual query plans for indexed application joins. No synthetic before/after performance claim.','plans':{}}
    with db.Session() as s:
        if not db.LOCAL:s.execute(text('ANALYZE'));s.commit()
        for name,stmt in statements(s).items():
            sql=str(stmt.compile(db.engine,compile_kwargs={'literal_binds':True}))
            prefix='EXPLAIN QUERY PLAN ' if db.LOCAL else 'EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) '
            plan=s.execute(text(prefix+sql)).all();start=time.perf_counter();rows=s.execute(stmt).all();elapsed=(time.perf_counter()-start)*1000
            result['plans'][name]={'sql':sql,'plan':[list(x) for x in plan],'returned_rows':len(rows),'single_execution_wall_ms':round(elapsed,4)}
    # Local ORM query count for actual route. In PG use actual same view code (no browser needed).
    from lotlink.web import detail
    observed=[]
    def count(conn,cursor,statement,parameters,context,executemany):
        if statement.lstrip().upper().startswith('SELECT'):observed.append(statement)
    event.listen(db.engine,'before_cursor_execute',count)
    try:res=detail(2)
    finally:event.remove(db.engine,'before_cursor_execute',count)
    result['request_detail_orm']={'select_count':len(observed),'status_code':res.status_code,'design':'Batch joins for all campaign evidence and notes; no query per campaign.'}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,default=str)+'\n');print(json.dumps(result,indent=2,default=str))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'evidence/local/optimization.json');p.add_argument('--export-ddl',action='store_true');a=p.parse_args();run(a.out)
    if a.export_ddl:(ROOT/'sql/08_part4_extension_generated.sql').write_text(physical_sql())
