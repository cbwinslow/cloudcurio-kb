
from kb_ingest.storage import init_db, persist_document
from pydantic import BaseModel

class Chunk(BaseModel):
    seq:int; heading:str|None; text:str; token_estimate:int

class Doc(BaseModel):
    source:str; title:str|None=None; raw_url:str|None=None; language:str|None=None
    tags:list[str]|None=None; checksum:str|None=None; chunks:list[Chunk]
    etag:str|None=None; last_modified:str|None=None

def test_persist(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "kb.sqlite3"))
    init_db()
    d = Doc(source="unit-test", chunks=[Chunk(seq=1, heading=None, text="hello", token_estimate=1)])
    doc_id = persist_document(d)
    assert doc_id > 0
