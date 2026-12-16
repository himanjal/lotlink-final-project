import io,json
from pathlib import Path
import pandas as pd
import pytest
from sqlalchemy import select,func
from lotlink import db,ml,workflows as wf
from lotlink.config import ROOT
from lotlink.storage import storage,digest,check
from lotlink.pipeline import ingest,PREFIX
from scripts.stage_replay import stage
from scripts.optimization import physical_sql
@pytest.fixture(scope='module')
def parsed():return ml.parse((ROOT/'data/raw/external/nhtsa_recalls_sample.csv').read_bytes())
def test_raw_sample_count(parsed):assert parsed[0]==923 and len(parsed[1])==102
def test_multirow_campaign_dedup(parsed):assert any(len(c['keys'])>1 for c in parsed[1])
def test_ambiguous_source_not_auto_mapped(parsed):assert any(json.loads(c['source_labels']) and c['authoritative_category'] is None for c in parsed[1])
def test_invalid_input():
    with pytest.raises(ValueError):ml.parse(b'bad,file\n1,2\n')
def test_conflicting_descriptions():
    f=pd.read_csv(ROOT/'data/raw/external/nhtsa_recalls_sample.csv',dtype=str,keep_default_na=False).iloc[[0,0]].copy();f.iloc[1,f.columns.get_loc('DESC_DEFECT')]='different text'
    with pytest.raises(ValueError):ml.parse(f.to_csv(index=False).encode())
def test_path_traversal():
    for p in ('../secret','/etc/passwd','some/../../secret'):
        with pytest.raises(ValueError):check(p)
def test_immutable_storage():
    s=storage();s.put('part4/test/immut.txt',b'one');s.put('part4/test/immut.txt',b'one');assert s.get('part4/test/immut.txt')==b'one'
    with pytest.raises(ValueError):s.put('part4/test/immut.txt',b'two')
def test_database_original_counts():
    with db.Session() as s:assert sum(s.scalar(select(func.count()).select_from(getattr(db,t))) for t in db.TABLES)==675
def test_invalid_amount():
    for x in ('NaN','inf','-1','not money'):
        with pytest.raises(ValueError):wf.money(x)
def test_retrain_and_integrity():
    stage('both');a=ingest(f'{PREFIX}/01_initial_76.csv');b=ingest(f'{PREFIX}/02_replay_26.csv')
    assert a['status']==b['status']=='PUBLISHED';assert b['latest_campaigns']==102
    assert b['retrain']=='candidate promoted';assert b['train_n']==89 and b['gate_n']==9
    assert ingest(f'{PREFIX}/02_replay_26.csv')['status']=='SKIPPED'
    with db.Session() as s:
        m=db.active_model(s);assert digest(storage().get(m.path))==m.sha256
        assert not set(json.loads(m.train_ids))&set(json.loads(m.metrics)['gate_ids'])
def test_generated_postgres_schema():
    sql=physical_sql();assert sql.count('CREATE TABLE lotlink_v4.')==13
    assert 'REFERENCES lotlink.vehicles' in sql and 'REFERENCES lotlink_v4.external_campaigns' in sql and 'uq_v4_one_active_model' in sql

def test_feedback_requires_decision_and_evidence():
    from lotlink import assessment as ap
    data={'decision':'4','actor':'Reviewer','score':'3','fit':'YES','influence':'NO'}
    with db.Session() as s:
        request=db.workflow_requests(kind='SAFETY',vehicle_id=74,dealership_id=1,created_at=db.now(),
             state='PENDING',route='DATA_UNAVAILABLE',request_note='No campaign evidence')
        s.add(request)
        s.flush()
        with pytest.raises(ValueError):ap.record(s,request.id,data)
        request.state='DEFERRED'
        wf.event(s,request,'Manager','MANAGER','REVIEWED','DEFERRED','No evidence')
        s.flush()
        with pytest.raises(ValueError):ap.record(s,request.id,data)

def test_feedback_date_range():
    from lotlink import assessment as ap
    with pytest.raises(ValueError):ap.cohort({'start':'2026-12-12','end':'2026-12-10'})

def test_feedback_database_score_constraint():
    from sqlalchemy.exc import IntegrityError
    with db.Session() as s:
        request=db.workflow_requests(kind='SAFETY',vehicle_id=74,dealership_id=1,created_at=db.now(),
             state='DEFERRED',route='TEST',request_note='Constraint test')
        s.add(request)
        s.flush()
        s.add(db.decision_feedback(request_id=request.id,usefulness_score=0,suitability='YES',
             influenced=True,rated_by='Manager',rated_at=db.now(),notes=''))
        with pytest.raises(IntegrityError):s.flush()

def test_review_thresholds_and_small_groups():
    from types import SimpleNamespace
    from lotlink.web import watchlist
    from lotlink.assessment import flags
    def item(i,n):
        return SimpleNamespace(id=i,decision=n,score=3,changed=0,outcome=None,kind='SERVICE',
                               category=None,owner=None,closed_at=None,impact=None)
    cases=[item(i,2) for i in range(3)]
    assert '2.00 / 5 · 2 rated · Small sample' in watchlist(cases[:2])
    assert '2.00 / 5 · 3 rated · Review' in watchlist(cases)
    assert '3.00 / 5 · 3 rated · Monitor' in watchlist(cases)
    assert flags(item(1,3))==[]
    assert flags(item(1,2))==['Low decision score']
    assert 'Unrated' in watchlist([item(1,None)])
