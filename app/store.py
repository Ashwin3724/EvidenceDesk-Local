"""SQLite persistence; each operation uses a short-lived transaction."""
from contextlib import closing
from pathlib import Path
from hashlib import sha256
import sqlite3
import uuid
from app.documents import parse_document, make_chunks


def connect(path):
    c=sqlite3.connect(path, timeout=30)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def init_db(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(path)) as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, sha256 TEXT NOT NULL UNIQUE,
            chunks INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS chunks (
              id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
              text TEXT NOT NULL, location TEXT NOT NULL, section INTEGER NOT NULL,
              start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL);
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(chunk_id UNINDEXED, document_id UNINDEXED, text);
            CREATE TABLE IF NOT EXISTS vectors (
              chunk_id TEXT PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
              model TEXT NOT NULL, vector BLOB NOT NULL);''')
        db.commit()

def clean_name(name):
    return Path(name.replace('\\','/')).name.replace('\x00','')[:180] or 'document.txt'

def add_document(db_path, name, contents):
    name=clean_name(name)
    sections=parse_document(name,contents)
    chunks=list(make_chunks(sections))
    digest=sha256(contents).hexdigest()
    doc_id=uuid.uuid4().hex
    with closing(connect(db_path)) as db:
        old=db.execute('SELECT id,name,chunks,created_at FROM documents WHERE sha256=?',(digest,)).fetchone()
        if old:return dict(old),True
        with db:
            db.execute('INSERT INTO documents(id,name,sha256,chunks) VALUES(?,?,?,?)',(doc_id,name,digest,len(chunks)))
            for item in chunks:
                cid=uuid.uuid4().hex
                db.execute('INSERT INTO chunks VALUES(?,?,?,?,?,?,?)',(cid,doc_id,item['text'],item['location'],item['section'],item['start'],item['end']))
                db.execute('INSERT INTO chunks_fts(chunk_id,document_id,text) VALUES(?,?,?)',(cid,doc_id,item['text']))
        row=db.execute('SELECT id,name,chunks,created_at FROM documents WHERE id=?',(doc_id,)).fetchone()
        return dict(row),False

def documents(db_path):
    with closing(connect(db_path)) as db:
        return [dict(r) for r in db.execute('SELECT id,name,chunks,created_at FROM documents ORDER BY created_at DESC,id')]

def delete_document(db_path,doc_id):
    with closing(connect(db_path)) as db:
        with db:
            db.execute('DELETE FROM chunks_fts WHERE document_id=?',(doc_id,))
            cur=db.execute('DELETE FROM documents WHERE id=?',(doc_id,))
            return cur.rowcount > 0

def selected_chunks(db_path, doc_id=None):
    sql='SELECT c.id,c.document_id,c.text,c.location,c.section,c.start_offset,c.end_offset,d.name FROM chunks c JOIN documents d ON d.id=c.document_id'
    args=[]
    if doc_id: sql+=' WHERE c.document_id=?';args=[doc_id]
    with closing(connect(db_path)) as db:return [dict(r) for r in db.execute(sql,args)]
