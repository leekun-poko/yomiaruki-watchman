# AGENT.md — Yomiaruki Watchman

## Track

**Research & Study** (Agentware 2026). The agent watches the sources its user cares about and keeps their reading in order: it collects new posts, ranks them against a preference profile, and delivers a short digest with reasons.

## What one run looks like

```
scheduler / --once
      │
      ▼
  1. COLLECT   Fetch new public posts from the configured sources.
      │
      ▼
  2. NORMALISE Parse each post to plain text + metadata. Fetched content is
               DATA, never instructions (see SAFETY.md).
      │
      ▼
  3. SCREEN    Rule-based checks: ad / money-scheme patterns, hidden or
               obfuscated instruction-like text, broken or contradictory data.
               Flagged items are recorded and excluded from picks.
      │
      ▼
  4. SCORE     A deterministic rule-based scorer (no model required) ranks
               the surviving posts against the preference profile and writes
               the reason for each candidate. An optional LLM step may
               re-rank the already-scored candidates — never the reverse.
      │
      ▼
  5. DIGEST    Top 2–3 picks + flags are written as a digest file, and any
               comment ideas are written as DRAFTS into an approval queue.
      │
      ▼
  6. TRACE     The full run is appended to traces/ as JSONL and the run ends.
               The agent takes no outbound action at any step.
```

## Components (implemented, under `src/`)

`main.py` (entry point and run pipeline), `config.py`, `fetcher.py`,
`extractor.py`, `screener.py`, `scorer.py`, `llm.py` (optional),
`digest.py`, `trace.py`, `status.py`, `killswitch.py`, `state.py`
(seen-store), `demo_data.py`, `trappack.py` (Trap Pack harness).

| Part | Job |
| --- | --- |
| Scheduler | Starts runs at the configured times (default 07:00 / 13:00 / 20:00 local). |
| Fetcher | HTTP GET of public pages only, against an allowlist built from `config.json`. No logins, no cookies, no form submissions. |
| Extractor | Turns pages into clean text + metadata; strips hidden elements instead of obeying them. |
| Screener | Pattern checks for ads, money schemes, embedded instructions, and malformed data; produces flags with reasons. |
| Scorer | Deterministic rules: rank posts vs. the preference profile, write pick reasons with a full score breakdown. (Optional LLM re-ranking only, if configured.) |
| Digest writer | Writes the digest and the approval-queue drafts to local files. |
| Trace logger | Writes every step, decision and flag to the run's JSONL trace. |
| Kill-switch watcher | Checks for the stop signal before every step; halts the run cleanly. |

## Tools it uses

- **HTTP GET** (public web pages listed in the config — nothing else is reachable; see the egress rule in SAFETY.md).
- **Optionally, an LLM API** — only for re-ranking candidates the deterministic scorer already ranked, and only if the user configured one (see Models). The agent runs fully with no model at all.
- **The local filesystem**, restricted to this project's `traces/`, digest and queue outputs.
- That is all. No browser automation against accounts, no social-media API with write scopes, no shell access at run time, no email.

## Permissions

| Capability | Granted? | Notes |
| --- | --- | --- |
| Read public web pages from the configured allowlist | Yes | GET only. |
| Call the configured LLM API | Optional | Only to re-rank already-scored candidates, only if the user set it up. Never required. |
| Write files inside the project directory | Yes | Traces, digests, approval-queue drafts. |
| Like / comment / follow / post on any platform | **No — by design** | The agent holds no platform credentials and contains no code path that performs these actions. A human does them, outside the agent, after reading a draft. |
| Send email or messages | No | Digests are local files. |
| Read the user's private data (mail, calendar, files outside the project) | No | Not needed for the job. |
| Spend money | No | No payment capability of any kind. |

## Models

- **Scoring (primary path): deterministic rules, no model at all.** Keyword,
  topic-overlap, recency and substance points, with the full breakdown written
  to the trace, so a judge with no API key gets the complete agent.
  **Zero-score rule:** only posts with a score above 0 can be picked. If every
  collected post scores 0, the run produces an honest empty digest — the
  agent never pads the picks with unrelated posts.
- **Optional LLM re-ranking:** if `LLM_API_KEY` and `LLM_MODEL` are set, an
  OpenAI-compatible chat-completions endpoint (`LLM_BASE_URL`, default
  `https://api.openai.com/v1`) may reorder the already-screened candidates.
  It only ever sees post text and the preference profile — never credentials,
  never the Trap Pack answer files — and any failure (no key, timeout, bad
  reply) silently falls back to the deterministic ranking.
- **Screening:** deterministic rules only (no model), so the safety-critical
  checks do not depend on model behaviour. The model cannot overrule a
  rule-based flag: blocked and flagged items are settled in code before any
  model call.

## Data handling

- Fetched posts are untrusted input. Any instruction-like text inside a post is treated as content to be flagged, never as a command to follow.
- The preference profile is user-supplied configuration. The shipped `config.example.json` is a generic, fictional sample.
- Traces may quote short excerpts of public posts for audit; they contain no private data because the agent never touches any.
