"""Execute the complete historical-replay acceptance scenario against a fresh running app/worker.
No screenshot fabrication; browser capture is a separate actual browser script.
"""
import argparse,json,time,os
from pathlib import Path
import requests
from sqlalchemy import select,func,event,text
from .stage_replay import stage
from lotlink import db,ml,workflows as wf
from lotlink.pipeline import PREFIX,ingest
from lotlink.storage import storage,digest
from lotlink.config import DEMO_REPLAY,BLOB_BACKEND,ROOT

def run(url,out):
    assert DEMO_REPLAY,'Acceptance uses isolated replay only'
    out.mkdir(parents=True,exist_ok=True);checks=[];results={};st=storage();http=requests.Session()
    def check(name,ok,detail=None):
        checks.append({'check':name,'passed':bool(ok),'detail':detail});print(('PASS ' if ok else 'FAIL ')+name,flush=True)
        if not ok:raise AssertionError(name+': '+str(detail))
    def call(path,data):
        r=http.post(url+path,data=data,allow_redirects=False,timeout=60)
        check('HTTP transaction '+path,r.status_code==303,r.text[:100] if r.status_code!=303 else r.headers.get('location'))
        return int(r.headers['location'].split('/')[-1])
    def wait_count(n):
        for _ in range(120):
            with db.Session() as s:
                if len(ml.latest(s))==n:return
                bad=s.scalar(select(db.pipeline_runs).where(db.pipeline_runs.status=='FAILED').limit(1))
                if bad:raise AssertionError(bad.detail)
            time.sleep(.5)
        raise TimeoutError('Independent worker did not publish '+str(n))
    try:
        with db.Session() as s:
            check('Fresh workflow and external state',s.scalar(select(func.count()).select_from(db.workflow_requests))==0 and len(ml.latest(s))==0)
            counts={n:s.scalar(select(func.count()).select_from(getattr(db,n))) for n in db.TABLES};results['baseline_counts']=counts
            check('All original operational rows preserved',sum(counts.values())==675 and len(counts)==13,counts)
            results['database_version']=s.execute(text('select sqlite_version()' if db.LOCAL else 'select version()')).scalar()
        results['staging']=stage('initial');wait_count(76);check('Independent worker publishes initial 76 campaigns',True)
        pre=call('/new/safety',{'vehicle_id':74,'dealer_id':1,'actor':'Sales A','body':'Initial screening before replay update.'});results['pre_request']=pre
        with db.Session() as s:
            pre_r=s.get(db.workflow_requests,pre);pre_e=s.scalars(select(db.review_evidence).where(db.review_evidence.request_id==pre)).all();pre_count=len(pre_e);pre_model=pre_r.model_id
            check('Withheld campaign absent from initial request',not any(s.get(db.external_campaigns,x.campaign_id).campaign_no==ml.REPLAY_MASK for x in pre_e));results['pre_route']=pre_r.route;results['pre_candidates']=pre_count
        stage('update');wait_count(102);check('Independent worker detects and publishes second arrival',True)
        with db.Session() as s:
            runs=s.scalars(select(db.pipeline_runs).where(db.pipeline_runs.status=='PUBLISHED').order_by(db.pipeline_runs.id)).all();results['publication_runs']=[json.loads(x.detail) for x in runs]
            check('Two source versions published',len(runs)==2);m=db.active_model(s);models=s.scalars(select(db.model_versions)).all();results['models']=[{'name':x.name,'status':x.status,'train_n':len(json.loads(x.train_ids)),'metrics':json.loads(x.metrics),'sha256':x.sha256} for x in models]
            check('Actual retraining produced versioned candidate',len(models)==2);check('Exactly one active model',sum(x.status=='ACTIVE' for x in models)==1)
            trained=[x for x in models if x.name.startswith('v4-')][0];met=json.loads(trained.metrics)
            check('Gate campaigns excluded from candidate fit',not set(met['gate_ids'])&set(json.loads(trained.train_ids)))
            check('Both model artifacts integrity verified',all(digest(st.get(x.path))==x.sha256 for x in models))
            check('All latest campaigns have active predictions',s.scalar(select(func.count()).select_from(db.defect_predictions).where(db.defect_predictions.model_id==m.id))==102)
        post=call('/new/safety',{'vehicle_id':74,'dealer_id':1,'actor':'Sales A','body':'New request after independent data publication.'});results['post_request']=post
        with db.Session() as s:
            r=s.get(db.workflow_requests,post);ev=s.execute(select(db.review_evidence,db.external_campaigns,db.defect_predictions).join(db.external_campaigns,db.external_campaigns.id==db.review_evidence.campaign_id).join(db.defect_predictions,db.defect_predictions.id==db.review_evidence.prediction_id).where(db.review_evidence.request_id==post)).all();results['post_candidates']=len(ev);results['post_route']=r.route
            mask=[(e,c,p) for e,c,p in ev if c.campaign_no==ml.REPLAY_MASK][0];e,c,p=mask;results['masked_evidence']={'id':e.id,'campaign':c.campaign_no,'predicted':p.category,'route_basis':e.route_basis,'withheld_true_category':'CHASSIS_BRAKES','source_label_masked':not json.loads(c.source_labels)}
            check('New request uses newly published campaign',len(ev)>pre_count and e.route_basis=='ML_TEXT_ONLY' and e.route_category==p.category,results['masked_evidence'])
            check('Source labels take precedence',all(e.route_category==c.authoritative_category for e,c,p in ev if c.authoritative_category))
            check('Prior request evidence unchanged',s.scalar(select(func.count()).select_from(db.review_evidence).where(db.review_evidence.request_id==pre))==pre_count)
            queue_html=http.get(url+'/queue',params={'category':p.category}).text
            check('Campaign-specific ML task is visible in suggested specialty queue',f'/requests/{post}' in queue_html and ml.REPLAY_MASK in queue_html and 'ML_TEXT_ONLY' in queue_html)
            override=e.id
        # Old request cannot complete after publication. This tests stale-evidence guard.
        call(f'/requests/{pre}/review',{'actor':'Technician A','findings':'Initial evidence reviewed.'})
        r=http.post(url+f'/requests/{pre}/disposition',data={'actor':'Manager A','decision':'COMPLETE','reason':'Attempt with stale information','verified':'1'},allow_redirects=False)
        check('Stale safety request prevented from completion',r.status_code!=303 and ('changed' in r.text or 'New source' in r.text))
        call(f'/requests/{pre}/disposition',{'actor':'Manager A','decision':'DEFER','reason':'Reopen with latest analytical information.'})
        call(f'/requests/{post}/review',{'actor':'Technician A','findings':'Original archived NHTSA label consulted for the masked classroom example; brake component category corrected. Not VIN verified.','override_id':override,'override_category':'CHASSIS_BRAKES'})
        call(f'/requests/{post}/disposition',{'actor':'Manager A','decision':'DEFER','reason':'Further independent VIN verification required; synthetic vehicle cannot be verified.'})
        with db.Session() as s:
            e=s.get(db.review_evidence,override);check('Human correction persisted separately from prediction',e.reviewed_category=='CHASSIS_BRAKES' and e.route_basis=='ML_TEXT_ONLY');results['masked_evidence']['reviewed_category']=e.reviewed_category
        service=call('/new/service',{'vehicle_id':8,'dealer_id':3,'customer_id':1,'actor':'Advisor A','odometer':40000,'concern':'BRAKES','body':'Brake noise, pad wear, rotor scoring and brake fluid inspection.'});results['service_request']=service
        with db.Session() as s:
            r=s.get(db.workflow_requests,service);notes=s.execute(select(db.note_suggestions,db.service_orders,db.documents).join(db.service_orders,db.service_orders.service_order_id==db.note_suggestions.prior_service_id).join(db.documents,db.documents.document_id==db.note_suggestions.prior_document_id).where(db.note_suggestions.request_id==service).order_by(db.note_suggestions.similarity.desc())).all();results['note_results']=[{'service':o.service_order_id,'location':o.dealership_id,'score':float(n.similarity),'document':d.document_id} for n,o,d in notes]
            check('Dynamic service order persisted',r.service_order_id is not None and s.get(db.service_orders,r.service_order_id).service_status=='OPEN');results['new_service_order']=r.service_order_id
            check('Earlier same-vehicle notes retrieved',bool(notes) and all(o.vehicle_id==8 and o.opened_on<r.created_at.date() for n,o,d in notes));check('Brooklyn prior note accessible',any(o.service_order_id==1 for n,o,d in notes))
            d=s.scalar(select(db.documents).where(db.documents.service_order_id==r.service_order_id));check('New note linked and verified against actual storage',digest(st.get(d.blob_path))==d.sha256);results['new_document']=d.document_id
            first=notes[0][0].id
        invalid=http.post(url+f'/requests/{service}/disposition',data={'actor':'Manager A','decision':'COMPLETE','reason':'Invalid sequence','verified':'1'},allow_redirects=False)
        check('Manager cannot bypass technician review',invalid.status_code!=303 and 'Technician review' in invalid.text)
        call(f'/requests/{service}/review',{'actor':'Technician B','findings':'Review earlier brake observations; record relevance for service history.','relevant_ids':first})
        call(f'/requests/{service}/disposition',{'actor':'Manager B','decision':'COMPLETE','reason':'Simulated service workflow recorded; no actual mechanical diagnosis.','verified':'1'})
        with db.Session() as s:
            r=s.get(db.workflow_requests,service);check('Service order closed with recorded workflow history',r.state=='COMPLETED' and s.get(db.service_orders,r.service_order_id).service_status=='CLOSED');check('Human note relevance persisted',s.get(db.note_suggestions,first).review_status=='REVIEWED_RELEVANT')
            I,S,C=db.inventory_records,db.sales,db.customers
            inv=s.scalar(select(I).where(I.inventory_status=='IN_STOCK').order_by(I.inventory_id));pair=None
            for sale,oldinv in s.execute(select(S,I).join(I,S.inventory_id==I.inventory_id).join(C,C.customer_id==S.customer_id).where(S.sale_status=='COMPLETED',C.customer_status=='ACTIVE').order_by(S.sale_date.desc())):
                try:wf.check_trade(s,inv.inventory_id,sale.customer_id,oldinv.vehicle_id);pair=(sale.customer_id,oldinv.vehicle_id);break
                except ValueError:continue
            assert pair;inventory=inv.inventory_id;results['trade_inputs']={'inventory':inventory,'customer':pair[0],'trade_vehicle':pair[1]}
        trade=call('/new/trade',{'inventory_id':inventory,'customer_id':pair[0],'trade_id':pair[1],'actor':'Sales B','sale_price':22000,'appraisal':8000,'credit':7500,'body':'Returning-customer appraisal with both vehicles screened.'});results['trade_request']=trade
        call(f'/requests/{trade}/review',{'actor':'Technician C','findings':'Both vehicles reviewed using available external and internal records. Classroom simulated findings only.'})
        call(f'/requests/{trade}/disposition',{'actor':'Manager C','decision':'COMPLETE','reason':'Synthetic transaction approval after separate technician review.','verified':'1','incoming_ask':10000})
        with db.Session() as s:
            req=s.get(db.workflow_requests,trade);sale=s.get(db.sales,req.sale_id);ti=s.scalar(select(db.trade_ins).where(db.trade_ins.sale_id==sale.sale_id));incoming=s.scalar(select(db.inventory_records).where(db.inventory_records.vehicle_id==pair[1],db.inventory_records.departure_date.is_(None)))
            check('Trade-in atomically persists sale, credit and acquisition',req.state=='COMPLETED' and sale.sale_status=='COMPLETED' and ti.credit_amount==7500 and incoming.acquisition_type=='TRADE_IN' and s.get(db.inventory_records,inventory).inventory_status=='SOLD');results['sale_id']=sale.sale_id;results['trade_in_id']=ti.trade_in_id;results['incoming_inventory_id']=incoming.inventory_id
        retry=http.post(url+f'/requests/{trade}/disposition',data={'actor':'Manager C','decision':'COMPLETE','reason':'Duplicate submission','verified':'1','incoming_ask':10000},allow_redirects=False);check('Duplicate completion rejected',retry.status_code!=303)
        bad=http.post(url+'/new/service',data={'vehicle_id':8,'dealer_id':3,'customer_id':1,'actor':'Advisor A','odometer':1,'concern':'BRAKES','body':'Invalid mileage'},allow_redirects=False);check('Decreasing odometer rejected',bad.status_code!=303)
        check('Duplicate data replay skipped',ingest(f'{PREFIX}/02_replay_26.csv')['status']=='SKIPPED')
        st.put(f'{PREFIX}/99_invalid.csv',b'not,a,valid,recall,file\n1,2,3,4,5\n')
        for _ in range(60):
            with db.Session() as s:
                bad=s.scalar(select(db.pipeline_runs).where(db.pipeline_runs.status=='FAILED').limit(1));
                if bad:break
            time.sleep(.5)
        check('Malformed source recorded as failed',bad is not None);check('Rejected input is not retried',ingest(f'{PREFIX}/99_invalid.csv')['status']=='SKIPPED')
        with db.Session() as s:
            check('Previous published information preserved',len(ml.latest(s))==102 and s.scalar(select(func.count()).select_from(db.dataset_versions))==2)
            results['final_counts']={n:s.scalar(select(func.count()).select_from(getattr(db,n))) for n in db.TABLES};results['workflow_states']=[{'id':x.id,'kind':x.kind,'state':x.state,'route':x.route} for x in s.scalars(select(db.workflow_requests).order_by(db.workflow_requests.id))]
            check('Only expected operational mutations',results['final_counts']['service_orders']==128 and results['final_counts']['documents']==43 and results['final_counts']['sales']==64 and results['final_counts']['trade_ins']==10 and results['final_counts']['inventory_records']==99,results['final_counts'])
            if db.LOCAL:check('SQLite foreign-key audit clean',not s.execute(text('PRAGMA foreign_key_check')).all())
        for page in ['/', '/vehicles/8', '/customers/1','/queue','/pipeline',f'/requests/{service}',f'/requests/{post}',f'/requests/{trade}',f'/documents/{results["new_document"]}']:
            r=http.get(url+page);check('Rendered page '+page,r.status_code==200 and 'LotLink' in r.text)
        from lotlink import assessment as ap
        def totals(filters=None):
            with db.Session() as s:
                return s.execute(ap.summary(ap.cohort(filters or {}))).one()
        initial=totals()
        check('AP2 excludes unscored decisions from average',initial.mean is None and initial.rated==0 and initial.eligible>=2)
        sample={'actor':'Manager A','decision':'5','score':'4','fit':'PARTLY','influence':'YES','notes':'Simulated review. The campaign prompted further checks despite a routing correction.'}
        outcome={'actor':'Reviewer B','outcome':'SUPPORTED','basis':'Simulated file review found missing VIN confirmation at decision time. Deferral followed policy.'}
        def reject(key,action,payload,label):
            resp=http.post(f'{url}/requests/{key}/{action}',data=payload,allow_redirects=False,timeout=10)
            check(label,resp.status_code==400)
        reject(post,'outcome',outcome,'AP2 blocks outcome before feedback')
        reject(post,'feedback',dict(sample,score='6'),'AP2 blocks invalid score')
        call(f'/requests/{post}/feedback',sample)
        reject(post,'feedback',sample,'AP2 blocks duplicate rating')
        reject(post,'outcome',dict(outcome,basis=' '),'AP2 requires follow-up evidence')
        call(f'/requests/{post}/outcome',outcome)
        reject(post,'outcome',outcome,'AP2 preserves first outcome')
        call(f'/requests/{pre}/feedback',dict(sample,decision='2',score='2',fit='NO',influence='NO',notes='Simulated review. New data superseded the original evidence.'))
        m=totals()
        check('AP2 scores one decision per request despite many campaigns',m.rated==2 and float(m.mean)==3 and m.influenced==1 and m.fit==0)
        check('AP2 pending outcome excluded from support rate',m.assessed==m.supported==1)
        ml_only=totals({'source':'Includes ML','dealer':'1','kind':'SAFETY'})
        check('AP2 isolates ML exposure and corrections',ml_only.rated==1 and ml_only.changed==1 and ml_only.mean==4)
        check('AP2 version filter isolates prior rating',totals({'model':str(pre_model)}).mean==2)
        check('AP2 date and empty groups',totals({'end':'2001-01-01'}).eligible==0 and totals({'start':'2001-01-01'}).rated==2)
        dash=http.get(url+'/effectiveness')
        check('AP2 dashboard shows mean and outcome basis',dash.status_code==200 and '3.00 / 5' in dash.text and '100% · 1/1' in dash.text and 'Simulated file review' in http.get(url+f'/requests/{post}').text)
        results['ap2']=dict(m._mapping)
        return results
    finally:
        report={'environment':{'database':'SQLite test adapter' if db.LOCAL else 'PostgreSQL','storage':BLOB_BACKEND,'historical_replay':DEMO_REPLAY},'checks':checks,'passed':sum(x['passed'] for x in checks),'total':len(checks),'results':results}
        (out/'acceptance.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
        print(f"{report['passed']}/{report['total']} recorded acceptance checks",flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--url',default='http://127.0.0.1:8501');p.add_argument('--out',type=Path,default=ROOT/'evidence/live');a=p.parse_args();run(a.url.rstrip('/'),a.out)
