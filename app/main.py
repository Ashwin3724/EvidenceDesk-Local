"""Single-user, loopback-only document Q&A."""
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
import logging
import os
import time

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.config import Settings, ROOT
from app.documents import MAX_BYTES, DocumentError
from app.store import init_db, add_document, documents, delete_document
from app.search import retrieve
from app.answers import ai_answer, extract_answer, ProviderError

logger=logging.getLogger('evidence_desk')
STATIC=ROOT/'app'/'static'

class AskRequest(BaseModel):
    question: str=Field(min_length=1,max_length=1200)
    document_id: str | None=None
    @field_validator('question')
    @classmethod
    def not_blank(cls,value):
        if not value.strip():raise ValueError('Enter a question.')
        return value.strip()

class PathRequest(BaseModel):
    path: str=Field(min_length=1,max_length=4096)
class TextRequest(BaseModel):
    name: str=Field(default='Pasted text.txt',max_length=180)
    text: str=Field(min_length=1,max_length=2_000_000)

def create_app(settings=None):
    cfg=settings or Settings.from_env()
    init_db(cfg.db_path)
    app=FastAPI(title='EvidenceDesk Local',version='2.0.0')
    app.state.settings=cfg
    app.mount('/static',StaticFiles(directory=STATIC),name='static')

    @app.middleware('http')
    async def local_only(request: Request,call_next):
        # Reject browser requests from other origins and DNS-rebinding hostnames.
        # This complements, not replaces, binding the server to 127.0.0.1.
        if request.url.hostname not in ('127.0.0.1','localhost','::1'):
            return JSONResponse({'detail':'EvidenceDesk is a local-only application.'},status_code=403)
        origin=request.headers.get('origin')
        if origin:
            o=urlsplit(origin)
            expected=request.url
            origin_port=o.port or (443 if o.scheme=='https' else 80)
            target_port=expected.port or (443 if expected.scheme=='https' else 80)
            if o.scheme!=expected.scheme or o.hostname!=expected.hostname or origin_port!=target_port:
                return JSONResponse({'detail':'Cross-origin requests are not allowed.'},status_code=403)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        if request.url.path not in ('/docs','/openapi.json'):
            response.headers['Content-Security-Policy']="default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
        return response

    @app.get('/',include_in_schema=False)
    def home():return FileResponse(STATIC/'index.html')

    @app.get('/api/status')
    def status():
        configured=(cfg.provider=='extractive' or (cfg.provider=='openai' and bool(cfg.openai_key)) or (cfg.provider=='gemini' and bool(cfg.gemini_key)))
        return {'provider':cfg.provider,'configured':configured,'semantic_enabled':cfg.semantic,
                'semantic_model':'BAAI/bge-small-en-v1.5' if cfg.semantic else None,
                'file_limit_mb':20,'document_count':len(documents(cfg.db_path))}

    @app.get('/api/documents')
    def list_documents():return {'documents':documents(cfg.db_path)}

    def save(name,data):
        try:
            doc,duplicate=add_document(cfg.db_path,name,data)
            return {'document':doc,'duplicate':duplicate}
        except DocumentError as e:raise HTTPException(400,str(e)) from e

    @app.post('/api/documents/upload')
    async def upload(file:UploadFile=File(...)):
        data=await file.read(MAX_BYTES+1)
        await file.close()
        return save(file.filename or 'document.txt',data)

    @app.post('/api/documents/path')
    def from_path(body:PathRequest):
        try:
            p=Path(body.path).expanduser()
            if not p.is_file():raise HTTPException(400,'That path does not point to a readable file on this computer.')
            if p.stat().st_size>MAX_BYTES:raise HTTPException(400,'The file exceeds the 20 MB limit.')
            with p.open('rb') as f:data=f.read(MAX_BYTES+1)
            return save(p.name,data)
        except HTTPException:raise
        except OSError as e:raise HTTPException(400,'Could not read that file. Check the path and permissions.') from e

    @app.post('/api/documents/text')
    def from_text(body:TextRequest):
        name=body.name.strip() or 'Pasted text.txt'
        if not Path(name).suffix:name+='.txt'
        return save(name,body.text.encode('utf-8'))

    @app.post('/api/documents/sample')
    def sample():return save('sample.txt',(ROOT/'examples'/'sample.txt').read_bytes())

    @app.delete('/api/documents/{doc_id}')
    def remove(doc_id:str):
        if not delete_document(cfg.db_path,doc_id):raise HTTPException(404,'Document not found.')
        return {'deleted':True}

    @app.post('/api/ask')
    def ask(body:AskRequest):
        started=time.perf_counter()
        existing=documents(cfg.db_path)
        if not existing:raise HTTPException(400,'Add a document first.')
        if body.document_id and not any(d['id']==body.document_id for d in existing):
            raise HTTPException(404,'The selected document no longer exists.')
        try:passages,search_mode,warning=retrieve(cfg,body.question,body.document_id)
        except Exception as e:
            logger.exception('Retrieval failed')
            raise HTTPException(500,'Search failed. Please try again.') from e
        if not passages:
            return {'mode':cfg.provider,'status':'no_evidence','message':'No matching evidence found in the selected documents. Try different wording.',
                    'claims':[],'citations':[],'search_mode':search_mode,'warning':warning}
        try:
            claims=extract_answer(body.question,passages,cfg if search_mode=='hybrid' else None) if cfg.provider=='extractive' else ai_answer(cfg,body.question,passages)
        except ProviderError as e:raise HTTPException(502,str(e)) from e
        ids={i for c in claims for i in c['citation_ids']}
        citations=[{**p,'number':n} for n,p in enumerate((p for p in passages if p['id'] in ids),1)]
        return {'mode':cfg.provider,'status':'answered' if claims else 'no_evidence',
                'message':('Selected excerpts from your documents.' if cfg.provider=='extractive' else 'AI answer based on retrieved passages. Verify the sources.') if claims else 'The selected evidence did not support an answer.',
                'claims':claims,'citations':citations,'search_mode':search_mode,'warning':warning,
                'elapsed_ms':round((time.perf_counter()-started)*1000)}
    return app

app=create_app()
