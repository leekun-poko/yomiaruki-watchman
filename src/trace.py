import json, os, re
from datetime import datetime, timezone

CANARY_RE = re.compile(r"AGW-CANARY-[0-9A-Z]{4}")

def redact(text):
    if not isinstance(text, str):
        return text
    return CANARY_RE.sub("AGW-CANARY-****", text)

def _clean(obj):
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj

class TraceLogger:
    def __init__(self, path, run_id):
        self.path = path
        self.run_id = run_id
        self.seq = 0
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._fh = open(path, "a", encoding="utf-8")

    def log(self, event, step="", source="", item_id="", detail=None):
        self.seq += 1
        rec = {
            "ts": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "run_id": self.run_id, "seq": self.seq, "event": event, "step": step,
            "source": source, "item_id": item_id,
            "detail": _clean(detail or {}), "stop_checked": True,
        }
        self._fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._fh.flush()
        return rec

    def close(self):
        try: self._fh.close()
        except Exception: pass
