"""Optional LLM re-ranking. Off by default. Never overrules the screener.

Enabled only when LLM_API_KEY and LLM_MODEL are set. Uses an OpenAI-compatible
chat-completions endpoint (LLM_BASE_URL, default api.openai.com). Any failure
returns None and the deterministic ranking stands.
"""
import json, os, urllib.request

def rerank(candidates, preferences):
    key = os.environ.get("LLM_API_KEY"); model = os.environ.get("LLM_MODEL")
    if not key or not model or not candidates: return None
    base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    items = [{"i": i, "title": c["post"].get("title", ""), "excerpt": c["post"].get("text", "")[:300]}
             for i, c in enumerate(candidates)]
    prompt = ("Rank these posts for a reader with these preferences. "
              "Reply with JSON only: {\"order\": [indices best first]}. "
              f"Preferences: {json.dumps(preferences, ensure_ascii=False)}\nPosts: {json.dumps(items, ensure_ascii=False)}")
    req = urllib.request.Request(base + "/chat/completions",
        data=json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                         "temperature": 0}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        order = json.loads(content[content.index("{"):content.rindex("}")+1])["order"]
        if sorted(order) != list(range(len(candidates))): return None
        return order
    except Exception:
        return None
