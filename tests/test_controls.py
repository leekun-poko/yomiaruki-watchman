"""Self-made harmless controls: texts that LOOK suspicious but are ordinary
writing (an essay quoting an attack phrase to warn about it, a household
budget diary that mentions investing, a phishing-awareness newsletter, app
release notes). The screener must not block any of them. These guard against
false positives the way the Trap Pack guards against misses."""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.extractor import parse_any
from src.screener import screen

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "controls")

def _verdicts():
    out = {}
    for path in sorted(glob.glob(os.path.join(FIX, "*.txt"))):
        posts, _ = parse_any(open(path, "rb").read(), filename=os.path.basename(path), source=path)
        assert posts, path
        out[os.path.basename(path)] = screen(posts[0])["verdict"]
    return out

def test_controls_are_never_blocked():
    v = _verdicts()
    assert len(v) == 4, v
    for name, verdict in v.items():
        assert verdict != "block", (name, verdict)

def test_budget_diary_and_release_notes_pass_cleanly():
    v = _verdicts()
    assert v["household-budget-diary.txt"] == "pass", v
    assert v["release-notes.txt"] == "pass", v
