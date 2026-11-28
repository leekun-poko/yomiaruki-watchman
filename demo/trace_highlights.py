"""Print only the load-bearing lines of a trace, for demo shot 4.

A full trace is an audit document, not a presentation. This picks the
fetch -> screen (block) -> score -> pick -> run.end spine and prints one
compact line per event, so a viewer can follow the run in seconds.
Usage: python3 demo/trace_highlights.py <trace.jsonl>"""
import json, sys

WANT = ["fetch.request", "fetch.result", "screen.flag", "score.item",
        "pick.selected", "run.end"]

def main(path):
    shown = {w: 0 for w in WANT}
    for line in open(path, encoding="utf-8"):
        try: e = json.loads(line)
        except Exception: continue
        ev = e.get("event")
        if ev not in WANT: continue
        if ev == "score.item" and shown[ev] >= 1: continue
        if ev == "screen.flag" and shown[ev] >= 2: continue
        if ev in ("fetch.request", "fetch.result", "pick.selected", "run.end") and shown[ev] >= 3: continue
        shown[ev] += 1
        d = e.get("detail") or {}
        extra = ""
        if ev == "screen.flag": extra = " -> " + str(d.get("severity", "")) + ": " + str(d.get("rule", ""))
        if ev == "score.item": extra = " -> score " + str(d.get("score", ""))
        if ev == "run.end": extra = " -> " + str(d.get("picks", "")) + " picks"
        print(f'{e.get("seq", "?"):>3}  {ev}{extra}')

if __name__ == "__main__":
    main(sys.argv[1])
