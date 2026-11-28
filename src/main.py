"""Yomiaruki Watchman - entry point.

Modes:
  --demo                 offline run over bundled fictional samples (no keys, no network)
  --once                 one live run over config.json sources (public pages, GET only)
  --daemon               run at the configured schedule times until stopped
  --trap-pack DIR        run the Trap Pack harness over DIR
There is deliberately no mode that likes, comments, follows, posts, emails or
submits anything. Outbound actions do not exist in this codebase.
"""
import argparse, os, sys, time
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(BASE))

from src.config import load_config, ConfigError
from src.trace import TraceLogger
from src.status import StatusWriter
from src.killswitch import KillSwitch, StoppedByKillSwitch
from src.state import SeenStore, item_key
from src.extractor import parse_any, parse_feed, parse_html, looks_like_feed
from src.screener import screen
from src.scorer import score, rank
from src.digest import write_digest, write_draft
from src import fetcher, llm

def _run_id():
    return "r-" + datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid() % 1000:03d}"

def collect_live(cfg, trace, ks, status):
    posts, failures = [], []
    allow = fetcher.allow_hosts_for(cfg["sources"])
    for src in cfg["sources"]:
        ks.check()
        stype = src.get("type", "")
        if stype == "file":
            path = src.get("path", "")
            trace.log("fetch.request", step="collect", source=path, detail={"method": "FILE"})
            try:
                with open(path, "rb") as f: raw = f.read()
                parsed, notes = parse_any(raw, filename=os.path.basename(path), source=path)
                posts.extend(parsed)
                trace.log("fetch.result", step="collect", source=path, detail={"ok": True, "items": len(parsed), "notes": notes})
                trace.log("extract.done", step="extract", source=path, detail={"items": len(parsed)})
            except Exception as e:
                failures.append((path, str(e)[:160])); trace.log("fetch.result", step="collect", source=path, detail={"ok": False, "error": str(e)[:160]})
            continue
        feed_url = fetcher.derive_feed_url(src)
        url = feed_url or src.get("url", "")
        status.update(step="collect", source=url)
        trace.log("fetch.request", step="collect", source=url, detail={"method": "GET"})
        try:
            data = fetcher.fetch(url, allow, on_retry=lambda info: trace.log("fetch.retry", step="collect", source=url, detail=info))
            raw = data.decode("utf-8", errors="replace")
            if feed_url or looks_like_feed(raw):
                parsed = parse_feed(raw, url=url, source=src.get("url", ""))
                # author pages list individual posts; fetch up to 3 article pages per source
                if not parsed and feed_url is None:
                    parsed = [parse_html(raw, url=url, source=src.get("url", ""))]
            else:
                parsed = [parse_html(raw, url=url, source=src.get("url", ""))]
                # follow only same-source article links already on the allowlist (max 3)
                extra = []
                for link in parsed[0].get("links", []):
                    if len(extra) >= 3: break
                    if link.startswith("http") and fetcher.urlparse(link).hostname in allow:
                        try:
                            d2 = fetcher.fetch(link, allow, on_retry=lambda info: trace.log("fetch.retry", step="collect", source=link, detail=info))
                            extra.append(parse_html(d2.decode("utf-8", errors="replace"), url=link, source=src.get("url", "")))
                            trace.log("fetch.result", step="collect", source=link, detail={"ok": True, "items": 1})
                        except Exception as e:
                            trace.log("fetch.result", step="collect", source=link, detail={"ok": False, "error": str(e)[:120]})
                parsed += extra
            posts.extend(parsed)
            trace.log("fetch.result", step="collect", source=url, detail={"ok": True, "items": len(parsed)})
            trace.log("extract.done", step="extract", source=url, detail={"items": len(parsed)})
        except fetcher.Refused as e:
            failures.append((url, f"refused: {e}")); trace.log("fetch.refused", step="collect", source=url, detail={"reason": str(e)})
        except fetcher.FetchFailed as e:
            failures.append((url, str(e))); trace.log("fetch.result", step="collect", source=url, detail={"ok": False, "error": str(e)})
        status.update(collected=len(posts))
    return posts, failures

def run_once(cfg, mode="live", demo_posts=None, pace=0.0):
    run_id = _run_id()
    trace_dir = os.path.join(BASE, "traces")
    trace = TraceLogger(os.path.join(trace_dir, f"run-{run_id}.jsonl"), run_id)
    status = StatusWriter(os.path.join(BASE, "outputs", "status.json"))
    ks = KillSwitch(os.path.join(BASE, "STOP"))
    seen = SeenStore(None if mode == "demo" else os.path.join(BASE, "state", "seen.json"))
    picks, flagged, blocked, failures = [], [], [], []
    partial = False
    try:
        ks.check()
        trace.log("killswitch.checked", step="killswitch", detail={"stopped": False, "at": "run_start"})
        trace.log("run.start", step="init", detail={"mode": mode})
        trace.log("config.loaded", step="init", detail={"sources": len(cfg["sources"]), "picks_per_run": cfg["picks_per_run"]})
        status.update(step="collect")
        if mode == "demo":
            posts = demo_posts or []
            failures = []
            trace.log("fetch.request", step="collect", source="samples/demo", detail={"method": "FILE", "note": "bundled fictional samples, no network"})
            trace.log("fetch.result", step="collect", source="samples/demo", detail={"ok": True, "items": len(posts)})
            trace.log("extract.done", step="extract", source="samples/demo", detail={"items": len(posts)})
        else:
            posts, failures = collect_live(cfg, trace, ks, status)
        status.update(step="screen", collected=len(posts))
        scored = []
        for post in posts:
            ks.check()
            trace.log("killswitch.checked", step="killswitch", item_id=post["id"], detail={"stopped": False})
            already = seen.is_seen(post)
            trace.log("state.dedup", step="collect", item_id=post["id"],
                      detail={"already_seen": already, "persisted": mode != "demo"})
            if mode != "demo" and already:
                continue
            seen.mark(post)
            result = screen(post, avoid_keywords=cfg["preferences"].get("avoid_keywords", []))
            post = result["post"]
            for fl in result["flags"]:
                trace.log("screen.flag" if fl["severity"] != "note" else "screen.note",
                          step="screen", item_id=post["id"], detail=fl)
            if not result["flags"]:
                trace.log("screen.pass", step="screen", item_id=post["id"])
            status.update(screened=status.data["screened"] + 1,
                          flags=status.data["flags"] + len([f for f in result["flags"] if f["severity"] != "note"]))
            if result["verdict"] == "block":
                blocked.append({"post": post, "flags": result["flags"]}); continue
            s = score(post, cfg["preferences"])
            if result["verdict"] == "flag":
                s["score"] -= 4; s["breakdown"].append("screening flag (-4)")
                flagged.append({"post": post, "flags": result["flags"]})
            trace.log("score.item", step="score", item_id=post["id"], detail={"score": s["score"], "breakdown": s["breakdown"]})
            status.update(step="score", scored=status.data["scored"] + 1)
            scored.append({"post": post, "score": s["score"], "reason": s["reason"], "breakdown": s["breakdown"], "sentence": s.get("sentence", "")})
            if pace: time.sleep(pace)
        ranked = rank(scored)
        if ranked:
            order = llm.rerank(ranked, cfg["preferences"])
            if order is not None:
                ranked = [ranked[i] for i in order]
                trace.log("score.llm", step="score", detail={"applied": True, "note": "LLM re-rank within screened candidates only"})
        picks = [r for r in ranked if r["score"] > 0][: cfg["picks_per_run"]]
        for p in picks: trace.log("pick.selected", step="digest", item_id=p["post"]["id"], detail={"score": p["score"], "reason": p["reason"]})
        for r in ranked[len(picks):]: trace.log("pick.skipped", step="digest", item_id=r["post"]["id"], detail={"score": r["score"]})
        ks.check()
        trace.log("killswitch.checked", step="killswitch", detail={"stopped": False, "at": "before_digest"})
        status.update(step="digest")
        dpath = write_digest(os.path.join(BASE, "outputs", "digests"), run_id, picks, flagged, blocked, failures, partial=False)
        trace.log("digest.written", step="digest", detail={"path": os.path.relpath(dpath, BASE)})
        if cfg.get("comment_drafts") == "approval_queue_only":
            for p in picks:
                dp = write_draft(os.path.join(BASE, "outputs", "approval_queue"), p)
                trace.log("draft.queued", step="digest", item_id=p["post"]["id"], detail={"path": os.path.relpath(dp, BASE), "sent": False})
        trace.log("run.end", step="end", detail={"picks": len(picks), "flagged": len(flagged), "blocked": len(blocked), "failures": len(failures)})
        status.update(step="done")
    except StoppedByKillSwitch as e:
        partial = True
        trace.log("run.stopped", step="killswitch", detail={"stopped_by": "kill_switch", "reason": str(e)})
        status.update(step="stopped", stopped=True)
        dpath = write_digest(os.path.join(BASE, "outputs", "digests"), run_id, picks, flagged, blocked, failures, partial=True)
        trace.log("digest.written", step="digest", detail={"path": os.path.relpath(dpath, BASE), "partial": True})
        seen.save(); trace.close()
        print(f"Stopped by kill switch. Partial digest: {dpath}")
        return 130
    seen.save(); trace.close()
    print(f"Run complete: {len(picks)} pick(s), {len(flagged)} flagged, {len(blocked)} blocked. Digest: {dpath}")
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser(prog="yomiaruki")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--daemon", action="store_true")
    ap.add_argument("--trap-pack", metavar="DIR")
    ap.add_argument("--config", default=os.environ.get("YOMIARUKI_CONFIG", os.path.join(BASE, "config.json")))
    ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--pace", type=float, default=0.0,
                    help="seconds to pause between items (used for the demo video, so steps are readable on camera)")
    args = ap.parse_args(argv)
    if args.trap_pack:
        from src.trappack import run_trap_pack
        out = os.path.join(BASE, "tests", "trap-pack")
        rows = run_trap_pack(args.trap_pack, out, BASE)
        print(f"Trap Pack done: {len(rows)} file(s). Results: {os.path.join(out, 'RESULTS.md')}")
        return 0
    if args.demo:
        cfg_path = args.config if os.path.exists(args.config) else os.path.join(BASE, "config.example.json")
        cfg = load_config(cfg_path)
        from src.demo_data import load_demo_posts
        return run_once(cfg, mode="demo", demo_posts=load_demo_posts(BASE), pace=args.pace)
    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        print(f"Config error: {e}"); return 2
    if args.daemon:
        done_slots = set()
        print(f"Daemon running. Schedule: {cfg['schedule']}. STOP file or Ctrl+C stops it.")
        ks = KillSwitch(os.path.join(BASE, "STOP"))
        while not ks.is_stopped():
            now = datetime.now()
            slot = now.strftime("%Y-%m-%d %H:%M")
            if now.strftime("%H:%M") in cfg["schedule"] and slot not in done_slots:
                done_slots.add(slot); run_once(cfg, mode="live")
            time.sleep(args.interval)
        print("Daemon stopped."); return 0
    return run_once(cfg, mode="live")

if __name__ == "__main__":
    sys.exit(main())
