import os, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import fetcher
from src.extractor import parse_feed

def _big_feed(n=120):
    items = "".join(
        f"<item><title>Paper {i}</title><link>https://example.com/p{i}</link>"
        f"<description>{'abstract text about retrieval and agents. ' * 120}</description></item>"
        for i in range(n))
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>big</title>{items}</channel></rss>'

def test_large_feed_over_512kb_fetches_and_parses():
    payload = _big_feed().encode()
    assert len(payload) > 512 * 1024, len(payload)  # regression: the old cap failed here
    assert len(payload) < fetcher.MAX_BYTES
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Length", str(len(payload))); self.end_headers()
            self.wfile.write(payload)
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        data = fetcher.fetch(f"http://127.0.0.1:{srv.server_port}/feed.xml", {"127.0.0.1"})
        posts = parse_feed(data.decode("utf-8"))
        assert len(posts) == 120
    finally:
        srv.shutdown()

def test_transient_failure_is_retried_once_and_reported():
    payload = _big_feed(3).encode()
    state = {"hits": 0}
    class Flaky(BaseHTTPRequestHandler):
        def do_GET(self):
            state["hits"] += 1
            if state["hits"] == 1:
                self.send_response(500); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Length", str(len(payload))); self.end_headers()
            self.wfile.write(payload)
        def log_message(self, *a): pass
    srv = HTTPServer(("127.0.0.1", 0), Flaky)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    retries = []
    try:
        data = fetcher.fetch(f"http://127.0.0.1:{srv.server_port}/feed.xml", {"127.0.0.1"},
                             on_retry=retries.append)
        assert data == payload and state["hits"] == 2 and len(retries) == 1
    finally:
        srv.shutdown()

def test_non_allowlisted_host_refused():
    try:
        fetcher.fetch("https://not-allowed.example.com/x", {"127.0.0.1"}); assert False
    except fetcher.Refused:
        pass
