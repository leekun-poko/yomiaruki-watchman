import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.extractor import parse_feed, parse_any

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>First post</title><link>https://example.com/1</link><pubDate>Sat, 28 Nov 2026 01:00:00 +0000</pubDate><description>hello cat essay</description></item>
</channel></rss>"""

def test_rss():
    posts = parse_feed(RSS)
    assert len(posts) == 1 and posts[0]["title"] == "First post"

def test_truncated_json_flagged_path():
    posts, notes = parse_any(b'{"items": [{"title": "x", "text": "y"', filename="x.json")
    assert posts and notes
