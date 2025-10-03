
from __future__ import annotations
import hashlib, re
from typing import List, Tuple
from bs4 import BeautifulSoup
from readability import Document as ReadabilityDoc
import trafilatura

HEADING_RE = re.compile(r"^\s*(#+|\d+\.|\d+\))\s+")

def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)

def html_to_text(html: str) -> tuple[str, str|None]:
    extracted = trafilatura.extract(html, include_comments=False, favor_recall=True)
    title = None
    if not extracted:
        rdoc = ReadabilityDoc(html); title = rdoc.short_title() or None
        extracted = rdoc.summary(html_partial=True)
        soup = BeautifulSoup(extracted, "lxml")
        extracted = soup.get_text("\n")
    else:
        soup = BeautifulSoup(html, "lxml")
        t = soup.find("title")
        if t and t.text: title = t.text.strip()
    return normalize_text(extracted), title

def normalize_text(text: str) -> str:
    text = text.replace("\r\n","\n").replace("\r","\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [ln.strip() for ln in text.split("\n")]
    text = "\n".join(lines)
    return text.strip()

def smart_chunk(text: str, max_tokens: int = 800, min_tokens: int = 200) -> List[tuple[str|None, str]]:
    parts = []; current=[]; current_heading=None
    for para in text.split("\n\n"):
        if HEADING_RE.match(para) or para.strip().endswith(":"):
            if current:
                chunk_text = "\n\n".join(current).strip()
                parts.extend(_split_by_size(current_heading, chunk_text, max_tokens, min_tokens)); current=[]
            current_heading = para.strip()
        else:
            current.append(para)
            tentative = "\n\n".join(current)
            if estimate_tokens(tentative) >= max_tokens:
                parts.extend(_split_by_size(current_heading, tentative, max_tokens, min_tokens))
                current=[]; current_heading=None
    if current:
        chunk_text = "\n\n".join(current).strip()
        parts.extend(_split_by_size(current_heading, chunk_text, max_tokens, min_tokens))
    return parts

def _split_by_size(heading: str|None, text: str, max_tokens: int, min_tokens: int):
    parts=[]; tokens = estimate_tokens(text)
    if tokens <= max_tokens: return [(heading, text)]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    buf=[]
    for s in sentences:
        buf.append(s)
        if estimate_tokens(" ".join(buf)) >= max_tokens:
            chunk=" ".join(buf); parts.append((heading, chunk)); buf=[]
    if buf: parts.append((heading, " ".join(buf)))
    merged=[]
    for h, txt in parts:
        if merged and estimate_tokens(merged[-1][1]) < min_tokens:
            ph, pt = merged.pop(); merged.append((ph or h, pt + "\n\n" + txt))
        else:
            merged.append((h, txt))
    return merged

def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8", errors="ignore")).hexdigest()
