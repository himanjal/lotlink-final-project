"""Editable DOT/SVG and formal BPMN 2.0 XML + diagram interchange."""
import csv,html,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
import cairosvg
from lotlink import db
from lotlink.config import ROOT
D=ROOT/'diagrams';D.mkdir(exist_ok=True)
HEADER='''digraph G { graph [bgcolor="white", pad=.18, nodesep=.26, ranksep=.43, splines=polyline, fontname="DejaVu Sans"]; node [shape=box, style="rounded,filled", fillcolor="#eef4f7", color="#50788d", fontname="DejaVu Sans", fontsize=11, margin=".14,.10"]; edge [color="#617f90",fontname="DejaVu Sans",fontsize=9,arrowsize=.72];'''
def dot(name,body):
    p=D/(name+'.dot');p.write_text(HEADER+'\n'+body+'\n}\n')
    for ext in ['png','svg']:subprocess.run(['dot','-T'+ext,'-Gdpi=170',str(p),'-o',str(D/(name+'.'+ext))],check=True)

dot('01_business_conceptual','''rankdir=TB;
 customer [label="Returning customer\nPurchase / service / trade-in",fillcolor="#e1eef2"];
 subgraph cluster_lots {label="Fictional ownership group"; color="#a8bbc6"; queens [label="Queens\nSales & inventory"]; brooklyn [label="Brooklyn\nSales & service"]; jersey [label="Jersey City\nSales & service"]; {rank=same;queens;brooklyn;jersey}}
 staff [label="Service advisor / salesperson\nInitiates request"]; tech [label="Technician\nReviews history & evidence"]; manager [label="Manager\nRecords disposition and feedback"];
 external [label="NHTSA public data\nExternal information provider",fillcolor="#e4f2ed",color="#4b8d80"];
 system [label="LotLink integration service\nShared ODS & review tasks",fillcolor="#d9e9f0"];
 customer -> queens; customer -> brooklyn; customer -> jersey;
 queens -> staff;brooklyn -> staff;jersey -> staff;staff -> system [label="request"]; external -> system [label="independent updates"]; system -> tech [label="evidence"];tech -> manager [label="findings"];manager -> system [label="decision",constraint=false];
''')
dot('02_business_logical','''rankdir=TB;
 vision [label="Vision: connected, traceable vehicle and customer decisions",fillcolor="#d9e9f0"];
 policy [label="Principles: preserve history | validate data | human accountability",fillcolor="#e4f2ed"];
 vision -> policy;
 subgraph cluster_value {label="Primary business capabilities";color="#a8bbc6"; inv [label="Product & inventory\nVehicle lifecycle / availability"]; sale [label="Sales & customer\nReturning customer / trade-in"]; service [label="Service\nInvestigate recurring concerns"]; {rank=same;inv;sale;service}}
 policy -> inv;policy -> sale;policy -> service;
 risk [label="Safety & risk review\nScreening, decision and outcome review",fillcolor="#e4f2ed"]; steward [label="Shared enterprise operations\nIdentity / provenance / model governance",fillcolor="#e4f2ed"];
 inv -> risk;sale -> risk;service -> risk;risk -> steward;
''')
dot('03_eda_current','''rankdir=TB;
 subgraph cluster {label="Current state — isolated source systems";color="#afbdc7"; q [label="Queens DMS\nCustomer / vehicle / sale"]; b [label="Brooklyn DMS\nCustomer / vehicle / service"]; j [label="Jersey City DMS\nCustomer / inventory / service"];{rank=same;q;b;j}}
 q -> manual [style=dashed];b -> manual [style=dashed];j -> manual [style=dashed];manual [label="Manual reconciliation\nIncomplete cross-location history",fillcolor="#fff0da",color="#b18956"];
 manual -> staff [label="Incomplete view"]; staff [label="Sales, service and inventory staff"];
''')
dot('04_eda_target','''rankdir=TB;
 {rank=same; q [label="Queens DMS"]; b [label="Brooklyn DMS"]; j [label="Jersey City DMS"]; ext [label="NHTSA public feed",fillcolor="#e4f2ed",color="#4b8d80"]}
 integrate [label="Source mapping / validation / identity review\nSynthetic exports represent existing systems"];
 lake [label="Azure Blob lake\nRaw source exports / notes / NHTSA",fillcolor="#e4f2ed",color="#4b8d80"];
 ods [label="PostgreSQL Enterprise ODS\n13 operational tables; stable canonical IDs",fillcolor="#d9e9f0"];
 worker [label="Independent Python worker\nValidate / predict / evaluate / publish",fillcolor="#e4f2ed"];
 analytics [label="Versioned analytical & workflow schema\nSource, model, task, event and decision feedback"];
 app [label="LotLink role workspaces\nService / safety / trade-in"];
 q -> integrate;b -> integrate;j -> integrate;integrate -> ods;integrate -> lake [label="retain raw"];
 ext -> lake; lake -> worker;worker -> analytics;ods -> analytics [label="linked via vehicle IDs"];ods -> app;analytics -> app;app -> ods [label="transactions",constraint=false];
''')
dot('05_application_architecture','''rankdir=TB;
 users [label="Advisor / salesperson / technician / manager / data steward"];
 web [label="Presentation: FastAPI + HTML forms\nWorkflow forms and effectiveness dashboard",fillcolor="#d9e9f0"];
 business [label="Application services\nState transitions / validation / immutable review evidence"];
 orm [label="Data access: SQLAlchemy ORM\nMapped classes / scoped sessions / joins"];
 pg [label="PostgreSQL 16 target\nOperational + historical analytics + lotlink_v4",fillcolor="#d9e9f0"];
 lake [label="Azure Blob Storage target\nPrivate source and artifact objects",fillcolor="#e4f2ed"];
 worker [label="Independent scheduled worker\nNHTSA ingest / SVM inference / gated retraining",fillcolor="#e4f2ed"];
 fetch [label="Optional daily official API producer",fillcolor="#e4f2ed"];
 users -> web;web -> business;business -> orm;orm -> pg;business -> lake [label="notes"]; lake -> worker;worker -> pg [label="atomic publish"];fetch -> lake;
 {rank=same;pg;lake;worker}
''')
dot('06_dikw','''rankdir=BT;
 data [label="DATA\nFictional transactions and service notes | real NHTSA raw records",fillcolor="#e9eef2"];
 info [label="INFORMATION\nCanonical vehicle histories | normalized campaign applicability\nVersioned source metadata and predictions",fillcolor="#e5f1ee"];
 know [label="KNOWLEDGE\nRanked prior notes | potential campaign matches | suggested specialty\nLabel precedence and source-linked evidence",fillcolor="#dceaf2"];
 wisdom [label="WISDOM\nHuman technician review and manager disposition\nProceed or defer, then assess guidance and outcomes",fillcolor="#d7e1f0"];
 data -> info [label="validate, link, transform"];info -> know [label="retrieve, classify, screen"];know -> wisdom [label="review and govern"];
''')
# Conceptual operational relationships (all original tables are documented in historical Part II ERDs).
body=['rankdir=LR;']
for name in db.TABLES:body.append(f'{name} [label="{name.replace("_"," ").title()}"];')
for t in db.md.tables.values():
    if t.name not in db.TABLES:continue
    for f in t.foreign_key_constraints:
        target=f.elements[0].target_fullname.split('.')[-2]
        if target in db.TABLES:
            c=f.elements[0].parent;parent='0..1' if c.nullable else '1';body.append(f'{target} -> {t.name} [label="{parent} : 0..N"];')
dot('07_operational_conceptual','\n'.join(body))
# New tables grouped in two logical diagrams, showing keys and FKs; data dictionary lists every attribute.
for name,selected in [('08_analytics_logical',{'dataset_versions','model_versions','pipeline_runs','external_campaigns','external_applicability','defect_predictions'}),('09_workflow_logical',{'workflow_requests','workflow_events','review_evidence','note_suggestions','decision_feedback','decision_ratings','corrective_actions'})]:
    b=['rankdir=LR; node [shape=record,style="filled",fillcolor="#edf4f7",fontsize=10];'];refs=set()
    for t in db.NEW_TABLES:
        if t.name not in selected:continue
        fields=['PK id']
        for c in t.columns:
            if c.name=='id':continue
            if c.foreign_keys:fields.append('FK '+c.name)
            elif t.name in ('decision_feedback','decision_ratings','corrective_actions') or c.name in {'campaign_no','status','state','kind','path','sha256','route','route_category','route_basis','reviewed_category','model_year','make_key','model_key','authoritative_category','similarity','review_status','created_at','row_count','name','category','actor','role','from_state','to_state','detail'}:fields.append(c.name)
        b.append(f'{t.name} [label="{{{t.name}|'+r'\l'.join(fields)+r'\l}}'+'"];')
        for f in t.foreign_key_constraints:
            col=f.elements[0].parent.name;ref=f.elements[0].target_fullname.split('.')[-2];refs.add(ref);column=f.elements[0].parent;parent='0..1' if column.nullable else '1';child='0..1' if column.unique or any(len(uc.columns)==1 and col in uc.columns.keys() for uc in t.constraints if uc.__class__.__name__=='UniqueConstraint') else '0..N';b.append(f'{ref} -> {t.name} [label="{col}  {parent}:{child}"];')
    for ref in refs-selected:b.append(f'{ref} [label="{{{ref}|referenced entity}}",fillcolor="#e9f2ed"];')
    dot(name,'\n'.join(b))

# Complete data dictionary for all new physical fields.
with (D/'part4_data_dictionary.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['table','attribute','sqlalchemy_type','nullable','primary_key','foreign_keys','unique'])
    for t in db.NEW_TABLES:
        for c in t.columns:w.writerow([t.name,c.name,str(c.type),c.nullable,c.primary_key,';'.join(x.target_fullname for x in c.foreign_keys),bool(c.unique)])

# Formal BPMN diagrams: nodes use BPMN event, userTask, serviceTask and XOR gateway symbols.
NS={'bpmn':'http://www.omg.org/spec/BPMN/20100524/MODEL','bpmndi':'http://www.omg.org/spec/BPMN/20100524/DI','dc':'http://www.omg.org/spec/DD/20100524/DC','di':'http://www.omg.org/spec/DD/20100524/DI'}
for k,v in NS.items():ET.register_namespace(k,v)
def E(parent,ns,tag,**attrib):return ET.SubElement(parent,f'{{{NS[ns]}}}{tag}',{k:str(v) for k,v in attrib.items()})
def process(name,title,lanes,nodes,edges,width=1500):
    # nodes: (id, type, lane index, x, label). Horizontal swimlanes with explicit BPMN DI.
    H=126;Y=58;W=width;left=160;height=Y+H*len(lanes)+25
    root=ET.Element(f'{{{NS["bpmn"]}}}definitions',{'id':'Definitions_'+name,'targetNamespace':'https://lotlink.example/bpmn'})
    proc=E(root,'bpmn','process',id='Process_'+name,name=title,isExecutable='false');ls=E(proc,'bpmn','laneSet',id='Lanes_'+name)
    boxes={};out_svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}"><defs><marker id="arr" markerWidth="10" markerHeight="7" refX="8" refY="3.5" orient="auto"><path d="M0 0 L9 3.5 L0 7Z" fill="#526d80"/></marker></defs><rect width="100%" height="100%" fill="white"/><text x="20" y="32" font-family="DejaVu Sans" font-size="21" font-weight="bold" fill="#16334c">{html.escape(title)}</text>']
    for i,l in enumerate(lanes):
        lane=E(ls,'bpmn','lane',id='Lane_'+str(i),name=l)
        for n in nodes:
            if n[2]==i:E(lane,'bpmn','flowNodeRef').text=n[0]
        yy=Y+H*i;out_svg.append(f'<rect x="10" y="{yy}" width="{W-20}" height="{H}" fill="{"#f8fafb" if i%2==0 else "white"}" stroke="#c4d0d7"/><rect x="10" y="{yy}" width="{left-10}" height="{H}" fill="#e7eff3" stroke="#c4d0d7"/>')
        import textwrap
        lines=textwrap.wrap(l,18)
        for j,line in enumerate(lines):out_svg.append(f'<text x="85" y="{yy+H/2+(j-(len(lines)-1)/2)*17}" text-anchor="middle" font-family="DejaVu Sans" font-size="15" font-weight="bold" fill="#24475c">{html.escape(line)}</text>')
    for nid,typ,lane,x,label in nodes:
        base='startEvent' if typ=='timer' else typ
        n=E(proc,'bpmn',base,id=nid,name=label)
        if typ=='timer':E(E(n,'bpmn','timerEventDefinition',id='Timer_'+nid),'bpmn','timeCycle').text='R/PT5S'
        for eid,src,dst,lab in edges:
            if dst==nid:E(n,'bpmn','incoming').text=eid
            if src==nid:E(n,'bpmn','outgoing').text=eid
        yy=Y+H*lane+H/2
        size=42 if typ in ['startEvent','endEvent','timer','exclusiveGateway'] else 134
        hh=42 if size==42 else 76;boxes[nid]=(x-size/2,yy-hh/2,size,hh,typ,label)
    for eid,src,dst,lab in edges:E(proc,'bpmn','sequenceFlow',id=eid,sourceRef=src,targetRef=dst,**({'name':lab} if lab else {}))
    diagram=E(root,'bpmndi','BPMNDiagram',id='Diagram_'+name);plane=E(diagram,'bpmndi','BPMNPlane',id='Plane_'+name,bpmnElement='Process_'+name)
    for i,l in enumerate(lanes):E(E(plane,'bpmndi','BPMNShape',id='LaneShape_'+str(i),bpmnElement='Lane_'+str(i),isHorizontal='true'),'dc','Bounds',x=10,y=Y+i*H,width=W-20,height=H)
    for eid,src,dst,lab in edges:
        x,y,w,h,*_=boxes[src];a,b,c,d,*_=boxes[dst];sy=y+h/2;dy=b+d/2;sx=x+w;dx=a
        if name=='13_bpmn_pipeline' and src=='g2' and dst=='p':
            sx=x+w/2;sy=y+h;pts=[(sx,sy),(sx,dy),(dx,dy)]
        elif sx>=dx: # backward/vertical path routed from bottom or top
            if abs((x+w/2)-(a+c/2))<25:
                sx=x+w/2;dx=a+c/2;sy=y+h if dy>sy else y;dy=b if dy>sy else b+d;pts=[(sx,sy),(dx,dy)]
            else:pts=[(sx,sy),(max(sx,dx)+18,sy),(max(sx,dx)+18,dy),(dx,dy)]
        elif abs(sy-dy)<1:pts=[(sx,sy),(dx,dy)]
        else:mid=(sx+dx)/2;pts=[(sx,sy),(mid,sy),(mid,dy),(dx,dy)]
        ed=E(plane,'bpmndi','BPMNEdge',id='Edge_'+eid,bpmnElement=eid)
        for px,py in pts:E(ed,'di','waypoint',x=px,y=py)
        out_svg.append('<polyline points="'+' '.join(f'{px},{py}' for px,py in pts)+'" fill="none" stroke="#526d80" stroke-width="1.8" marker-end="url(#arr)"/>')
        if lab:
            px=(pts[0][0]+pts[1][0])/2;py=pts[0][1]-8;out_svg.append(f'<text x="{px}" y="{py}" text-anchor="middle" font-family="DejaVu Sans" font-size="12" fill="#3f596a">{html.escape(lab)}</text>')
    import textwrap
    for nid,(x,y,w,h,typ,label) in boxes.items():
        shape=E(plane,'bpmndi','BPMNShape',id='Shape_'+nid,bpmnElement=nid);E(shape,'dc','Bounds',x=x,y=y,width=w,height=h)
        cx=x+w/2;cy=y+h/2
        if typ in ['startEvent','endEvent','timer']:
            out_svg.append(f'<circle cx="{cx}" cy="{cy}" r="{w/2-1}" fill="white" stroke="#3d786b" stroke-width="{3.5 if typ=="endEvent" else 1.7}"/>')
            if typ=='timer':out_svg.append(f'<circle cx="{cx}" cy="{cy}" r="12" fill="none" stroke="#3d786b"/><path d="M{cx} {cy-8} V{cy} L{cx+7} {cy+3}" stroke="#3d786b" fill="none"/>')
            out_svg.append(f'<text x="{cx}" y="{y+h+16}" text-anchor="middle" font-family="DejaVu Sans" font-size="12" fill="#385365">{html.escape(label)}</text>')
        elif typ=='exclusiveGateway':
            out_svg.append(f'<polygon points="{cx},{y} {x+w},{cy} {cx},{y+h} {x},{cy}" fill="#fff4df" stroke="#9c783e" stroke-width="1.7"/><path d="M{cx-7} {cy-7} L{cx+7} {cy+7} M{cx+7} {cy-7} L{cx-7} {cy+7}" stroke="#9c783e" stroke-width="2"/>')
            out_svg.append(f'<text x="{cx}" y="{y+h+17}" text-anchor="middle" font-family="DejaVu Sans" font-size="12" fill="#385365">{html.escape(label)}</text>')
        else:
            fill='#e6f1ee' if typ=='serviceTask' else '#e5eff4'
            out_svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="#50788d" stroke-width="1.5"/><text x="{x+8}" y="{y+12}" font-family="DejaVu Sans" font-size="9" fill="#567486">{"SYSTEM" if typ=="serviceTask" else "USER"}</text>')
            lines=textwrap.wrap(label,19)
            for j,line in enumerate(lines):out_svg.append(f'<text x="{cx}" y="{cy+3+(j-(len(lines)-1)/2)*15}" text-anchor="middle" font-family="DejaVu Sans" font-size="12.5" fill="#17354a">{html.escape(line)}</text>')
    out_svg.append('</svg>');svg=''.join(out_svg);(D/(name+'.svg')).write_text(svg);cairosvg.svg2png(bytestring=svg.encode(),write_to=str(D/(name+'.png')),scale=1.5)
    ET.indent(root);ET.ElementTree(root).write(D/(name+'.bpmn'),encoding='utf-8',xml_declaration=True)

# Each numbered flow exactly matches state transitions and real database actions.
process('10_bpmn_service','UC1 | Process a service request',['Service advisor','LotLink application','Technician','Manager'],[
 ('s','startEvent',0,190,'Start'),('a','userTask',0,300,'Enter service request'),('b','serviceTask',1,480,'Create order and store note'),('c','serviceTask',1,665,'Retrieve earlier notes and candidates'),('d','userTask',2,850,'Review and record findings'),('e','userTask',3,1035,'Record disposition'),('g','exclusiveGateway',3,1175,'Complete?'),('f','serviceTask',1,1310,'Close service order'),('de','serviceTask',3,1310,'Record deferral'),('end1','endEvent',1,1455,'Completed'),('end2','endEvent',3,1455,'Deferred')],[(f'f{i}',a,b,l) for i,(a,b,l) in enumerate([('s','a',''),('a','b',''),('b','c',''),('c','d',''),('d','e',''),('e','g',''),('g','f','yes'),('g','de','no'),('f','end1',''),('de','end2','')])])
process('11_bpmn_safety','UC2 | Conduct vehicle safety screening',['Sales / inventory','LotLink application','Technician','Manager'],[
 ('s','startEvent',0,190,'Start'),('a','userTask',0,300,'Open safety review'),('b','serviceTask',1,480,'Match current campaign reference'),('c','serviceTask',1,665,'Create specialty evidence tasks'),('d','userTask',2,850,'Review all evidence / correct'),('e','userTask',3,1035,'Decide or defer'),('g','exclusiveGateway',3,1175,'Current evidence?'),('f','serviceTask',1,1310,'Record fictional completion'),('de','serviceTask',3,1310,'Defer / reopen'),('end1','endEvent',1,1455,'Completed'),('end2','endEvent',3,1455,'Deferred')],[(f'f{i}',a,b,l) for i,(a,b,l) in enumerate([('s','a',''),('a','b',''),('b','c',''),('c','d',''),('d','e',''),('e','g',''),('g','f','yes'),('g','de','no / defer'),('f','end1',''),('de','end2','')])])
process('12_bpmn_trade','UC3 | Process a returning-customer trade-in',['Salesperson','LotLink application','Technician','Manager'],[
 ('s','startEvent',0,190,'Start'),('a','userTask',0,300,'Select customer, vehicles and prices'),('b','serviceTask',1,480,'Validate prior sale and stock'),('c','serviceTask',1,665,'Screen both vehicles'),('d','userTask',2,850,'Review evidence'),('e','userTask',3,1035,'Approve or defer'),('g','exclusiveGateway',3,1175,'Approve?'),('f','serviceTask',1,1310,'Commit sale, credit and inventory'),('de','serviceTask',3,1310,'Record deferral'),('end1','endEvent',1,1455,'Completed'),('end2','endEvent',3,1455,'Deferred')],[(f'f{i}',a,b,l) for i,(a,b,l) in enumerate([('s','a',''),('a','b',''),('b','c',''),('c','d',''),('d','e',''),('e','g',''),('g','f','yes'),('g','de','no'),('f','end1',''),('de','end2','')])])
process('13_bpmn_pipeline','AP1 | Independent external-data publication',['Scheduled worker','Model lifecycle','PostgreSQL ODS'],[
 ('s','timer',0,190,'Poll timer'),('a','serviceTask',0,300,'Read immutable input'),('g','exclusiveGateway',0,445,'Valid / new?'),('bad','endEvent',0,545,'Skip / reject'),('b','serviceTask',1,620,'Normalize and version'),('g2','exclusiveGateway',1,760,'Eligible labels?'),('c','serviceTask',1,900,'Fit candidate and evaluate'),('d','serviceTask',1,1060,'Promote or retain model'),('p','serviceTask',2,1240,'Publish active-model predictions'),('end','endEvent',2,1455,'Published')],[(f'f{i}',a,b,l) for i,(a,b,l) in enumerate([('s','a',''),('a','g',''),('g','bad','no'),('g','b','yes'),('b','g2',''),('g2','c','yes'),('g2','p','no'),('c','d',''),('d','p',''),('p','end','')])])
dot('14_feedback_conceptual','''rankdir=TB;
 request [label="Completed or deferred request"];
 evidence [label="External evidence"];
 rating [label="Decision feedback\nUsefulness, suitability and influence",fillcolor="#d9efed"];
 outcome [label="Later assessment\nEvidence, finding and reviewer"];
 request -> evidence [label="1 to 0..many"];
 request -> rating [label="1 to 0..1 when evidence exists"];
 score [label="Decision suitability\\n1 to 5"];
 task [label="Corrective action\\nOwner, resolution and impact"];
 rating -> score [label="1 to 0..1"];
 rating -> task [label="1 to 0..1"];
 rating -> outcome [label="optional fields on same row"];
''')
process('15_bpmn_effectiveness','AP2 | Assess a decision with external evidence after UC1, UC2 or UC3',['Manager','Application','Reviewer'],[
 ('s','startEvent',0,195,'Decision'),('rate','userTask',0,330,'Rate guidance and decision'),
 ('save','serviceTask',1,540,'Save one rating per request'),('pending','serviceTask',1,740,'Show pending outcome'),
 ('review','userTask',2,925,'Document later evidence when available'),('write','serviceTask',1,1110,'Save outcome and basis'),
 ('view','userTask',0,1300,'Compare filtered decisions'),('end','endEvent',0,1450,'Reviewed')],
 [(f'f{i}',a,b,'') for i,(a,b) in enumerate(zip(['s','rate','save','pending','review','write','view'],['rate','save','pending','review','write','view','end']))])
