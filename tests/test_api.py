
from fastapi.testclient import TestClient
from kb_ingest.api import app

def test_api_smoke(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "kb.sqlite3"))
    c = TestClient(app)
    r = c.get("/")
    assert r.status_code == 200
