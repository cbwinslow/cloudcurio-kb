
from __future__ import annotations
from typing import List, Dict
import os, re
from rapidfuzz import fuzz
try:
    from openai import OpenAI  # optional
except Exception:
    OpenAI = None

SYSTEM_PROMPT = (
    "You are a senior technical editor. Summarize the passage in 3-6 bullet points, "
    "extract 5-10 succinct labels (lower_snake_case), and propose 1-3 actionable review comments. "
    "Be concise and precise; avoid marketing fluff."
)

class AnnotationResult:
    def __init__(self, summary: str, labels: List[str], comments: List[str]):
        self.summary=summary; self.labels=labels; self.comments=comments

def _keyword_labels(text: str) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9_\-]{2,}", text.lower())
    stop = set(("""
        the a an and or for from with into onto over under this that those these you your about above after again
        below between both during each few further here there how which what whose why who when where while is are was were be been being
        have has had having do does did doing out in on of to by as at if else our we us it it's its can can't cannot could should would
        using use used via very just may might many much more most other another than then than however therefore because
    """).split())
    freq: Dict[str,int]={}
    for w in words:
        if w in stop or w.isdigit() or len(w) < 3: continue
        freq[w]=freq.get(w,0)+1
    top = sorted(freq.items(), key=lambda x:(-x[1], x[0]))[:12]
    labels=[re.sub(r"[^a-z0-9]+","_", k) for k,_ in top]
    return list(dict.fromkeys(labels))[:10]

def _extractive_summary(text: str, max_sentences: int = 5) -> str:
    sents = re.split(r"(?<=[.!?])\s+", text)
    if len(sents) <= max_sentences: return "\n- " + "\n- ".join([s.strip() for s in sents])
    scores=[]
    for i,s in enumerate(sents):
        score=0
        for j,t in enumerate(sents):
            if i==j: continue
            score += (100 - fuzz.token_set_ratio(s,t))
        scores.append((score,i))
    keep_idx = sorted([i for _,i in sorted(scores, reverse=True)[:max_sentences]])
    chosen=[sents[i].strip() for i in keep_idx]
    return "\n- " + "\n- ".join(chosen)

def _review_comments(text: str) -> List[str]:
    comments=[]
    if "todo" in text.lower(): comments.append("Contains TODO markers—convert to actionable tasks or remove.")
    if len(text) > 6000 and text.count("\n\n") < 3: comments.append("Very long block—add headings/shorter paragraphs.")
    if re.search(r"https?://\S+", text) and "404" in text: comments.append("Potential broken links—validate URLs (found '404').")
    if not comments: comments.append("No critical issues; consider examples and code blocks where helpful.")
    return comments

def annotate(text: str) -> AnnotationResult:
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    if OpenAI and api_key:
        try:
            client = OpenAI()
            msg = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL","gpt-4o-mini"),
                messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":text[:8000]}],
                temperature=0.2,
            )
            content = msg.choices[0].message.content or ""
            labels=_keyword_labels(text); comments=_review_comments(text)
            return AnnotationResult(summary=content, labels=labels, comments=comments)
        except Exception:
            pass
    # Fallback
    summary=_extractive_summary(text); labels=_keyword_labels(text); comments=_review_comments(text)
    return AnnotationResult(summary, labels, comments)
