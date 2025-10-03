
from __future__ import annotations
from typing import Iterable
from .config import settings

class VectorStore:
    def __init__(self):
        self.kind = settings.vectorstore; self.impl=None
        if self.kind == "chroma": self._init_chroma()
        elif self.kind == "pgvector": self._init_pgvector()
    def _init_chroma(self):
        import chromadb
        self.client = chromadb.PersistentClient(path=settings.chroma_path)
        self.coll = self.client.get_or_create_collection("kb")
    def _init_pgvector(self):
        self.impl=None  # placeholder
    def index(self, records: Iterable[tuple[str,str,dict]]):
        if settings.vectorstore != "chroma": return
        ids, docs, metas = [], [], []
        for rid, text, meta in records:
            ids.append(str(rid)); docs.append(text); metas.append(meta)
        self.coll.add(ids=ids, documents=docs, metadatas=metas)
