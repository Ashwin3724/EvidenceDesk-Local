"""Keyword search and optional real local embeddings with reciprocal rank fusion."""
from contextlib import closing
from functools import lru_cache
import re
import math
import struct
from app.store import connect, selected_chunks

MODEL='BAAI/bge-small-en-v1.5'
STOP={'a','an','and','are','as','at','be','by','can','could','do','does','for','from','how','i','in','is','it','me','my','of','on','or','tell','that','the','their','this','to','what','when','where','which','who','will','with','you'}

def keywords(text):
    return [w for w in re.findall(r'[^\W_]+',text.lower(),re.UNICODE) if len(w)>1 and w not in STOP][:32]

def keyword_rank(db_path,question,doc_id=None,limit=30):
    terms=keywords(question)
    if not terms:return []
    query=' OR '.join('"'+w+'"' for w in terms)
    sql='SELECT chunk_id FROM chunks_fts WHERE chunks_fts MATCH ?'
    args=[query]
    if doc_id:sql+=' AND document_id=?';args.append(doc_id)
    sql+=' ORDER BY bm25(chunks_fts) LIMIT ?';args.append(limit)
    with closing(connect(db_path)) as db:
        return [r[0] for r in db.execute(sql,args)]

def fusion(*ranks,limit=5):
    scores={}
    for rank in ranks:
        for i,cid in enumerate(rank,1):scores[cid]=scores.get(cid,0)+1/(60+i)
    return [i for i,_ in sorted(scores.items(), key=lambda x:(-x[1],x[0]))[:limit]]

@lru_cache(maxsize=1)
def model(cache_dir):
    try:from fastembed import TextEmbedding
    except ImportError as e:raise RuntimeError('Local semantic search needs the optional fastembed package. See README.') from e
    try:return TextEmbedding(model_name=MODEL,cache_dir=cache_dir,threads=2)
    except Exception as e:raise RuntimeError('Could not load the local embedding model. First use may require internet; see README.') from e

def encode(v):return struct.pack('<%sf'%len(v),*v)
def decode(b):return struct.unpack('<%sf'%(len(b)//4),b)
def dot(a,b):
    if len(a)!=len(b):raise ValueError('Embedding dimensions do not match')
    na=math.sqrt(sum(x*x for x in a));nb=math.sqrt(sum(x*x for x in b))
    return sum(x*y for x,y in zip(a,b))/(na*nb) if na and nb else 0.0

def semantic_rank(cfg,question,chunks,limit=30):
    if not chunks:return []
    encoder=model(str(cfg.cache_dir))
    with closing(connect(cfg.db_path)) as db:
        known={r['chunk_id']:r['vector'] for r in db.execute('SELECT chunk_id,vector FROM vectors WHERE model=?',(MODEL,))}
    missing=[c for c in chunks if c['id'] not in known]
    if missing:
        vectors=list(encoder.embed([c['text'] for c in missing],batch_size=32))
        with closing(connect(cfg.db_path)) as db:
            with db:
                for c,v in zip(missing,vectors):
                    b=encode(v);known[c['id']]=b
                    db.execute('INSERT OR REPLACE INTO vectors(chunk_id,model,vector) VALUES(?,?,?)',(c['id'],MODEL,b))
    query=list(encoder.query_embed([question]))[0]
    scored=[(c['id'],dot(query,decode(known[c['id']]))) for c in chunks]
    return [cid for cid,score in sorted(scored,key=lambda x:(-x[1],x[0]))[:limit]]

def retrieve(cfg,question,doc_id=None,limit=5):
    chunks=selected_chunks(cfg.db_path,doc_id)
    if not chunks:return [], 'keyword', None
    keys=keyword_rank(cfg.db_path,question,doc_id)
    warning=None;used='keyword'
    if cfg.semantic:
        try:
            dense=semantic_rank(cfg,question,chunks)
            ids=fusion(keys,dense,limit=limit);used='hybrid'
        except Exception as e:
            # A model download/import error must not make the offline app unusable.
            ids=keys[:limit];warning=str(e) if isinstance(e,RuntimeError) else 'Semantic search failed; using keyword search.'
    else:ids=keys[:limit]
    lookup={c['id']:c for c in chunks}
    return [lookup[i] for i in ids],used,warning
