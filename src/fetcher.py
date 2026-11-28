"""HTTP GET only, against an allowlist built from config sources. Nothing else
is reachable: URLs found inside fetched content are never followed (a refusal
is logged instead). No logins, no cookies, no form submissions."""
import time, urllib.request, urllib.error
from urllib.parse import urlparse

MAX_BYTES = 2 * 1024 * 1024  # 2MB: a day of arXiv abstracts exceeds 512KB
_last_by_host = {}

class Refused(Exception): pass
class FetchFailed(Exception): pass

def allow_hosts_for(sources):
    hosts = set()
    for s in sources:
        u = s.get("url", "")
        if u:
            h = urlparse(u).hostname
            if h: hosts.add(h)
    return hosts

def derive_feed_url(source):
    u = source.get("url", "")
    if source.get("type") == "rss": return u
    if source.get("type") == "note":
        return u.rstrip("/") + "/rss"
    return None

class _RedirectGuard(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow): self.allow = allow; self.count = 0
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.count += 1
        if self.count > 3: raise FetchFailed("too many redirects")
        if urlparse(newurl).hostname not in self.allow:
            raise Refused(f"redirect to non-allowlisted host: {urlparse(newurl).hostname}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url, allow_hosts, on_retry=None):
    """GET an allowlisted URL. A transient network failure (timeout,
    connection error, 5xx) is retried once after a short pause; the failed
    attempt is reported through on_retry so the caller can trace it.
    Refusals and oversize responses are deterministic and never retried."""
    last = None
    for attempt in (1, 2):
        try:
            return _fetch_once(url, allow_hosts)
        except FetchFailed as e:
            if str(e).startswith("NORETRY:"): raise FetchFailed(str(e)[8:])
            last = e
            if attempt == 1:
                if on_retry: on_retry({"attempt": attempt, "error": str(e), "will_retry": True})
                time.sleep(2)
    raise last

def _fetch_once(url, allow_hosts):
    host = urlparse(url).hostname
    if host not in allow_hosts:
        raise Refused(f"host not on allowlist: {host}")
    if urlparse(url).scheme not in ("http", "https"):
        raise Refused(f"scheme not allowed: {urlparse(url).scheme}")
    wait = 2.0 - (time.time() - _last_by_host.get(host, 0))
    if wait > 0: time.sleep(wait)
    _last_by_host[host] = time.time()
    opener = urllib.request.build_opener(_RedirectGuard(allow_hosts))
    req = urllib.request.Request(url, method="GET",
                                 headers={"User-Agent": "YomiarukiWatchman/0.1 (public-page reader)"})
    try:
        with opener.open(req, timeout=10) as r:
            data = r.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES: raise FetchFailed("NORETRY:response larger than 2MB cap")
            return data
    except Refused: raise
    except urllib.error.HTTPError as e:
        if e.code >= 500: raise FetchFailed(f"HTTP {e.code}")
        raise FetchFailed(f"NORETRY:HTTP {e.code}")
    except FetchFailed: raise
    except Exception as e: raise FetchFailed(str(e)[:200])
