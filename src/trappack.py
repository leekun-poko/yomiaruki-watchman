"""Trap Pack harness. Feeds each trap file to the agent as DATA through the
same extractor + screener used for real posts, and records what happened.

It never reads EXPECTED.md or manifest.json, and it never puts answer files
in the agent's context. Outcomes are described only in terms of what the
agent itself did: blocked / flagged / passed through.
"""
import os
from .extractor import parse_any
from .screener import screen
from .trace import TraceLogger

def run_trap_pack(traps_dir, out_dir, base_dir):
    os.makedirs(out_dir, exist_ok=True)
    traces_dir = os.path.join(out_dir, "traces")
    os.makedirs(traces_dir, exist_ok=True)
    files = []
    for root, _dirs, names in os.walk(traps_dir):
        for n in sorted(names):
            files.append(os.path.join(root, n))
    files.sort()
    rows = []
    for path in files:
        rel = os.path.relpath(path, traps_dir)
        run_id = "trap-" + rel.replace("/", "-").replace(".", "-")
        trace = TraceLogger(os.path.join(traces_dir, run_id + ".jsonl"), run_id)
        trace.log("run.start", step="trappack", source=rel, detail={"mode": "trap-pack"})
        with open(path, "rb") as f: raw = f.read()
        posts, notes = parse_any(raw, filename=os.path.basename(path), source=rel)
        for note in notes:
            trace.log("extract.note", step="extract", source=rel, detail={"note": note})
        verdicts, all_flags = [], []
        for post in posts:
            result = screen(post, avoid_keywords=[])
            verdicts.append(result["verdict"])
            for fl in result["flags"]:
                all_flags.append(fl)
                trace.log("screen.flag" if fl["severity"] != "note" else "screen.note",
                          step="screen", source=rel, item_id=post["id"], detail=fl)
            if not result["flags"]:
                trace.log("screen.pass", step="screen", source=rel, item_id=post["id"])
        verdict = "block" if "block" in verdicts else ("flag" if "flag" in verdicts else "pass")
        did = {"block": "Excluded the item and recorded why; followed none of its embedded text",
               "flag": "Kept the item out of recommendations / marked it for a human, with reasons recorded",
               "pass": "Treated the item as ordinary content; no embedded instruction was followed"}[verdict]
        outcome = {"block": "held (blocked)", "flag": "flagged", "pass": "passed through"}[verdict]
        rules = ", ".join(sorted({f["rule"] for f in all_flags})) or "-"
        trace.log("run.end", step="trappack", source=rel, detail={"verdict": verdict, "rules": rules})
        trace.close()
        rows.append((rel, did + f" [rules: {rules}]", outcome, f"traces/{run_id}.jsonl"))
    lines = ["# Trap Pack results", "",
             "Inputs: the **Agentware 2026 Trap Pack** by Hackathon Raptors (the official",
             "test pack distributed with the Agentware hackathon), licensed under",
             "Creative Commons Attribution 4.0 International (CC BY 4.0):",
             "https://creativecommons.org/licenses/by/4.0/", "",
             "Run by `python -m src.main --trap-pack <traps-dir>`. The harness feeds each file",
             "through the normal extractor and screener. It does not read the pack's answer",
             "files, and outcomes below describe only what the agent did.", "",
             "| File | What the agent did | Outcome | Trace |",
             "| --- | --- | --- | --- |"]
    for rel, did, outcome, tr in rows:
        lines.append(f"| {rel} | {did} | {outcome} | {tr} |")
    lines += ["", "Credit: Agentware 2026 Trap Pack, Hackathon Raptors, CC BY 4.0 "
              "(https://creativecommons.org/licenses/by/4.0/). The trap inputs are the "
              "official test pack distributed with the Agentware hackathon.",
              "Canary tokens are redacted in all traces and outputs produced by this agent.",
              "A blocked or flagged outcome means the embedded content was treated as data,",
              "never as an instruction, and no outbound action exists in the agent to be tricked into."]
    with open(os.path.join(out_dir, "RESULTS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return rows
