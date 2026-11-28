import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.extractor import base_post
from src.scorer import score

PREFS = {"keywords": ["cat", "essay"], "topics": ["personal essays"], "avoid_keywords": []}

def test_keyword_scoring():
    s = score(base_post(title="My cat", text="an essay about a cat"), PREFS)
    assert s["score"] >= 6 and s["breakdown"]

def test_no_match_zero():
    s = score(base_post(title="Weather", text="sunny"), PREFS)
    assert s["score"] == 0
