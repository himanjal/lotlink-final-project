"""Server-rendered role workspaces. Local fictional-data demonstration, not production auth."""
import html,json
from fastapi import FastAPI,Request
from fastapi.responses import HTMLResponse,RedirectResponse
from sqlalchemy import select,func
from . import db,ml,workflows as w
from .config import BLOB_BACKEND,DEMO_REPLAY
from .storage import storage,digest
app=FastAPI(title='LotLink',docs_url=None,redoc_url=None)
from fastapi.staticfiles import StaticFiles
from pathlib import Path
app.mount('/static',StaticFiles(directory=Path(__file__).parent/'static'),name='static')
def esc(x):return html.escape('—' if x is None else str(x),quote=True)
def link(url,txt):return f'<a href="{esc(url)}">{esc(txt)}</a>'
def table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{esc(x)}</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{x}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>' if rows else '<p class="muted">No records in this view.</p>'
def row(*args):return [esc(x) for x in args]
def icon(key):
    paths={'service':'M14 6a6 6 0 0 0-7.5 7.5L2 18a2.8 2.8 0 0 0 4 4l5-5A6 6 0 0 0 18 9l-4 4-4-4z',
           'safety':'M12 2 3 6v5q0 7 9 11 9-4 9-11V6z M8 12l3 3 5-6',
           'trade':'M3 7h18l-5-5M21 17H3l5 5',
           'search':'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0M16 16l6 6',
           'logo':'M3 14l3-7h12l3 7v5H3z M3 13h18M6 16h2m8 0h2M2 10h2m16 0h2'}
    return f'<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{paths[key]}"/></svg>'

def shell(title,body):
    env=('SQLite' if db.LOCAL else 'PostgreSQL')+' · '+BLOB_BACKEND+' storage · '+('Historical replay' if DEMO_REPLAY else 'External source mode')
    pages=[('/','Overview',['Overview']),('/vehicles','Vehicles',['Vehicles','Vehicle']),('/customers','Customers',['Customers','Customer']),('/queue','Review queue',['Review queue','Request']),('/effectiveness','Effectiveness',['Decision effectiveness']),('/pipeline','Data pipeline',['Pipeline'])]
    nav=''.join(f'<a href="{url}" '+('aria-current="page"' if title in names else '')+f'>{label}</a>' for url,label,names in pages)
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} | LotLink</title><link rel="stylesheet" href="/static/dealer.css"><script src="/static/dealer.js" defer></script></head>
    <body><header><div class="top"><a class="brand" href="/">{icon('logo')}LotLink</a>
    <button id="menu" aria-expanded="false" aria-controls="nav">Menu ☰</button><nav id="nav">{nav}</nav>
    <div class="create"><button aria-expanded="false" aria-controls="choices">＋ New request</button>
    <div id="choices" hidden><a href="/new/service">Service order</a><a href="/new/safety">Safety screening</a><a href="/new/trade">Trade-in</a></div></div></div></header>
    <main>{body}<footer>{esc(env)}<br>Academic demo · Simulated employees and dealership records. Campaign matches do not verify VIN eligibility.</footer></main></body></html>""")
def field(name,label,type='text',value='',required=True):return f'<label for="{esc(name)}">{esc(label)}</label><input id="{esc(name)}" name="{esc(name)}" type="{esc(type)}" value="{esc(value)}" {"required" if required else ""}>'
def area(name,label,value=''):return f'<label for="{name}">{esc(label)}</label><textarea name="{name}" id="{name}" required>{esc(value)}</textarea>'
def options(name,label,opts,selected=None):return f'<label for="{name}">{esc(label)}</label><select id="{name}" name="{name}">'+''.join(f'<option value="{esc(k)}" {"selected" if str(k)==str(selected) else ""}>{esc(v)}</option>' for k,v in opts)+'</select>'
def form(action,body,submit):return f'<form method="post" action="{esc(action)}">{body}<p><button type="submit">{esc(submit)}</button></p></form>'
def error(e):
    # Avoid exposing connection strings or SQL parameters on errors.
    msg=str(e)[:500] if isinstance(e,(ValueError,str)) else 'Operation could not be saved. Review the authorized runtime log.'
    res=shell('Request not saved',f'<h2>Request not saved</h2><div class="warning error">{esc(msg)}</div><p><a href="/queue">Return to review queue</a> or use your browser back button to correct the input.</p>');res.status_code=400 if isinstance(e,(ValueError,str)) else 500;return res
def back(req):return RedirectResponse(f'/requests/{req}',status_code=303)
def vehicle_opts(s):return [(v.vehicle_id,f'#{v.vehicle_id} · {v.model_year} {v.make} {v.model}') for v in s.scalars(select(db.vehicles).order_by(db.vehicles.vehicle_id))]
def dealer_opts(s):return [(v.dealership_id,v.dealership_name) for v in s.scalars(select(db.dealerships).where(db.dealerships.status=='ACTIVE').order_by(db.dealerships.dealership_id))]
def customer_opts(s,optional=False):return ([('','Not supplied')] if optional else [])+[(c.customer_id,f'#{c.customer_id} · {c.first_name} {c.last_name}') for c in s.scalars(select(db.customers).where(db.customers.customer_status=='ACTIVE').order_by(db.customers.customer_id))]
@app.get('/')
def home():
    with db.Session() as s:
        W,V,D=db.workflow_requests,db.vehicles,db.dealerships
        states=dict(s.execute(select(W.state,func.count()).group_by(W.state)).all())
        requests=s.execute(select(W,V,D.city).join(V,V.vehicle_id==W.vehicle_id).join(D,D.dealership_id==W.dealership_id).order_by(W.id.desc()).limit(6)).all()
        vehicles=s.scalars(select(V).order_by(V.vehicle_id)).all()
        suggestions=''.join(f'<option value="#{v.vehicle_id} · {esc(v.model_year)} {esc(v.make)} {esc(v.model)}"></option>' for v in vehicles)
        body=f"""<section class="hero">
        <div class="intro"><div class="eyebrow"><i></i> Dealership workspace</div>
        <h2>Vehicle lookup</h2>
        <form class="lookup" action="/vehicles"><input aria-label="Search vehicles" type="search" list="cars" name="q" placeholder="Vehicle ID, VIN, make or model" autocomplete="off"><button aria-label="Search vehicles">{icon('search')}</button></form>
        <datalist id="cars">{suggestions}</datalist>
        <div class="sub">{len(vehicles)} vehicles &nbsp;·&nbsp; {len(dealer_opts(s))} dealerships &nbsp;·&nbsp; <a href="/vehicles">Browse all →</a></div></div>
        <img src="/static/crossover.png" alt=""></section>"""
        actions=[('service','New service','Open a service order'),('safety','Safety screening','Check campaign matches'),('trade','Trade-in','Start an appraisal')]
        body+='<div class="actions">'+''.join(f'<a href="/new/{k}">{icon(k)}<span><b>{title}</b><small>{hint}</small></span><span class="arrow">→</span></a>' for k,title,hint in actions)+'</div>'
        labels={'PENDING':'Needs technician','REVIEWED':'Needs manager','DEFERRED':'Deferred','COMPLETED':'Completed'}
        rows=[[link(f'/requests/{r.id}',f'#{r.id:03}'),link(f'/vehicles/{v.vehicle_id}',f'{v.model_year} {v.make} {v.model}'),*row(r.kind.replace('_',' ').title(),city),f'<span class="status {r.state}">{labels[r.state]}</span>',link(f'/requests/{r.id}','Open →')] for r,v,city in requests]
        body+='<div class="split"><section class="card"><div class="bar"><h3>Recent requests</h3><a href="/queue">Review queue →</a></div>'+table(['ID','Vehicle','Type','Location','Status',''],rows)+'</section>'
        total=sum(states.values())
        stops=[];pos=0;legend=''
        for state,color in zip(labels,['#ffcc78','#af9bfc','#6a97c9','#45e9d7']):
            n=states.get(state,0)
            end=pos+100*n/max(total,1)
            stops.append(f'{color} {pos}% {end}%')
            pos=end
            legend+=f'<a href="/queue?state={state}"><i style="background:{color}"></i>{labels[state]}<b>{n}</b></a>'
        ring=','.join(stops) if total else '#38424c 0% 100%'
        body+=f"""<section class="card"><h3>Request status</h3><div class="chart">
        <div class="ring" style="background:conic-gradient({ring})"><div>{total}<small>Total</small></div></div>
        <div class="legend">{legend}</div></div><a class="report" href="/effectiveness">Decision effectiveness →</a></section></div>"""
        body+=f'<a class="feed" href="/pipeline">External data &nbsp; / &nbsp; {len(ml.latest(s))} campaigns &nbsp; · &nbsp; Model {esc(getattr(db.active_model(s),"name","unavailable"))} →</a>'
        return shell('Overview',body)
@app.get('/vehicles')
def vehicles(q:str=''):
    with db.Session() as s:
        q=q.strip()
        vins=dict(s.execute(select(db.vehicles.vehicle_id,db.vehicles.vin)).all())
        vals=[(i,x) for i,x in vehicle_opts(s) if (str(i)==q.lstrip('#') if q.startswith('#') and q[1:].isdigit() else q.lower() in x.lower() or q.lower()==vins[i].lower())]
        if q and len(vals)==1:return RedirectResponse('/vehicles/'+str(vals[0][0]),303)
        return shell('Vehicles','<h2>Vehicle histories</h2><form action="/vehicles" method="get"><div class="formgrid">'+field('q','Search by ID, VIN, make or model',value=q,required=False)+'</div><p><button>Search</button></p></form><div class="card">'+table(['Vehicle ID','Vehicle'],[[link(f'/vehicles/{i}',i),link(f'/vehicles/{i}',x)] for i,x in vals])+'</div>')
@app.get('/vehicles/{id}')
def vehicle(id:int):
    with db.Session() as s:
        v=s.get(db.vehicles,id)
        if not v:return error('Unknown vehicle')
        i=db.inventory_records;d=db.dealerships;o=db.service_orders;sa=db.sales;tr=db.vehicle_transfers
        stays=s.execute(select(i,d.dealership_name).join(d,i.dealership_id==d.dealership_id).where(i.vehicle_id==id).order_by(i.arrival_date)).all()
        orders=s.execute(select(o,d.dealership_name).join(d,o.dealership_id==d.dealership_id).where(o.vehicle_id==id).order_by(o.opened_on)).all()
        sales=s.scalars(select(sa).join(i,sa.inventory_id==i.inventory_id).where(i.vehicle_id==id).order_by(sa.sale_date)).all()
        moves=s.scalars(select(tr).where(tr.vehicle_id==id).order_by(tr.transfer_date)).all()
        return shell('Vehicle',f'<h2>{esc(v.model_year)} {esc(v.make)} {esc(v.model)}</h2><div class="banner">Vehicle #{id} · Fictional VIN {esc(v.vin)} · {esc(v.trim)}</div><a class="btn" href="/new/safety?vehicle_id={id}">Screen this vehicle →</a><div class="card"><h3>Inventory history</h3>'+table(['ID','Location','Arrived','Departed','Status'],[row(a.inventory_id,b,a.arrival_date,a.departure_date,a.inventory_status) for a,b in stays])+'</div><div class="card"><h3>Transfers</h3>'+table(['Date','From lot ID','To lot ID','Status'],[row(a.transfer_date,a.from_dealership_id,a.to_dealership_id,a.transfer_status) for a in moves])+'</div><div class="card"><h3>Sales</h3>'+table(['Sale','Customer','Date','Price','Status'],[[esc(a.sale_id),link(f'/customers/{a.customer_id}',a.customer_id),*row(a.sale_date,a.sale_price,a.sale_status)] for a in sales])+'</div><div class="card"><h3>Cross-location service history</h3>'+table(['Order','Location','Opened','Odometer','Concern','Summary'],[row(a.service_order_id,b,a.opened_on,a.odometer_miles,a.concern_code,a.service_summary) for a,b in orders])+'</div>')
@app.get('/customers')
def customers():
    with db.Session() as s:return shell('Customers','<h2>Customers</h2><input id="people" type="search" placeholder="Search by customer name or ID" aria-label="Search customers"><div class="card">'+table(['Customer','Name'],[[link(f'/customers/{i}',i),esc(n)] for i,n in customer_opts(s)])+'</div>')
@app.get('/customers/{id}')
def customer(id:int):
    with db.Session() as s:
        c=s.get(db.customers,id)
        if not c:return error('Unknown customer')
        a=db.sales;i=db.inventory_records;v=db.vehicles;src=db.customer_source_records
        sales=s.execute(select(a,i.vehicle_id,v.make,v.model,v.model_year).join(i,a.inventory_id==i.inventory_id).join(v,v.vehicle_id==i.vehicle_id).where(a.customer_id==id).order_by(a.sale_date.desc())).all()
        sources=s.scalars(select(src).where(src.customer_id==id)).all()
        return shell('Customer',f'<h2>Customer #{id} · {esc(c.first_name)} {esc(c.last_name)}</h2><div class="card"><h3>Purchase history</h3>'+table(['Sale','Vehicle','Date','Price','Status'],[[esc(a.sale_id),link(f'/vehicles/{vid}',f'#{vid} {y} {m} {mo}'),*row(a.sale_date,a.sale_price,a.sale_status)] for a,vid,m,mo,y in sales])+'</div><div class="card"><h3>Source identity records</h3>'+table(['Source','Source key','Raw name','Status'],[row(x.source_system_id,x.source_customer_key,x.raw_first_name+' '+x.raw_last_name,x.match_status) for x in sources])+'</div>')
@app.get('/new/service')
def new_service():
    with db.Session() as s:
        f='<div class="formgrid">'+options('vehicle_id','Vehicle',vehicle_opts(s),8)+options('dealer_id','Service location',dealer_opts(s),3)+options('customer_id','Customer',customer_opts(s,True),1)+field('actor','Service advisor name',value='Advisor A')+field('odometer','Current odometer (miles)','number','40000')+field('concern','Concern code',value='BRAKES')+'</div>'+area('body','New synthetic technician observation','Customer reports brake noise. Inspect pads, rotors and fluid; review earlier concerns.')
    return shell('New service request','<h2>Create service request</h2><p>Creates a live service order and document record, stores its note and ranks earlier notes from the same vehicle.</p><div class="card">'+form('/new/service',f,'Open service request')+'</div>')
@app.post('/new/service')
async def post_service(request:Request):
    f=await request.form()
    try:return back(w.create_service(f['vehicle_id'],f['dealer_id'],f['customer_id'],f['odometer'],f['concern'],f['body'],f['actor']))
    except Exception as e:return error(e)
@app.get('/new/safety')
def new_safety(vehicle_id:int=74):
    with db.Session() as s:f='<div class="formgrid">'+options('vehicle_id','Vehicle',vehicle_opts(s),vehicle_id)+options('dealer_id','Review location',dealer_opts(s),1)+field('actor','Sales / inventory employee',value='Sales A')+'</div>'+area('body','Reason for review','Pre-sale safety screening; verify external evidence before disposition.')
    return shell('Safety review','<h2>Initiate vehicle safety review</h2><div class="warning">No actual VIN check. External make/model/year matches and classifier categories only guide a human investigation.</div><div class="card">'+form('/new/safety',f,'Submit for technician review')+'</div>')
@app.post('/new/safety')
async def post_safety(request:Request):
    f=await request.form()
    try:return back(w.create_safety(f['vehicle_id'],f['dealer_id'],f['body'],f['actor']))
    except Exception as e:return error(e)
@app.get('/new/trade')
def new_trade():
    with db.Session() as s:
        I,V=db.inventory_records,db.vehicles
        stock=s.execute(select(I,V).join(V,V.vehicle_id==I.vehicle_id).where(I.inventory_status=='IN_STOCK',I.departure_date.is_(None)).order_by(I.inventory_id)).all()
        f='<div class="formgrid">'+options('inventory_id','Vehicle for sale',[(a.inventory_id,f'Inventory #{a.inventory_id} · Vehicle #{b.vehicle_id} · {b.make} {b.model} · asking ${a.asking_price}') for a,b in stock])+options('customer_id','Returning customer',customer_opts(s))+options('trade_id','Previously purchased trade-in vehicle',vehicle_opts(s))+field('actor','Sales employee',value='Sales B')+field('sale_price','Proposed sale price ($)','number','22000')+field('appraisal','Human appraisal ($)','number','8000')+field('credit','Proposed credit ($)','number','7500')+'</div>'+area('body','Request details','Returning customer trade-in; review both vehicles before approving transaction.')
    return shell('Trade-in','<h2>Request returning-customer trade-in</h2><p>Use <a href="/customers">customer purchase history</a> to identify the previously purchased vehicle. Prices are human inputs, not model predictions.</p><div class="card">'+form('/new/trade',f,'Submit proposed transaction')+'</div>')
@app.post('/new/trade')
async def post_trade(request:Request):
    f=await request.form()
    try:return back(w.create_trade(f['inventory_id'],f['customer_id'],f['trade_id'],f['sale_price'],f['appraisal'],f['credit'],f['body'],f['actor']))
    except Exception as e:return error(e)
@app.get('/queue')
def queue(category:str='',state:str='ALL'):
    W,V=db.workflow_requests,db.vehicles
    with db.Session() as s:
        stmt=select(W,V).join(V,V.vehicle_id==W.vehicle_id).order_by(W.id.desc());
        if category:stmt=stmt.where(W.route.contains(category,autoescape=True))
        if state!='ALL':stmt=stmt.where(W.state==state)
        rows=s.execute(stmt).all()
        filter='<form method="get" action="/queue"><div class="formgrid">'+options('category','Suggested specialty (optional)',[('','All — mandatory general review')]+[(c,c.replace('_',' ')) for c in ml.CLASSES],category)+options('state','State',[(x,x) for x in ['ALL','PENDING','REVIEWED','DEFERRED','COMPLETED']],state)+'</div><p><button>Filter queue</button></p></form>'
        E,C=db.review_evidence,db.external_campaigns
        task=select(E,C.campaign_no,W.state).join(C,C.id==E.campaign_id).join(W,W.id==E.request_id).order_by(E.request_id.desc(),E.id)
        if category:task=task.where(E.route_category==category)
        if state!='ALL':task=task.where(W.state==state)
        elif not category:task=task.where(W.state=='PENDING')
        tasks=s.execute(task.limit(250)).all()
        return shell('Review queue','<h2>Shared review queue</h2><p>Technicians acknowledge all evidence; managers record a separate disposition. Specialty suggestions do not replace general review.</p><div class="card">'+filter+table(['Request','Type','Vehicle','State','Suggested queue'],[[link(f'/requests/{r.id}',f'#{r.id}'),*row(r.kind,f'{v.model_year} {v.make} {v.model}',r.state,r.route)] for r,v in rows])+'</div><div class="card"><h3>Campaign-level review tasks</h3><p>Suggested component queue, one task per request / vehicle / campaign; default shows pending tasks. Authoritative source labels take precedence. All requests remain available in the shared queue.</p>'+table(['Request','Vehicle','Campaign','Specialty','Assignment basis','State','Human reviewed category'],[[link(f'/requests/{e.request_id}',f'#{e.request_id}'),*row(e.screened_vehicle_id,c,e.route_category,e.route_basis,state0,e.reviewed_category)] for e,c,state0 in tasks])+'</div>')
@app.get('/requests/{id}')
def detail(id:int):
    with db.Session() as s:
        r=s.get(db.workflow_requests,id)
        if not r:return error('Unknown request')
        v=s.get(db.vehicles,r.vehicle_id);model=s.get(db.model_versions,r.model_id) if r.model_id else None
        e,c,p=db.review_evidence,db.external_campaigns,db.defect_predictions
        ev=s.execute(select(e,c,p).join(c,c.id==e.campaign_id).join(p,p.id==e.prediction_id).where(e.request_id==id).order_by(e.route_basis.desc(),c.published_on.desc())).all()
        n,o,d,dl=db.note_suggestions,db.service_orders,db.documents,db.dealerships
        notes=s.execute(select(n,o,d,dl.dealership_name).join(o,o.service_order_id==n.prior_service_id).join(d,d.document_id==n.prior_document_id).join(dl,dl.dealership_id==o.dealership_id).where(n.request_id==id).order_by(n.similarity.desc())).all()
        events=s.scalars(select(db.workflow_events).where(db.workflow_events.request_id==id).order_by(db.workflow_events.id)).all()
        evidence_rows=[]
        for x,camp,pred in ev:
            source=f'<details><summary>Source text and provenance</summary><p><b>Original labels:</b> {esc(camp.source_labels)}</p><p>{esc(camp.defect)}</p><p><b>Consequence:</b> {esc(camp.consequence)}</p><p><b>Remedy:</b> {esc(camp.remedy)}</p><p>Flags: {esc(camp.safety_flags)} · Dataset #{camp.dataset_id} · Prediction #{pred.id}</p></details>'
            evidence_rows.append([esc(x.id),esc(x.screened_vehicle_id),esc(camp.campaign_no),esc(x.route_category),esc(x.route_basis),esc(pred.category),esc(x.reviewed_category),source])
        b=f'<h2>Request #{id} · {esc(r.kind.replace("_"," ").title())}</h2><div class="banner"><span class="pill">{esc(r.state)}</span> · {link(f"/vehicles/{v.vehicle_id}",f"#{v.vehicle_id} {v.model_year} {v.make} {v.model}")} · Model: {esc(model.name if model else "Not published")}<br>Suggested queue: <b>{esc(r.route)}</b></div><div class="card"><h3>Request context</h3><p>{esc(r.request_note)}</p>'
        if r.kind=='TRADE_IN':b+=f'<p>Sale vehicle #{r.vehicle_id} · Trade vehicle #{r.trade_vehicle_id} · Human sale price ${esc(r.sale_price)} · Appraisal ${esc(r.appraisal)} · Credit ${esc(r.credit)} · Sale ID {esc(r.sale_id)}</p>'
        b+='</div>'
        if r.kind=='SERVICE':
            b+='<div class="card"><h3>Historical technician-note suggestions</h3>'+table(['Prior service','Location','Opened','Similarity (not risk)','Review','Source'],[[*row(o.service_order_id,loc,o.opened_on,n.similarity,n.review_status),link(f'/documents/{doc.document_id}','Open original note')] for n,o,doc,loc in notes])+'</div>'
        b+='<div class="card"><h3>External campaign evidence</h3><p class="muted">All associations are potential year/make/model matches. Source labels override model output; ambiguous labels go to manual review. No candidate does not mean no recall.</p>'+table(['Evidence','Vehicle','Campaign','Suggested category','Basis','ML output','Human category','Reference'],evidence_rows)+'</div>'
        if r.state=='PENDING':
            f=field('actor','Technician name',value='Technician A')+area('findings','Investigation findings / source verification notes','Reviewed available source evidence; fictional investigation only.')
            for n,o,doc,loc in notes:f+=f'<label><input type="checkbox" name="relevant_ids" value="{n.id}"> Prior note #{o.service_order_id} is relevant</label>'
            if ev:f+=options('override_id','Optional evidence to correct',[('','No override')]+[(x.id,f'{camp.campaign_no} · {x.route_category}') for x,camp,pred in ev])+options('override_category','Human reviewed category',[(x,x) for x in ml.CLASSES+['MANUAL_COMPONENT_REVIEW']])
            b+='<div class="card"><h3>Technician review</h3>'+form(f'/requests/{id}/review',f,'Record review')+'</div>'
        elif r.state=='REVIEWED':
            f=field('actor','Manager name',value='Manager A')+options('decision','Disposition',[('DEFER','Defer / require further verification'),('COMPLETE','Complete fictional workflow')])+area('reason','Decision rationale','Reviewed technician findings; document simulated disposition.')+'<label><input type="checkbox" name="verified" value="1"> I acknowledge this is a fictional administrative decision, not actual VIN verification or vehicle safety clearance.</label>'
            if r.kind=='TRADE_IN':f+=field('incoming_ask','Human-set asking price for acquired trade-in ($)','number','10000',False)
            b+='<div class="card"><h3>Manager disposition</h3>'+form(f'/requests/{id}/disposition',f,'Record decision')+'</div>'
        b+='<div class="card"><h3>Audit trail</h3>'+table(['Time (UTC)','Actor','Role','From','To','Detail'],[row(x.at,x.actor,x.role,x.from_state,x.to_state,x.detail) for x in events])+'</div>'
        if ev and r.state in ("COMPLETED","DEFERRED"): b+=feedback_panel(s,id)
        return shell('Request',b)
@app.post('/requests/{id}/review')
async def post_review(id:int,request:Request):
    f=await request.form()
    try:return back(w.review(id,f['actor'],f['findings'],f.getlist('relevant_ids'),f.get('override_id') or None,f.get('override_category')))
    except Exception as e:return error(e)
@app.post('/requests/{id}/disposition')
async def post_disposition(id:int,request:Request):
    f=await request.form()
    try:return back(w.disposition(id,f['actor'],f['decision'],f['reason'],f.get('verified')=='1',f.get('incoming_ask')))
    except Exception as e:return error(e)
@app.get('/documents/{id}')
def document(id:int):
    with db.Session() as s:
        d=s.get(db.documents,id)
        if not d or d.mime_type!='text/plain':return error('Only linked text notes are available in this view')
        try:
            data=storage().get(d.blob_path)
            if digest(data)!=d.sha256:raise ValueError('Document hash mismatch')
            return shell('Original note',f'<h2>Original note #{id}</h2><p class="wrap">{esc(d.blob_path)} · SHA-256 verified: {esc(d.sha256)}</p><div class="card"><pre>{esc(data.decode("utf-8"))}</pre></div>')
        except Exception as e:return error(e)
@app.get('/pipeline')
def pipeline_view():
    with db.Session() as s:
        d=list(s.scalars(select(db.dataset_versions).order_by(db.dataset_versions.id)));m=list(s.scalars(select(db.model_versions).order_by(db.model_versions.id)));runs=list(s.scalars(select(db.pipeline_runs).order_by(db.pipeline_runs.id.desc()).limit(50)))
        b='<h2>Data stewardship</h2><p>Independently published source versions and model artifacts; no training occurs in an employee request.</p>'
        if DEMO_REPLAY:b+='<div class="warning">Historical replay of the Part III public extract. One source label is intentionally masked to demonstrate text-only fallback. Evaluation is exploratory, not new independent evidence.</div>'
        b+='<div class="card"><h3>Dataset versions</h3>'+table(['ID','Type','Rows','Path','Digest'],[row(x.id,x.source_kind,x.row_count,x.path,x.sha256[:16]+'…') for x in d])+'</div><div class="card"><h3>Model registry</h3>'+table(['Version','Status','Training campaigns','Evaluation and provenance'],[[esc(x.name),esc(x.status),esc(len(json.loads(x.train_ids))),f'<details><summary>Metrics and gate IDs</summary><pre>{esc(json.dumps(json.loads(x.metrics),indent=2))}</pre></details>'] for x in m])+'</div><div class="card"><h3>Pipeline runs</h3>'+table(['Run','Status','Dataset','Ended UTC','Detail'],[[*row(x.id,x.status,x.dataset_id,x.finished_at),f'<details><summary>Run result</summary><pre>{esc(json.dumps(json.loads(x.detail),indent=2))}</pre></details>'] for x in runs])+'</div>'
        return shell('Pipeline',b)

from . import assessment as ap

def choice(key,title,values):
    return '<div>'+options(key,title,[('','Choose…')]+values).replace('<select ','<select required ')+'</div>'

def feedback_panel(s,key):
    entry=s.execute(select(ap.F,ap.R.score,ap.A).select_from(ap.F)
        .outerjoin(ap.R,ap.R.request_id==ap.F.request_id)
        .outerjoin(ap.A,ap.A.request_id==ap.F.request_id).where(ap.F.request_id==key)).one_or_none()
    f,rating,action=entry or (None,None,None)
    b='<div class="card" id="feedback"><h3>Decision feedback</h3>'
    if not f:
        fields=field('actor','Manager name')
        fields+='<div class="formgrid">'+choice('score','Usefulness of external guidance',[(i,str(i)+{1:' · No help',5:' · Very helpful'}.get(i,'')) for i in range(1,6)])
        fields+=choice('decision','How suitable was the decision given the evidence at the time?',[(i,str(i)+{1:' · Unsuitable',3:' · Mixed',5:' · Highly suitable'}.get(i,'')) for i in range(1,6)])
        fields+=choice('fit','Was the guidance appropriate?',[('YES','Yes'),('PARTLY','Partly'),('NO','No')])
        fields+=choice('influence','Did it influence your decision?',[('YES','Yes'),('NO','No')])+'</div>'
        fields+='<label for="notes">What helped or fell short? (optional)</label><textarea id="notes" name="notes"></textarea>'
        b+=form(f'/requests/{key}/feedback',fields,'Save assessment')
    else:
        b+='<p>Decision suitability · '+(str(rating)+'/5' if rating else 'Unscored')+'</p>'
        b+=f'<p><b>{f.usefulness_score}/5</b> usefulness · Appropriate? {esc(f.suitability)} · Influenced decision? {"Yes" if f.influenced else "No"}</p><p>{esc(f.notes)}</p><small>{esc(f.rated_by)} · {f.rated_at} UTC</small>'
        if f.outcome:
            b+=f'<h3>Follow-up · {esc(f.outcome)}</h3><p>{esc(f.outcome_basis)}</p><small>{esc(f.assessed_by)} · {f.assessed_at} UTC</small>'
        else:
            fields=field('actor','Reviewer name')+choice('outcome','Did later evidence support the decision?',[('SUPPORTED','Yes'),('UNSUPPORTED','No')])+area('basis','Describe the follow-up evidence')
            b+='<h3>Outcome pending</h3>Leave pending until new evidence is available. This classroom assessment does not verify a VIN.'+form(f'/requests/{key}/outcome',fields,'Record follow-up')
    return b+link('/effectiveness','View decision effectiveness')+'</div>'+(action_panel(action,key) if f else '')

@app.post('/requests/{id}/feedback')
@app.post('/requests/{id}/outcome')
async def assessment_post(id:int,request:Request):
    data=await request.form()
    try:
        with db.Session.begin() as s:
            ap.record(s,id,data,request.url.path.endswith('/outcome'))
        return back(id)
    except Exception as exc:
        return error(exc)

def rate(n,d):
    return f'{100*n/d:.0f}% · {n}/{d}' if d else '—'

@app.get('/effectiveness')
def effectiveness(request:Request):
    q=request.query_params
    try:
        group=ap.cohort(q)
    except (ValueError,OverflowError):
        return error('Use valid filters and a start date on or before the end date.')
    with db.Session() as s:
        m=s.execute(ap.summary(group)).one()
        b='<h2>Decision effectiveness</h2><p>Completed and deferred decisions with external campaign evidence · Decision dates in UTC</p>'
        b+='<form class="card"><div class="formgrid" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">'
        for k,title,values in [('dealer','Dealership',dealer_opts(s)),('kind','Workflow',[(v,v.replace('_',' ').title()) for v in ('SERVICE','SAFETY','TRADE_IN')]),
            ('model','Model version',[(v.id,v.name) for v in s.scalars(select(ap.M).order_by(ap.M.id))]),
            ('source','Routing evidence',[(v,v) for v in ('Includes ML','Manual / official','Official only')])]:
            b+='<div>'+options(k,title,[('','All')]+values,q.get(k))+'</div>'
        for k,title in [('start','From'),('end','Through')]:
            b+='<div>'+field(k,title,'date',q.get(k,''),False)+'</div>'
        b+='</div><p><button>Apply filters</button> &nbsp; '+link('/effectiveness','Reset')+'</p></form>'
        cards=[('Decision suitability',f'{m.quality:.2f} / 5' if m.scored else '—',f'{m.scored} of {m.eligible} decisions scored'),
               ('Average usefulness',f'{m.mean:.2f} / 5' if m.rated else '—','Manager ratings'),
               ('Feedback coverage',rate(m.rated,m.eligible),'Rated decisions'),
               ('Appropriate guidance',rate(m.fit,m.rated),'Fully suitable among ratings'),
               ('Influenced decision',rate(m.influenced,m.rated),'Among ratings'),
               ('Decision supported',rate(m.supported,m.assessed),f'{m.rated-m.assessed} rated decisions pending follow-up'),
               ('ML routing changes',rate(m.changed,m.reviewed),'Changed ML categories per reviewed ML row')]
        b+='<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:12px">'
        for title,value,detail in cards:
            b+=f'<div class="metric"><b>{title}</b><div class="num">{value}</div><span class="muted">{detail}</span></div>'
        records=s.execute(select(group).order_by(group.c.at.desc(),group.c.id.desc())).all()
        b+='</div>'+watchlist(records)+'<div class="card" id="register"><h3>Decision register</h3><p>Open a request to rate guidance or document a later outcome. Each request counts once, even with multiple campaigns.</p>'
        rows=[]
        for x in records:
            rows.append([link(f'/requests/{x.id}',f'#{x.id}'),*row(x.at.date(),x.dealer,x.kind,x.decision,x.state,x.source,x.model,x.score or 'Unrated',x.suitability,x.outcome or ('Pending' if x.score else '—'))])
        b+=table(['Request','Decision','Dealer','Workflow','Decision score','Action','Evidence','Model','Usefulness','Guidance fit','Follow-up'],rows)
        b+='</div><p>“Includes ML” can include official labels. Other cases with ambiguous labels appear under manual / official. Model version identifies the screening run. Unchanged categories may simply be acknowledged. Follow-up reflects reviewer judgment. These simulated results cannot establish causal benefit.</p>'
        return shell('Decision effectiveness',b)

def action_panel(a,key):
    path=f'/requests/{key}/actions/'
    b='<div class="card" id="action"><h3>Corrective action</h3>'
    if not a:
        fields=choice('category','Review type',list(ap.CATEGORIES.items()))+field('owner','Assigned to')+area('plan','What should the owner investigate or change?')
        b+='<p>Assign a review if this case needs attention. A model review does not start retraining.</p>'+form(path+'open',fields,'Assign review')
    else:
        b+=f'<b>{esc(ap.CATEGORIES[a.category])}</b> · {esc(a.owner)} · {a.opened_at:%Y-%m-%d %H:%M} UTC<p>{esc(a.plan)}</p>'
        if not a.closed_at:
            b+=form(path+'close',field('closer','Completed by')+area('resolution','What was done and what did you find?'),'Mark completed')
        else:
            b+=f'<h3>Completed</h3>{esc(a.closed_by)} · {a.closed_at:%Y-%m-%d %H:%M} UTC<p>{esc(a.resolution)}</p>'
            if not a.impact:
                b+=form(path+'check',field('checker','Checked by')+choice('impact','How did subsequent performance change?',list(ap.IMPACTS.items()))+area('proof','Describe comparable cases, dates and results before and after the change'),'Save impact review')
            else:
                b+=f'<h3>Impact review · {esc(ap.IMPACTS[a.impact])}</h3>{esc(a.checked_by)} · {a.checked_at:%Y-%m-%d %H:%M} UTC<p>{esc(a.basis)}</p>'
    return b+link('/effectiveness','Back to management dashboard')+'</div>'

@app.post('/requests/{id}/actions/{step}')
async def change_action(id:int,step:str,request:Request):
    data=await request.form()
    try:
        with db.Session.begin() as s:
            ap.intervene(s,id,step,data)
        return RedirectResponse(f'/requests/{id}#action',status_code=303)
    except Exception as exc:
        return error(exc)

def watchlist(records):
    b='<section class="card" id="reviews"><h3>Management review</h3>'
    b+='<p>Review scores of 1–2, unsupported decisions and changed ML categories. These signals prompt investigation. They do not prove an error.</p>'
    rows=[]
    for x in records:
        flags=ap.flags(x)
        if not flags and not x.category:continue
        status=('Rate first' if not x.score else 'Assign review') if not x.category else (
            'Open' if not x.closed_at else 'Check impact' if not x.impact else ap.IMPACTS[x.impact])
        rows.append([link(f'/requests/{x.id}'+('#action' if x.score else '#feedback'),f'#{x.id} · {status}'),
            *row(x.kind,', '.join(flags) or 'Manager referral',ap.CATEGORIES.get(x.category),x.owner)])
    b+=table(['Request / next step','Workflow','Reason','Review','Owner'],rows)
    b+='<h3>Workflow trends</h3><p>Flag an average below 3/5 with at least three scores for that metric. Smaller samples stay visible. Use the workflow filter above to inspect individual decisions.</p>'
    trends=[]
    for kind in sorted({x.kind for x in records}):
        values=[]
        for key in ('decision','score'):
            scores=[getattr(x,key) for x in records if x.kind==kind and getattr(x,key) is not None]
            n=len(scores)
            avg=sum(scores)/n if n else None
            label='Small sample' if n<3 else 'Review' if avg<3 else 'Monitor'
            values.append(f'{avg:.2f} / 5 · {n} rated · {label}' if n else 'Unrated')
        trends.append(row(kind,*values))
    return b+table(['Workflow','Decision suitability','Guidance usefulness'],trends)+'</section>'
