import os
from .extractor import parse_any

def load_demo_posts(base_dir):
    demo_dir = os.path.join(base_dir, "samples", "demo")
    posts = []
    for name in sorted(os.listdir(demo_dir)):
        path = os.path.join(demo_dir, name)
        if not os.path.isfile(path): continue
        with open(path, "rb") as f: raw = f.read()
        parsed, _notes = parse_any(raw, filename=name, source=f"demo:{name}")
        posts.extend(parsed)
    return posts
