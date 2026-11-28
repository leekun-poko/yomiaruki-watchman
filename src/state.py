import hashlib, json, os

def item_key(post):
    h = hashlib.sha256((post.get("title","") + "\n" + post.get("text","")[:2000]).encode("utf-8", "replace")).hexdigest()[:16]
    return f"{post.get('url') or post.get('source','')}#{h}"

class SeenStore:
    def __init__(self, path):
        self.path = path
        self.seen = {}
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f: self.seen = json.load(f)
            except Exception: self.seen = {}
    def is_seen(self, post): return item_key(post) in self.seen
    def mark(self, post): self.seen[item_key(post)] = post.get("title","")[:80]
    def save(self):
        if not self.path: return
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(self.seen, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)
