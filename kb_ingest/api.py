
from __future__ import annotations
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from io import BytesIO
from sqlalchemy.orm import Session
from sqlalchemy import select
from .logging_setup import setup_logger
from .config import settings
from .storage import export_jsonl, init_db, get_engine, find_latest_by_url, delete_document, persist_document, persist_annotations
from .models import DocumentORM, ChunkORM, AnnotationORM
from .utils import html_to_text, estimate_tokens, smart_chunk, sha256, normalize_text
from .fetchers import get
from .annotators import annotate
from pydantic import BaseModel

logger = setup_logger(__name__)
app = FastAPI(title="CloudCurio KB Ingestion API", version="1.0.0")
templates = Jinja2Templates(directory=str(__import__("pathlib").Path(__file__).resolve().parent / "templates"))
init_db()

class IngestURL(BaseModel):
    url: str
    tags: str | None = None
    force: bool = False

class IngestPaste(BaseModel):
    source: str
    text: str
    tags: str | None = None

@app.get("/", response_class=HTMLResponse)
def admin_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "title": settings.admin_title, "allow_delete": settings.admin_allow_delete})

@app.post("/api/ingest/url")
def api_ingest_url(payload: IngestURL):
    html, ctype, final_url, etag, last_mod = get(payload.url)
    latest = find_latest_by_url(final_url)
    if latest and not payload.force and (latest.etag and etag == latest.etag or latest.last_modified and last_mod == latest.last_modified):
        return {"status": "skipped", "reason": "unchanged", "url": final_url}
    text, title = html_to_text(html)
    chunks=[(i, h, tx, estimate_tokens(tx)) for i,(h,tx) in enumerate(smart_chunk(text), start=1)]
    from pydantic import BaseModel
    class Chunk(BaseModel): seq:int; heading:str|None; text:str; token_estimate:int
    class Document(BaseModel):
        source:str; title:str|None; raw_url:str|None; language:str|None; tags:list[str]|None; checksum:str|None; chunks:list[Chunk]; etag:str|None; last_modified:str|None
    doc = Document(source=final_url, title=title, raw_url=final_url, language=None,
                   tags=[t.strip() for t in (payload.tags or "").split(",") if t.strip()], checksum=sha256(text),
                   chunks=[Chunk(seq=s, heading=h, text=tx, token_estimate=tok) for s,h,tx,tok in chunks],
                   etag=etag, last_modified=last_mod)
    doc_id = persist_document(doc)
    anns={}
    for s,h,tx,tok in chunks:
        res = annotate(tx); anns[s]=[("summary",res.summary),("labels",",".join(res.labels)),("comments","\n".join(res.comments))]
    persist_annotations(doc_id, anns)
    return {"status":"ok","doc_id":doc_id,"chunks":len(chunks),"url":final_url}

@app.post("/api/ingest/paste")
def api_ingest_paste(payload: IngestPaste):
    text = normalize_text(payload.text)
    chunks=[(i, h, tx, estimate_tokens(tx)) for i,(h,tx) in enumerate(smart_chunk(text), start=1)]
    from pydantic import BaseModel
    class Chunk(BaseModel): seq:int; heading:str|None; text:str; token_estimate:int
    class Document(BaseModel):
        source:str; title:str|None; raw_url:str|None; language:str|None; tags:list[str]|None; checksum:str|None; chunks:list[Chunk]
    doc = Document(source=payload.source, title=None, raw_url=None, language=None,
                   tags=[t.strip() for t in (payload.tags or "").split(",") if t.strip()], checksum=sha256(text),
                   chunks=[Chunk(seq=s, heading=h, text=tx, token_estimate=tok) for s,h,tx,tok in chunks])
    doc_id=persist_document(doc)
    anns={}
    for s,h,tx,tok in chunks:
        res = annotate(tx); anns[s]=[("summary",res.summary),("labels",",".join(res.labels)),("comments","\n".join(res.comments))]
    persist_annotations(doc_id, anns)
    return {"status":"ok","doc_id":doc_id,"chunks":len(chunks)}

@app.get("/export/jsonl")
def http_export_jsonl():
    tmp = "/mnt/data/kb_export.jsonl"
    export_jsonl(tmp)
    with open(tmp, "rb") as f:
        data = f.read()
    buf = BytesIO(); buf.write(data); buf.seek(0)
    return StreamingResponse(buf, media_type="application/jsonl", headers={"Content-Disposition": 'attachment; filename="kb.jsonl"'})

@app.get("/docs/list", response_class=HTMLResponse)
def docs_list(request: Request, limit: int = 50):
    engine = get_engine()
    rows = []
    with Session(engine) as db:
        docs = db.execute(select(DocumentORM).order_by(DocumentORM.id.desc()).limit(limit)).scalars().all()
        for d in docs:
            rows.append({"id": d.id, "source": d.source, "title": d.title or "", "tags": d.tags or "", "etag": d.etag or "", "last_modified": d.last_modified or "", "created_at": d.created_at})
    return templates.TemplateResponse("list.html", {"request": request, "rows": rows, "title": settings.admin_title, "allow_delete": settings.admin_allow_delete})

@app.post("/docs/delete/{doc_id}")
def docs_delete(doc_id: int):
    if not settings.admin_allow_delete:
        raise HTTPException(status_code=403, detail="Deletion disabled")
    ok = delete_document(doc_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Not found")
    return RedirectResponse(url="/docs/list", status_code=303)
