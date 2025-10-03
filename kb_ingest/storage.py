
from __future__ import annotations
from typing import Iterable
from sqlalchemy import create_engine, select, delete
from sqlalchemy.orm import Session
from .models import Base, DocumentORM, ChunkORM, AnnotationORM
from .config import settings

def get_engine():
    url = f"sqlite:///{settings.sqlite_path}" if not settings.pg_dsn else settings.pg_dsn
    return create_engine(url, future=True)

def init_db():
    engine = get_engine(); Base.metadata.create_all(engine); return engine

def persist_document(doc) -> int:
    engine = get_engine()
    with Session(engine) as db:
        d = DocumentORM(
            source=doc.source, title=doc.title, raw_url=doc.raw_url, language=doc.language,
            tags=",".join(doc.tags or []), checksum=doc.checksum, etag=doc.etag, last_modified=doc.last_modified
        )
        db.add(d); db.flush()
        for c in doc.chunks:
            db.add(ChunkORM(document_id=d.id, seq=c.seq, heading=c.heading, text=c.text, token_estimate=c.token_estimate))
        db.commit(); return d.id

def persist_annotations(doc_id: int, chunk_annotations: dict[int, list[tuple[str, str]]]):
    engine = get_engine()
    with Session(engine) as db:
        for seq, items in chunk_annotations.items():
            co = db.execute(select(ChunkORM).where(ChunkORM.document_id == doc_id, ChunkORM.seq == seq)).scalar_one()
            for kind, content in items:
                db.add(AnnotationORM(chunk_id=co.id, kind=kind, content=content))
        db.commit()

def iter_chunks(limit: int = 100):
    engine = get_engine()
    with Session(engine) as db:
        q = db.execute(select(ChunkORM).order_by(ChunkORM.id).limit(limit))
        for row in q.scalars(): yield row

def export_jsonl(path: str):
    import json
    engine = get_engine()
    with Session(engine) as db, open(path, "w", encoding="utf-8") as f:
        docs = db.execute(select(DocumentORM)).scalars().all()
        for d in docs:
            chunks = db.execute(select(ChunkORM).where(ChunkORM.document_id==d.id).order_by(ChunkORM.seq)).scalars().all()
            for c in chunks:
                anns = db.execute(select(AnnotationORM).where(AnnotationORM.chunk_id==c.id)).scalars().all()
                rec = {
                    "doc_id": d.id, "source": d.source, "title": d.title, "raw_url": d.raw_url,
                    "tags": d.tags.split(",") if d.tags else [], "chunk_seq": c.seq, "heading": c.heading, "text": c.text,
                    "annotations": {a.kind: a.content for a in anns},
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def upsert_remote_headers(raw_url: str, etag: str|None, last_modified: str|None):
    if not raw_url: return
    engine = get_engine()
    with Session(engine) as db:
        doc = db.execute(select(DocumentORM).where(DocumentORM.raw_url==raw_url).order_by(DocumentORM.id.desc())).scalars().first()
        if doc:
            doc.etag = etag; doc.last_modified = last_modified
            db.commit()

def find_latest_by_url(raw_url: str):
    engine = get_engine()
    with Session(engine) as db:
        return db.execute(select(DocumentORM).where(DocumentORM.raw_url==raw_url).order_by(DocumentORM.id.desc())).scalars().first()

def delete_document(doc_id: int) -> bool:
    engine=get_engine()
    with Session(engine) as db:
        r = db.execute(delete(DocumentORM).where(DocumentORM.id==doc_id))
        db.commit()
        return r.rowcount > 0
