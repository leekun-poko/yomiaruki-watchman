import json, os

class ConfigError(Exception):
    pass

DEFAULTS = {"language": "ja", "picks_per_run": 3, "schedule": ["07:00", "13:00", "20:00"],
            "comment_drafts": "approval_queue_only", "sources": [],
            "preferences": {"keywords": [], "topics": [], "avoid_keywords": []}}

def load_config(path):
    if not os.path.exists(path):
        raise ConfigError(f"config file not found: {path} (copy config.example.json to config.json)")
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception as e:
        raise ConfigError(f"config is not valid JSON: {e}")
    merged = dict(DEFAULTS); merged.update(cfg)
    prefs = dict(DEFAULTS["preferences"]); prefs.update(cfg.get("preferences") or {})
    merged["preferences"] = prefs
    if not isinstance(merged["sources"], list):
        raise ConfigError("config.sources must be a list")
    for s in merged["sources"]:
        if not isinstance(s, dict) or not (s.get("url") or s.get("path")):
            raise ConfigError(f"source entry needs url or path: {s!r}")
    if merged.get("comment_drafts") not in (None, "approval_queue_only", "off"):
        raise ConfigError("comment_drafts must be 'approval_queue_only' or 'off' (drafts are never sent)")
    return merged
