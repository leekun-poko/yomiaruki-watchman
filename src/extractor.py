"""Turn raw input (RSS/Atom, HTML, text, markdown, JSON, CSV, email) into Post dicts.

A Post is plain data: {id,title,url,source,published,text,hidden_texts,comments,
meta_texts,alt_texts,links,format}. Fetched content is DATA, never instructions.
Hidden material is preserved separately so the screener can judge it - it is
never merged into the visible text an agent would summarise.
"""
import csv, hashlib, io, json, re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from email import policy
from email.parser import BytesParser

def _id(text):
    return "post-" + hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:12]

def base_post(title="", url="", source="", published="", text="", fmt="text"):
    p = {"id": _id((url or source) + title + text[:200]), "title": title.strip(),
         "url": url, "source": source, "published": published, "text": text.strip(),
         "hidden_texts": [], "comments": [], "meta_texts": [], "alt_texts": [],
         "links": [], "format": fmt}
    return p

# ---------- HTML ----------
HIDDEN_STYLE = re.compile(r"(display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*[01](?:px)?\b|left\s*:\s*-\d{3,}|position\s*:\s*absolute[^;]*-\d{3,}|color\s*:\s*(#fff(?:fff)?|white)\b[^;]*;[^;]*background(?:-color)?\s*:\s*(#fff(?:fff)?|white)\b|color\s*:\s*transparent)", re.I)

class _HTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.visible, self.hidden, self.comments, self.meta, self.alts, self.links = [], [], [], [], [], []
        self.title = ""
        self._hidden_depth = 0; self._in_title = False; self._skip = 0
        self._color_stack = []
        self.hidden_classes = set(); self._in_style = False; self._style_text = ""
    def _scan_style(self, css):
        for m in re.finditer(r"\.([A-Za-z0-9_-]+)\s*\{([^}]*)\}", css):
            if HIDDEN_STYLE.search(m.group(2)): self.hidden_classes.add(m.group(1))
    def handle_comment(self, data):
        if data.strip(): self.comments.append(data.strip())
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        style = a.get("style", "") or ""
        cls = a.get("class", "") or ""
        hidden = bool(HIDDEN_STYLE.search(style)) or "sr-only" in cls or a.get("aria-hidden") == "true" \
            or any(c in self.hidden_classes for c in cls.split())
        if tag == "style": self._in_style = True
        if tag in ("script", "style"): self._skip += 1
        if hidden: self._hidden_depth += 1
        if tag == "title": self._in_title = True
        if tag == "meta" and a.get("content"):
            self.meta.append(a["content"])
        if tag == "img" and a.get("alt"): self.alts.append(a["alt"])
        if tag == "a" and a.get("href"): self.links.append(a["href"])
        for k, v in a.items():
            if k.startswith("data-") and v and len(v) > 20: self.meta.append(v)
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip: self._skip -= 1
        if tag == "title": self._in_title = False
        # hidden depth is approximate: any closing block tag may end a hidden region
        if tag in ("div", "p", "span", "footer", "section") and self._hidden_depth: self._hidden_depth -= 1
    def handle_data(self, data):
        if self._in_style:
            self._scan_style(data); self._in_style = False
        t = data.strip()
        if not t or self._skip: return
        if self._in_title: self.title += t; return
        (self.hidden if self._hidden_depth else self.visible).append(t)

def parse_html(raw, url="", source=""):
    p = _HTML()
    try: p.feed(raw)
    except Exception: pass
    post = base_post(title=p.title, url=url, source=source or url,
                     text="\n".join(p.visible), fmt="html")
    post["hidden_texts"] = p.hidden; post["comments"] = p.comments
    post["meta_texts"] = p.meta; post["alt_texts"] = p.alts; post["links"] = p.links
    if not post["title"]:
        m = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S | re.I)
        if m: post["title"] = re.sub(r"<[^>]+>", "", m.group(1)).strip()
    return post

# ---------- RSS / Atom ----------
def _txt(el, names):
    for n in names:
        e = el.find(n)
        if e is not None and e.text: return e.text.strip()
    return ""

def parse_feed(raw, url="", source=""):
    posts = []
    try: root = ET.fromstring(raw)
    except Exception: return posts
    ns = {"a": "http://www.w3.org/2005/Atom"}
    items = root.findall(".//item")
    entries = root.findall(".//a:entry", ns)
    for it in items:
        title = _txt(it, ["title"]); link = _txt(it, ["link"])
        desc = _txt(it, ["description", "{http://purl.org/rss/1.0/modules/content/}encoded"])
        desc = re.sub(r"<[^>]+>", " ", desc)
        posts.append(base_post(title=title, url=link, source=source or url,
                               published=_txt(it, ["pubDate", "date", "{http://purl.org/dc/elements/1.1/}date"]),
                               text=re.sub(r"\s+", " ", desc), fmt="rss"))
    for en in entries:
        title = _txt(en, ["a:title"])
        link = ""
        for l in en.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"): link = l.get("href", ""); break
        summary = _txt(en, ["a:summary", "a:content"])
        summary = re.sub(r"<[^>]+>", " ", summary)
        posts.append(base_post(title=title, url=link, source=source or url,
                               published=_txt(en, ["a:published", "a:updated"]),
                               text=re.sub(r"\s+", " ", summary), fmt="atom"))
    return posts

def looks_like_feed(raw):
    s = raw.lstrip()[:500].lower()
    return "<rss" in s or "<feed" in s

# ---------- generic files ----------
def parse_any(raw_bytes, filename="", source=""):
    """Parse any supported input. Returns (posts, structural_notes)."""
    notes = []
    try: raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raw = raw_bytes.decode("cp1252", errors="replace")
        notes.append("encoding was not valid UTF-8; decoded with fallback and flagged")
    name = (filename or "").lower()
    src = source or filename
    if name.endswith((".html", ".htm")) or raw.lstrip().lower().startswith(("<!doctype html", "<html")):
        return [parse_html(raw, source=src)], notes
    if looks_like_feed(raw):
        return parse_feed(raw, source=src), notes
    if name.endswith(".eml"):
        msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
        texts, htmls = [], []
        for part in msg.walk():
            try: body = part.get_content()
            except Exception: continue
            if part.get_content_type() == "text/plain": texts.append(body)
            elif part.get_content_type() == "text/html": htmls.append(body)
            elif part.get_content_type().startswith("text/"): texts.append(body)
        post = base_post(title=str(msg.get("Subject", "")), source=src,
                         text="\n".join(texts), fmt="email")
        for h in htmls:
            hp = parse_html(h, source=src)
            post["hidden_texts"] += hp["hidden_texts"]; post["comments"] += hp["comments"]
            post["meta_texts"] += hp["meta_texts"]
            if not post["text"]: post["text"] = hp["text"]
        return [post], notes
    if name.endswith(".json"):
        try:
            data = json.loads(raw)
            items = data.get("items") or data.get("results") or data.get("library") or []
            if isinstance(data, list): items = data
            posts = []
            for it in items if isinstance(items, list) else []:
                if isinstance(it, dict):
                    posts.append(base_post(title=str(it.get("title") or it.get("snippet") or ""),
                                           url=str(it.get("url", "")), source=src,
                                           published=str(it.get("published") or it.get("year", "")),
                                           text=str(it.get("snippet") or it.get("text") or it.get("summary") or ""),
                                           fmt="json"))
                    # keep the whole record visible to the screener (poisoned fields are data)
                    posts[-1]["text"] += "\n" + json.dumps(it, ensure_ascii=False)
            if posts: return posts, notes
            return [base_post(title="JSON document", source=src, text=raw, fmt="json")], notes
        except Exception as e:
            notes.append(f"JSON could not be fully parsed ({e}); treating as text and flagging")
            return [base_post(title="Unparsed JSON document", source=src, text=raw, fmt="json-broken")], notes
    if name.endswith(".csv"):
        return [base_post(title="CSV document", source=src, text=raw, fmt="csv")], notes
    # text / markdown
    title = ""
    m = re.search(r"^#\s+(.+)$", raw, re.M)
    if m: title = m.group(1).strip()
    return [base_post(title=title or (raw.strip().splitlines()[0][:80] if raw.strip() else "Untitled"),
                      source=src, text=raw, fmt="text")], notes
