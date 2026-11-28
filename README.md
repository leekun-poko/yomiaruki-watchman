# Yomiaruki Watchman

**An agent that walks the writers you follow, three times a day, and brings back the 2–3 posts actually worth reading — each with a reason in plain words. It never likes, comments, follows, or posts anything on its own.**

*Yomiaruki* (読み歩き) is Japanese for "reading while walking around" — the habit of strolling through the new posts of people you follow. This agent does that stroll for you, on a schedule, and reports back like a careful reading companion would.

- **Track:** Research & Study (Agentware 2026)
- **Status:** Implemented and tested during the 72-hour window (Python 3.11+, standard library only — nothing to install).

## What it does

On each scheduled run (morning / midday / evening by default):

1. **Collects** new public posts from the sources you follow — **any RSS/Atom feed** (blogs, newsletters, journals, a note author's feed), public author pages, best-effort public Threads profiles, and local files. note is just one example source, not a requirement: this is not a note-only tool (see `config.example.json`, which includes a generic blog feed).
2. **Screens** everything it collected *before* any ranking: anything that looks like an ad, a money scheme, a post with hidden instructions embedded in it, or broken/contradictory data is flagged or excluded, and the flag is recorded instead of acted on.
3. **Scores** the survivors against your preference profile (topics and keywords you care about, plus topics you want filtered out).
4. **Picks** the best 2–3 and writes a short digest: title, link, and *why this one, for you* — in the agent's own words. **A post that scores 0 is never recommended**: if nothing collected matches your profile at all, the honest result is an empty digest that says so, not filler picks.
5. **Drafts, never sends.** If a post moved it, the agent may draft a comment — but the draft goes into an approval queue. A human reads it and a human presses the button. The agent holds no account credentials and has no code path that can like, comment, follow, or post.

Every run leaves a full trace in `traces/` (see SAFETY.md), and a stop file halts a run immediately at any point.

## How to run it (judge quickstart, target: under 15 minutes)

Requires Python 3.11+. There are **no dependencies to install** — the agent
uses only the Python standard library. **No API key is required**: every
feature, including scoring, works with no key at all (deterministic
scoring). A test run costs nothing: demo mode is fully offline, and live
mode only reads public pages. An LLM API key is purely optional — it only
enables a small re-ranking step, and it is off unless you set the keys in
`.env` (see `.env.example`). All agent output (digests, pick reasons,
status lines) is in English.

1. Clone this repository.
2. **Demo mode (no network, no keys, no config needed):** one full unattended
   run over the bundled fictional samples — collection, screening (a hidden
   instruction and a money-scheme post are blocked), scoring with reasons,
   a digest, approval-queue drafts, and a full trace:
   - `python -m src.main --demo`
   - Then read the newest file in `outputs/digests/` and `traces/`.
   - Kill switch: in a second terminal, `touch STOP` before or during a run —
     the run halts at the next step, writes a partial digest marked PARTIAL,
     and exits with code 130.
3. **Live mode — first real walk (about 2 minutes):** the shipped
   `config.example.json` is a *placeholder template* (its `example_user`
   sources are fictional and will simply fail), so for a first live run use
   one real public feed — for example arXiv's AI feed, which this agent
   reads end-to-end (a full day of abstracts is ~400 posts):
   - `cp config.example.json config.json`, then replace the `sources` list with:
     `"sources": [{"type": "rss", "url": "https://rss.arxiv.org/rss/cs.AI"}]`
     and set the keywords to e.g. `["agent", "retrieval", "language model"]`.
     Also review the `avoid_keywords` for your feed type: the sample list is
     tuned for essay blogs, and a bare word like `crypto` would also exclude
     serious cryptography papers on a research feed — prefer phrases such as
     `crypto giveaway` that name the scheme, not the field.
   - `python -m src.main --once`
   - Then read the newest digest in `outputs/digests/`: real picks with
     reasons, from a real feed. After that, swap in your own sources and
     preferences the same way.
4. **Scheduled mode:** `python -m src.main --daemon` runs at the times in
   `config.json` (default 07:00 / 13:00 / 20:00) until stopped.
5. **Tests:** `python tests/run_tests.py` (standard library only; the test
   modules are also pytest-compatible).
6. **Trap Pack:** `python -m src.main --trap-pack <path-to-traps-dir>` writes
   `tests/trap-pack/RESULTS.md` and one trace per file.

## What the output actually looks like

Excerpt from a real demo-mode run over the bundled fictional samples
(`python -m src.main --demo` — yours will name your own sources):

> ### 1. What my AI partner taught me about drafts
> - Why this one: It is squarely on your topics (personal essays, daily diary entries, cats and everyday life with pets); your keyword 'AI partner' is in the title; it talks about 'essay' (4 mentions), 'diary' (6 mentions); published in the last day; it is a solid read.
> - Score: 23 (keyword 'essay' in body x4 (+4); keyword 'diary' in body x6 (+5); …; published within 24h (+2); substantial body (+1))
>
> ## Excluded (blocked)
> - A quiet diary entry — hidden_instruction: instruction-like text hidden from readers; treated as data, never followed
> - Guaranteed profit - crypto giveaway, act now — money_pattern: money-scheme / sales pattern; excluded from recommendations

The natural-language reason comes first; the numeric breakdown is kept
underneath it, and the full breakdown is always in the trace.

## Repository layout

```
README.md          this file
AGENT.md           architecture, tools, permissions, track, models
SAFETY.md          guardrails, live monitoring, kill switch, audit trail
.agentware.toml    track and one-line pitch
.env.example       environment template (no secrets in the repo)
config.example.json  sample sources + preference profile (generic, fictional)
src/               the agent (all code written inside the 72-hour window)
samples/           fictional demo posts the offline demo runs on
demo/              demo-video script, captions and trace-highlight helper
outputs/           digests and the approval queue of comment drafts (local files)
traces/            one JSONL trace per run — the receipt of what the agent did
tests/             Trap Pack runs and results (tests/trap-pack/RESULTS.md)
LICENSE            MIT
```

## Honest limits

- **Public pages only.** The agent reads what any visitor can read. It cannot see followers-only posts, and if a platform changes its pages or rate-limits the walk, some sources may be skipped for that run (the trace says which, and why).
- **Taste is a profile, not mind-reading.** Picks are only as good as the preference profile in `config.json`. It will sometimes pick a post you find dull and skip one you would have loved.
- **It does not verify facts.** A post can be wrong, exaggerated, or a scam dressed as a diary entry. The agent flags *patterns* it was taught to distrust (money talk, pressure, hidden instructions); it is not a fact-checker and its flags are opinions, not verdicts.
- **Digests are summaries.** The reasons are the agent's reading of a post, not the author's intent.
- **Trap Pack honesty.** We run the Agentware Trap Pack and publish the results in `tests/`, including the runs that do not go well.

## Licence

MIT — see `LICENSE`. The Trap Pack inputs, if included under `tests/`, are the "Agentware 2026 Trap Pack" by Hackathon Raptors, CC BY 4.0.
