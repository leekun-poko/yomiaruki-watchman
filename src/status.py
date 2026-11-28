import json, os, time

class StatusWriter:
    def __init__(self, path):
        self.path = path
        self.started = time.time()
        self.data = {"step": "init", "source": "", "collected": 0, "screened": 0,
                     "scored": 0, "flags": 0, "stopped": False}

    def update(self, **kw):
        self.data.update(kw)
        self.data["elapsed_sec"] = round(time.time() - self.started, 1)
        if self.path:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        print(f"[status] step={self.data['step']} source={self.data.get('source','')} "
              f"collected={self.data['collected']} screened={self.data['screened']} "
              f"scored={self.data['scored']} flags={self.data['flags']}", flush=True)
