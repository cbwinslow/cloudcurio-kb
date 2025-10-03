
from __future__ import annotations
import time
from typing import Dict, Set, Tuple, Generator
from urllib.parse import urlparse, urljoin
import requests
from bs4 import BeautifulSoup
from collections import defaultdict
from .logging_setup import setup_logger
from .config import settings

logger = setup_logger(__name__)

class FetchError(Exception): pass

def get(url: str):
    """GET URL → (text/html, content_type, final_url, etag, last_modified)."""
    headers = {"User-Agent": settings.crawl_user_agent}
    resp = requests.get(url, headers=headers, timeout=30, allow_redirects=True)
    try:
        resp.raise_for_status()
    except Exception as e:
        raise FetchError(f"Request error for {url}: {e}")
    content_type = resp.headers.get("Content-Type","").split(";")[0].strip()
    if settings.allowed_content_types and content_type not in settings.allowed_content_types:
        raise FetchError(f"Disallowed content-type: {content_type}")
    if settings.max_doc_bytes and len(resp.content) > settings.max_doc_bytes:
        raise FetchError(f"Document too large: {len(resp.content)} bytes")
    etag = resp.headers.get("ETag"); last_mod = resp.headers.get("Last-Modified")
    return resp.text, content_type, str(resp.url), etag, last_mod

class RateLimiter:
    def __init__(self, rate_per_host: float):
        self.rate=rate_per_host; self.last: Dict[str,float]=defaultdict(lambda:0.0)
    def wait(self, host:str):
        now=time.time(); dt=now-self.last[host]
        if dt < self.rate: time.sleep(self.rate - dt)
        self.last[host]=time.time()

def _allowed(url: str) -> bool:
    p = urlparse(url)
    if settings.allow_domains and p.netloc not in settings.allow_domains: return False
    for pat in settings.deny_patterns:
        if pat and pat in url: return False
    return True

def crawl(root: str, max_depth: int = 1, same_domain_only: bool = True) -> Generator[str, None, None]:
    visited:Set[str]=set(); q=[(root,0)]; limiter=RateLimiter(settings.crawl_rate_per_host)
    root_host=urlparse(root).netloc
    while q:
        url, depth = q.pop(0)
        if url in visited: continue
        visited.add(url)
        if not _allowed(url): logger.debug(f"Denied: {url}"); continue
        try:
            limiter.wait(urlparse(url).netloc)
            html, ctype, final_url, et, lm = get(url)
            yield final_url
        except FetchError as e:
            logger.warning(str(e)); continue
        if depth >= max_depth: continue
        soup = BeautifulSoup(html, "lxml")
        for a in soup.find_all("a", href=True):
            href=a["href"].strip()
            if href.startswith("#"): continue
            nxt=urljoin(url, href)
            if same_domain_only and urlparse(nxt).netloc != root_host: continue
            if nxt not in visited: q.append((nxt, depth+1))
