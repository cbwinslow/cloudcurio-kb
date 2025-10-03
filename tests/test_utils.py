
from kb_ingest.utils import normalize_text, estimate_tokens, smart_chunk

def test_normalize_text():
    t = "Line 1\r\n\r\n\r\nLine 2  "
    assert normalize_text(t) == "Line 1\n\nLine 2"

def test_estimate_tokens():
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("a"*8) == 2

def test_smart_chunk():
    text = "Sentence one. Sentence two. Sentence three."
    chunks = smart_chunk(text, max_tokens=8, min_tokens=1)
    assert len(chunks) >= 1
