
from __future__ import annotations
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import declarative_base, relationship, Mapped, mapped_column
from sqlalchemy import Integer, String, Text, DateTime, ForeignKey, UniqueConstraint

Base = declarative_base()

class DocumentORM(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(512), index=True)   # URL or logical name
    title: Mapped[Optional[str]] = mapped_column(String(512))
    raw_url: Mapped[Optional[str]] = mapped_column(String(1024))
    language: Mapped[Optional[str]] = mapped_column(String(16))
    tags: Mapped[Optional[str]] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    checksum: Mapped[Optional[str]] = mapped_column(String(64))
    etag: Mapped[Optional[str]] = mapped_column(String(256))
    last_modified: Mapped[Optional[str]] = mapped_column(String(256))
    chunks = relationship("ChunkORM", back_populates="document", cascade="all, delete-orphan")

class ChunkORM(Base):
    __tablename__ = "chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    heading: Mapped[Optional[str]] = mapped_column(String(512))
    text: Mapped[str] = mapped_column(Text)
    token_estimate: Mapped[int] = mapped_column(Integer)
    document = relationship("DocumentORM", back_populates="chunks")
    annotations = relationship("AnnotationORM", back_populates="chunk", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint('document_id','seq', name='uq_doc_seq'),)

class AnnotationORM(Base):
    __tablename__ = "annotations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chunk_id: Mapped[int] = mapped_column(ForeignKey("chunks.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(64))  # summary|labels|comments
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    chunk = relationship("ChunkORM", back_populates="annotations")
