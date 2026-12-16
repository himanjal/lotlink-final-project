"""Offline regression tests for the vehicle recall lookup."""
import json
import pytest
import requests
from lotlink import fetch_nhtsa as api

def response(code, body):
    res = requests.Response()
    res.status_code = code
    res._content = body if isinstance(body,bytes) else json.dumps(body).encode()
    return res

@pytest.mark.parametrize('code,count', [(400,0),(400,'0'),(200,0)])
def test_empty_lookup(code,count):
    body = {'Count':count,'results':[]}
    assert api.parse_recall_response(response(code,body)) == body

def test_positive_lookup():
    data = {'Count':1,'results':[{'NHTSACampaignNumber':'example'}]}
    assert api.parse_recall_response(response(200,data)) == data

@pytest.mark.parametrize('body', [
    {'Count':0}, {'results':[]}, {'Count':1,'results':[]},
    {'Count':0,'results':[{}]}, {'Count':False,'results':[]},
    {'Count':0,'results':None}, b'bad gateway', None])
def test_other_bad_requests_raise(body):
    with pytest.raises(requests.HTTPError):
        api.parse_recall_response(response(400,body))

@pytest.mark.parametrize('code',[403,404,429,500,503])
def test_other_http_errors_raise(code):
    with pytest.raises(requests.HTTPError):
        api.parse_recall_response(response(code,{'Count':0,'results':[]}))

def test_inconsistent_success_raises():
    with pytest.raises(ValueError):
        api.parse_recall_response(response(200,{'Count':2,'results':[{}]}))

def test_all_empty_roster_is_not_published(monkeypatch):
    monkeypatch.setattr(api,'DEMO_REPLAY',False)
    monkeypatch.setattr(api.time,'sleep',lambda _:None)
    monkeypatch.setattr(requests.Session,'get',lambda *a,**kw:response(400,{'Count':0,'results':[]}))
    monkeypatch.setattr(api,'storage',lambda:pytest.fail('Empty snapshot reached storage'))
    with pytest.raises(ValueError,match='Empty aggregate'):
        api.fetch()

def test_captured_nhtsa_diagnostic():
    from pathlib import Path
    diagnostic = Path(__file__).resolve().parents[1]/'evidence/team_live_fetch/nhtsa_api_diagnostic.txt'
    samples = [json.loads(line) for line in diagnostic.read_text().splitlines() if line.startswith('{"Count"')]
    assert [s['Count'] for s in samples] == [0,2]
    for code,body in zip([400,200],samples):
        assert api.parse_recall_response(response(code,body)) == body
