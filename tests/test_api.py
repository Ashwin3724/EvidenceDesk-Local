import base64
from pathlib import Path
F=Path(__file__).parent/'fixtures'

def test_sample_to_answer_and_delete(client):
    add=client.post('/api/documents/sample');assert add.status_code==200
    doc=add.json()['document'];assert not add.json()['duplicate']
    repeat=client.post('/api/documents/sample');assert repeat.json()['duplicate']
    r=client.post('/api/ask',json={'question':'How much are meals reimbursed per day?','document_id':doc['id']})
    assert r.status_code==200,r.text
    answer=r.json();assert answer['mode']=='extractive' and answer['status']=='answered'
    assert answer['citations'] and any('45 dollars' in c['text'] for c in answer['claims'])
    source={c['id']:c for c in answer['citations']}
    for claim in answer['claims']:
        assert all(i in source and claim['text'] in source[i]['text'] for i in claim['citation_ids'])
    assert client.delete('/api/documents/'+doc['id']).status_code==200
    assert not client.get('/api/documents').json()['documents']
    assert client.post('/api/ask',json={'question':'What is the policy?'}).status_code==400

def test_upload_pdf_docx_and_selection(client):
    for name in ['guide.pdf','guide.docx']:
        r=client.post('/api/documents/upload',files={'file':(name,base64.b64decode((F/(name+'.b64')).read_text()))});assert r.status_code==200,r.text
    docs=client.get('/api/documents').json()['documents']
    pdf=next(d for d in docs if d['name']=='guide.pdf')
    r=client.post('/api/ask',json={'question':'What is the registration fee?','document_id':pdf['id']})
    assert r.status_code==200 and r.json()['citations'][0]['location']=='Page 1'
    assert all(c['name']=='guide.pdf' for c in r.json()['citations'])

def test_paste_and_local_path(client,tmp_path):
    p=tmp_path/'local.md';p.write_text('# Expense\nReceipts are required for all expenses.\n{* broken *}\n')
    r=client.post('/api/documents/path',json={'path':str(p)});assert r.status_code==200
    q=client.post('/api/ask',json={'question':'When are receipts required?'})
    assert q.status_code==200 and '{*' not in str(q.json())
    r=client.post('/api/documents/text',json={'name':'notes','text':'Invoices must be submitted within 20 days.'})
    assert r.status_code==200 and r.json()['document']['name']=='notes.txt'

def test_unsupported_files_and_empty_library(client):
    assert client.post('/api/documents/upload',files={'file':('bad.exe',b'evil')}).status_code==400
    assert client.post('/api/documents/path',json={'path':'/not/a/file'}).status_code==400
    assert client.post('/api/ask',json={'question':'hello'}).status_code==400

def test_no_evidence(client):
    client.post('/api/documents/sample')
    r=client.post('/api/ask',json={'question':'What are the mitochondria zygomorphic flugelhorns?'})
    assert r.status_code==200 and r.json()['status']=='no_evidence' and not r.json()['claims']

def test_origin_and_host_protection(client):
    assert client.get('/api/status',headers={'Origin':'https://attacker.example'}).status_code==403
    assert client.get('/api/status',headers={'Host':'evil.example'}).status_code==403
    assert client.get('/api/status',headers={'Origin':'http://127.0.0.1:8000'}).status_code==200

def test_unknown_document(client):
    client.post('/api/documents/sample')
    assert client.post('/api/ask',json={'question':'What is the policy?','document_id':'missing'}).status_code==404

def test_semantic_search_and_extractive_paraphrase(cfg,monkeypatch):
    from dataclasses import replace
    from fastapi.testclient import TestClient
    from app.main import create_app
    class DummyEncoder:
        def embed(self,texts,**kwargs):
            return iter([[1.0,0.0] if 'remotely' in text else [0.0,1.0] for text in texts])
        def query_embed(self,texts):return iter([[1.0,0.0] for _ in texts])
    monkeypatch.setattr('app.search.model',lambda _:DummyEncoder())
    c=TestClient(create_app(replace(cfg,semantic=True)),base_url='http://127.0.0.1:8000')
    c.post('/api/documents/text',json={'name':'office.txt','text':'Employees may work remotely two days per week.'})
    c.post('/api/documents/text',json={'name':'travel.txt','text':'Travel expenses are paid within a month.'})
    result=c.post('/api/ask',json={'question':'What is the telecommuting policy?'}).json()
    assert result['search_mode']=='hybrid' and result['status']=='answered'
    assert 'remotely' in result['claims'][0]['text']
    assert result['citations'][0]['name']=='office.txt'

def test_semantic_failure_falls_back_to_keyword(cfg,monkeypatch):
    from dataclasses import replace
    from fastapi.testclient import TestClient
    from app.main import create_app
    def unavailable(_):raise RuntimeError('Optional model not installed.')
    monkeypatch.setattr('app.search.model',unavailable)
    c=TestClient(create_app(replace(cfg,semantic=True)),base_url='http://127.0.0.1:8000')
    c.post('/api/documents/sample')
    result=c.post('/api/ask',json={'question':'What is the meal reimbursement?'}).json()
    assert result['search_mode']=='keyword' and 'not installed' in result['warning']
