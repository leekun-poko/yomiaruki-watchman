import re
from datetime import datetime, timezone

def _parse_date(s):
    if not s: return None
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%a, %d %b %Y %H:%M:%S %z", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            t = s.strip().replace("Z", "+0000")
            return datetime.strptime(t, fmt)
        except Exception: continue
    m = re.search(r"(20\d{2})-(\d{2})-(\d{2})", s)
    if m:
        try: return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
        except Exception: return None
    return None

def score(post, preferences):
    text = post.get("text", ""); title = post.get("title", "")
    hay_t, hay = title.lower(), text.lower()
    breakdown = []; total = 0
    kw_title, kw_body = [], []
    for kw in preferences.get("keywords", []):
        k = kw.lower()
        if k in hay_t: total += 3; breakdown.append(f"keyword '{kw}' in title (+3)"); kw_title.append(kw)
        elif k in hay:
            c = min(hay.count(k), 5); total += c; breakdown.append(f"keyword '{kw}' in body x{hay.count(k)} (+{c})"); kw_body.append((kw, hay.count(k)))
    topic_hits = 0; topics_hit = []
    for topic in preferences.get("topics", []):
        words = [w for w in re.split(r"[^a-z0-9]+", topic.lower()) if len(w) > 3]
        ja = [topic] if re.search(r"[぀-ヿ一-鿿]", topic) else []
        hit = any((w in hay_t + " " + hay) or (len(w) > 4 and w.rstrip("s") in hay_t + " " + hay) for w in words) or any(j in title + text for j in ja)
        if hit: topic_hits += 1; topics_hit.append(topic)
    if topic_hits:
        pts = min(4, topic_hits * 2); total += pts; breakdown.append(f"{topic_hits} topic(s) overlap (+{pts})")
    fresh = ""
    dt = _parse_date(str(post.get("published", "")))
    if dt:
        try:
            age_h = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 3600
            if 0 <= age_h <= 24: total += 2; breakdown.append("published within 24h (+2)"); fresh = "published in the last day"
            elif 0 <= age_h <= 72: total += 1; breakdown.append("published within 72h (+1)"); fresh = "published in the last three days"
            elif age_h > 72: fresh = "a few days old"
        except Exception: pass
    if len(text) >= 300 and ("\n" in text or "。" in text):
        total += 1; breakdown.append("substantial body (+1)")
    kind = "a substantial read" if len(text) >= 1000 else ("a solid read" if len(text) >= 300 else "a short note")
    bits = []
    if topics_hit: bits.append("squarely on your topics (" + ", ".join(topics_hit[:3]) + ")")
    if kw_title: bits.append("your keyword" + ("s " if len(kw_title) > 1 else " ") + ", ".join(f"'{k}'" for k in kw_title[:2]) + (" are" if len(kw_title) > 1 else " is") + " in the title")
    if kw_body: bits.append("it talks about " + ", ".join(f"'{k}' ({n} mentions)" for k, n in kw_body[:2]))
    lead = ("It is " + "; ".join(bits)) if bits else "It matched your profile only weakly"
    sentence = f"{lead}; {fresh + '; ' if fresh else ''}it is {kind}."
    sentence = sentence[0].upper() + sentence[1:]
    reason = "; ".join(breakdown) if breakdown else "no strong preference match"
    return {"score": total, "breakdown": breakdown, "reason": reason, "sentence": sentence}

def rank(scored):
    # deterministic: score desc, then title asc
    return sorted(scored, key=lambda x: (-x["score"], x["post"].get("title", "")))
