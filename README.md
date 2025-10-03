
# CloudCurio KB Ingestion Tool — Final Version

End-to-end ingestion pipeline for **paste**, **single URL**, or **site crawl** → clean → smart chunk →
auto-annotate (summary, labels, review comments) → store (SQLite/PG) → optional vector index → export JSONL.

## Highlights
- **CLI** (Typer) and **FastAPI API** with micro admin UI.
- **Change detection** via `ETag`/`Last-Modified` for URLs and crawls.
- **Security**: content-type & size gating, allow/deny-lists, user-agent identity.
- **Vectorstore (optional)**: Chroma or pgvector hooks.
- **CI ready**: pytest + coverage, ruff, black, mypy (GitHub Actions included).
- **Docker** and **docker-compose**.

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# optional: set OPENAI_API_KEY for LLM summaries
```

CLI:
```bash
# paste mode
echo "Hello CloudCurio docs!" | kb-ingest ingest-paste --source "Quick Notes" --tags internal,guide

# single URL
kb-ingest ingest-url --url https://cloudcurio.cc/docs --tags public,docs

# crawl (polite BFS)
kb-ingest ingest-site --root https://docs.python.org/ --max-depth 1 --limit 10
```

API:
```bash
uvicorn kb_ingest.api:app --reload --port 8080
# http://localhost:8080  (admin UI)
# http://localhost:8080/docs  (OpenAPI)
```

Docker:
```bash
docker compose up --build
```

Export JSONL:
```bash
kb-ingest export --format jsonl --path ./exports/kb.jsonl
# or GET /export/jsonl
```

## .env
See `.env.example`. Set `SQLITE_PATH` or `PG_DSN`, vectorstore flags, content rules, etc.

## Tests
```bash
pip install -r requirements-dev.txt
pytest
```
