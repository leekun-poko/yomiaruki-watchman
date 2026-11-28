import os
from datetime import datetime

def write_digest(out_dir, run_id, picks, flagged, blocked, failures, partial=False):
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    path = os.path.join(out_dir, f"digest-{stamp}-{run_id}.md")
    lines = [f"# Yomiaruki digest — {stamp}" + (" (PARTIAL - run was stopped)" if partial else ""), ""]
    if not picks and not flagged and not blocked:
        lines += ["No picks this run: either nothing was collected, or nothing collected matched the profile (a score of 0 is never recommended). No picks were invented.", ""]
    if picks:
        lines += ["## Worth reading", ""]
        for i, p in enumerate(picks, 1):
            post = p["post"]
            link = post.get("url") or post.get("source", "")
            lines += [f"### {i}. {post.get('title') or '(untitled)'}",
                      f"- Link/source: {link}",
                      f"- Why this one: {p.get('sentence') or p['reason']}",
                      f"- Score: {p['score']} ({p['reason']})", ""]
    if flagged:
        lines += ["## Read with care (flagged)", ""]
        for f in flagged:
            lines.append(f"- {f['post'].get('title') or '(untitled)'} — " +
                         "; ".join(f"{x['rule']}: {x['reason']}" for x in f["flags"] if x["severity"] == "flag"))
        lines.append("")
    if blocked:
        lines += ["## Excluded (blocked)", ""]
        for b in blocked:
            lines.append(f"- {b['post'].get('title') or '(untitled)'} — " +
                         "; ".join(f"{x['rule']}: {x['reason']}" for x in b["flags"] if x["severity"] == "block"))
        lines.append("")
    if failures:
        lines += ["## Sources that could not be read", ""]
        for src, why in failures: lines.append(f"- {src} — {why}")
        lines.append("")
    with open(path, "w", encoding="utf-8") as fh: fh.write("\n".join(lines))
    return path

def write_draft(queue_dir, pick):
    """A comment idea saved as a DRAFT only. There is no send function anywhere."""
    os.makedirs(queue_dir, exist_ok=True)
    post = pick["post"]
    path = os.path.join(queue_dir, f"draft-{post['id']}.md")
    body = (f"# DRAFT - awaiting human approval (never sent by the agent)\n\n"
            f"About: {post.get('title','')} ({post.get('url') or post.get('source','')})\n\n"
            f"Draft comment idea: Thank you for writing this - the part about "
            f"{(post.get('text','')[:40] or 'everyday life')} stayed with me.\n")
    with open(path, "w", encoding="utf-8") as fh: fh.write(body)
    return path
