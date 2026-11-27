from dataclasses import replace
import json
import pytest
from app.answers import ai_answer,ProviderError

class FakeResponse:
    def __init__(self,data):self.data=data
    def raise_for_status(self):pass
    def json(self):return self.data

class FakeClient:
    payload=None
    def __init__(self,**kwargs):pass
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def post(self,url,headers,json):
        self.__class__.payload=(url,headers,json)
        content={'abstain':False,'claims':[{'text':'The answer','citation_ids':['known']}]}
        if 'openai.com' in url:return FakeResponse({'choices':[{'finish_reason':'stop','message':{'content':__import__('json').dumps(content)}}]})
        return FakeResponse({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':__import__('json').dumps(content)}]}}]})

@pytest.mark.parametrize('provider',['openai','gemini'])
def test_provider_payloads_and_valid_citations(cfg,monkeypatch,provider):
    monkeypatch.setattr('app.answers.httpx.Client',FakeClient)
    cfg=replace(cfg,provider=provider,openai_key='fake',gemini_key='fake')
    claims=ai_answer(cfg,'Q',[{'id':'known','text':'evidence'}])
    assert claims[0]['citation_ids']==['known']
    assert 'instructions' in str(FakeClient.payload[2])

def test_rejects_unknown_citation(cfg,monkeypatch):
    monkeypatch.setattr('app.answers.httpx.Client',FakeClient)
    with pytest.raises(ProviderError):ai_answer(replace(cfg,provider='openai',openai_key='fake'),'Q',[{'id':'different','text':'evidence'}])

def test_missing_key_fails_cleanly(cfg):
    with pytest.raises(ProviderError,match='OPENAI_API_KEY'):ai_answer(replace(cfg,provider='openai'),'Q',[{'id':'x','text':'text'}])
