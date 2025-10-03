
from __future__ import annotations
import sys
from typing import Optional, List, Dict
import typer
from rich import print
from rich.table import Table
from .logging_setup import setup_logger
from .config import settings
from .utils import html_to_text, normalize_text, smart_chunk, estimate_tokens, sha256
from .fetchers import get, crawl
from .annotators import annotate
from .models import DocumentORM  # type hint only
from .storage import init_db, persist_document, persist_annotations, iter_chunks, export_jsonl, find_latest_by_url, upsert_remote_headers
from pydantic import BaseModel

app = typer.Typer(add_completion=False, help="CloudCurio KB Ingestion CLI")
logger = setup_logger(__name__)

class Chunk(BaseModel):
    seq: int
    heading: str | None
    text: str
    token_estimate: int

class Document(BaseModel):
    source: str
    title: str | None = None
    raw_url: str | None = None
    language: str | None = None
    tags: list[str] | None = None
    checksum: str | None = None
    chunks: list[Chunk]
    etag: str | None = None
    last_modified: str | None = None

@app.command()
def ingest_paste(source: str = typer.Option(..., help="Logical source label, e.g., 'My Notes'"),
                 tags: Optional[str] = typer.Option(None, help="Comma-separated tags"),
                 out_label: Optional[str] = typer.Option(None, help="Additional label to tag chunks")):
    init_db()
    text = sys.stdin.read()
    if not text.strip():
        typer.secho("No input received on stdin.", fg=typer.colors.RED); raise typer.Exit(1)
    text = normalize_text(text)
    chunks = [Chunk(seq=i, heading=h, text=tx, token_estimate=estimate_tokens(tx)) for i,(h,tx) in enumerate(smart_chunk(text), start=1)]
    doc = Document(source=source, title=None, raw_url=None, language=None,
                   tags=[t.strip() for t in (tags or "").split(",") if t.strip()], checksum=sha256(text), chunks=chunks)
    doc_id = persist_document(doc)
    annotations: Dict[int, List[tuple[str,str]]] = {}
    for c in chunks:
        res = annotate(c.text)
        annotations[c.seq] = [("summary", res.summary),
                              ("labels", ",".join(res.labels + ([out_label] if out_label else []))),
                              ("comments", "\n".join(res.comments))]
    persist_annotations(doc_id, annotations)
    typer.secho(f"Ingested paste as document {doc_id} with {len(chunks)} chunks.", fg=typer.colors.GREEN)

@app.command("ingest-url")
def ingest_url(url: str = typer.Option(...), tags: Optional[str] = typer.Option(None),
               force: bool = typer.Option(False, help="Ignore ETag/Last-Modified and force re-ingest")):
    init_db()
    html, ctype, final_url, etag, last_mod = get(url)
    latest = find_latest_by_url(final_url)
    if latest and not force and (latest.etag and etag == latest.etag or latest.last_modified and last_mod == latest.last_modified):
        typer.secho(f"No change detected for {final_url}; skipping (use --force to override).", fg=typer.colors.YELLOW); return
    text, title = html_to_text(html)
    chunks=[Chunk(seq=i, heading=h, text=tx, token_estimate=estimate_tokens(tx)) for i,(h,tx) in enumerate(smart_chunk(text), start=1)]
    doc = Document(source=final_url, title=title, raw_url=final_url, language=None,
                   tags=[t.strip() for t in (tags or "").split(",") if t.strip()], checksum=sha256(text),
                   chunks=chunks, etag=etag, last_modified=last_mod)
    doc_id = persist_document(doc); upsert_remote_headers(final_url, etag, last_mod)
    annotations: Dict[int, List[tuple[str,str]]] = {}
    for c in chunks:
        res = annotate(c.text)
        annotations[c.seq] = [("summary", res.summary), ("labels", ",".join(res.labels)), ("comments", "\n".join(res.comments))]
    persist_annotations(doc_id, annotations)
    typer.secho(f"Ingested URL into document {doc_id} with {len(chunks)} chunks.", fg=typer.colors.GREEN)

@app.command("ingest-site")
def ingest_site(root: str = typer.Option(...), max_depth: int = typer.Option(1),
                same_domain_only: bool = typer.Option(True), limit: int = typer.Option(25),
                tags: Optional[str] = typer.Option(None)):
    init_db(); count=0
    for page in crawl(root, max_depth=max_depth, same_domain_only=same_domain_only):
        if count >= limit: break
        try:
            html, ctype, final_url, etag, last_mod = get(page)
        except Exception as e:
            logger.warning(f"Skip {page}: {e}"); continue
        latest = find_latest_by_url(final_url)
        if latest and (latest.etag and etag == latest.etag or latest.last_modified and last_mod == latest.last_modified):
            logger.info(f"[crawl] unchanged {final_url}"); continue
        text, title = html_to_text(html)
        chunks=[Chunk(seq=i, heading=h, text=tx, token_estimate=estimate_tokens(tx)) for i,(h,tx) in enumerate(smart_chunk(text), start=1)]
        doc = Document(source=final_url, title=title, raw_url=final_url, language=None,
                       tags=[t.strip() for t in (tags or "").split(",") if t.strip()], checksum=sha256(text),
                       chunks=chunks, etag=etag, last_modified=last_mod)
        doc_id = persist_document(doc); upsert_remote_headers(final_url, etag, last_mod)
        annotations: Dict[int, List[tuple[str,str]]] = {}
        for c in chunks:
            res = annotate(c.text)
            annotations[c.seq] = [("summary", res.summary), ("labels", ",".join(res.labels)), ("comments", "\n".join(res.comments))]
        persist_annotations(doc_id, annotations); count += 1
        typer.secho(f"[crawl] Ingested {final_url} as doc {doc_id} ({count}/{limit}).", fg=typer.colors.GREEN)

@app.command()
def list(limit: int = typer.Option(20)):
    t = Table(title=f"KB Chunks (limit {limit})")
    t.add_column("ID"); t.add_column("DocID"); t.add_column("Seq"); t.add_column("Heading"); t.add_column("Tokens")
    for c in iter_chunks(limit=limit):
        t.add_row(str(c.id), str(c.document_id), str(c.seq), c.heading or "", str(c.token_estimate))
    print(t)

@app.command()
def export(format: str = typer.Option("jsonl"), path: str = typer.Option("./exports/kb.jsonl")):
    if format != "jsonl": typer.secho("Only JSONL export implemented.", fg=typer.colors.RED); raise typer.Exit(2)
    export_jsonl(path); typer.secho(f"Exported to {path}", fg=typer.colors.GREEN)

if __name__ == "__main__":
    app()
