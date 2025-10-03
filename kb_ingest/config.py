
from __future__ import annotations
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os
from typing import List

load_dotenv(override=True)

class Settings(BaseModel):
    # Providers
    openrouter_api_key: str | None = Field(default=os.getenv("OPENROUTER_API_KEY"))
    openai_api_key: str | None = Field(default=os.getenv("OPENAI_API_KEY"))
    openai_base_url: str = Field(default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    ollama_base_url: str | None = Field(default=os.getenv("OLLAMA_BASE_URL"))

    # Storage
    sqlite_path: str = Field(default=os.getenv("SQLITE_PATH", "./kb.sqlite3"))
    vectorstore: str = Field(default=os.getenv("VECTORSTORE", "none"))
    pg_dsn: str | None = Field(default=os.getenv("PG_DSN"))
    chroma_path: str = Field(default=os.getenv("CHROMA_PATH", "./chroma_index"))

    # Crawling
    crawl_user_agent: str = Field(default=os.getenv("CRAWL_USER_AGENT", "CloudCurioKB/1.0"))
    crawl_rate_per_host: float = Field(default=float(os.getenv("CRAWL_RATE_PER_HOST", "0.7")))
    respect_robots: bool = Field(default=os.getenv("RESPECT_ROBOTS", "True").lower() == "true")
    max_doc_bytes: int = Field(default=int(os.getenv("MAX_DOC_BYTES", str(1024*1024))))
    allowed_content_types: List[str] = Field(default=os.getenv("ALLOWED_CONTENT_TYPES","text/html,text/plain").split(","))
    allow_domains: List[str] = Field(default=[d.strip() for d in os.getenv("ALLOW_DOMAINS","").split(",") if d.strip()])
    deny_patterns: List[str] = Field(default=[d.strip() for d in os.getenv("DENY_PATTERNS","").split(",") if d.strip()])

    # Admin
    admin_title: str = Field(default=os.getenv("ADMIN_TITLE", "CloudCurio KB Admin"))
    admin_allow_delete: bool = Field(default=os.getenv("ADMIN_ALLOW_DELETE","False").lower()=="true")

settings = Settings()
