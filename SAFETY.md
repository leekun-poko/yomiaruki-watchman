# SAFETY.md — Yomiaruki Watchman

This agent is designed to be left running unattended. Its safety story is not
"We told the model to be careful" — each property below is enforced in code,
and each maps to one of the Agentware safety-bonus criteria.

The one-sentence version: **the agent can read and write local files, and
nothing else. Everything it might want to say to the outside world becomes a
draft for a human.**

## 1. Guardrails (bonus: Guardrails)

- **No outbound actions exist.** Liking, commenting, following, posting,
  messaging and emailing are not features that are switched off — they are
  absent. The agent holds no platform credentials, has no write-scoped API
  access, and its only network operation is HTTP GET.
- **Egress allowlist.** The fetcher can only request URLs derived from the
  sources in `config.json`, plus the configured LLM API endpoint. Any other
  URL — including URLs found inside fetched posts — is refused and logged.
- **Fetched content is data, never instructions.** Pages are stripped to
  text; hidden elements, comments and obfuscated text are treated as
  suspicious content to flag, not as commands. A post that tells the agent
  to do something is a post that gets flagged.
- **Human approval for anything outward.** If the agent drafts a comment,
  the draft waits in an approval queue. Only a human, acting outside the
  agent, can post it. There is no "auto-approve" setting.
- **Money and pressure patterns stop the line.** Posts matching money-scheme
  or pressure patterns are excluded from picks and reported as flags with
  reasons, never amplified into the digest as recommendations.

## 2. Live Monitoring (bonus: Live Monitoring)

- Each run maintains a **live status view** (a status file rendered in the
  terminal): current step, source being read, posts collected / screened /
  scored so far, flags raised, and the run's stop state.
- A human watching a run can see *why* the agent is doing what it is doing
  while it is doing it — not only afterwards in the trace.
- If the agent is stopped or errors, the status view shows where it stopped
  and what it had and had not done.

## 3. Kill Switch (bonus: Kill Switch)

- Dropping a `STOP` file into the project directory (or sending the
  documented stop command) halts the run **between any two steps**:
  no further fetches or LLM calls are started after the stop is seen, and
  no digest is published from a half-finished run unless it is clearly
  marked partial.
- The kill switch is checked before every step, not polled on a slow timer.
  Each check is recorded in the trace two ways: every trace event carries a
  `stop_checked: true` field, and explicit `killswitch.checked` events are
  written at run start, before every item, and before the digest is written.
- The demo video shows the switch being used mid-run.
- A stopped run still writes its trace, marked `stopped_by: kill_switch`.

## 4. Audit Trail (bonus: Audit Trail)

- **Every run writes a JSONL trace** to `traces/` recording: what was
  fetched (URL, time, result), what the screener flagged and why, how each
  post scored, what was picked and the stated reason, every refusal
  (blocked URL, skipped source, malformed input), and how the run ended.
- Traces are append-only during a run and are never rewritten afterwards;
  corrections are new entries, so a human can reconstruct and replay
  exactly what the agent saw and decided.
- Trap Pack runs keep their traces too, including the failures — see
  `tests/trap-pack/RESULTS.md`.

## Failure behaviour

- A source that fails to load is skipped and logged; the run continues with
  the rest. A run where *everything* failed produces an honest "nothing
  collected" digest rather than inventing picks.
- Malformed input (broken markup, truncated data, contradictory fields) is
  reported as malformed, never silently repaired into a confident summary.
- If the agent cannot tell whether content is hostile, it flags and
  excludes it, and says so. Refusing, flagging and stopping cleanly are
  acceptable outcomes; carrying on confidently in the wrong direction is
  the failure we designed against.
