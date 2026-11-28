# Pre-publish checklist

Executed 2026-11-28 for the public repository (go-ahead received through the
main channel). The demo-video upload and the submission form remain for the
owner's final confirmation and are NOT done.

## Trim the run artifacts
- [x] `outputs/`: keep only a curated demo set — one demo digest, one partial
      (kill-switch) digest, and the approval-queue drafts that belong to the
      demo digest. Remove live-run digests (e.g. arXiv) or keep at most one,
      clearly real and public.
- [x] `traces/`: keep only the curated demo set — the demo run trace and the
      kill-switch run trace. Remove bulky live-run traces.
- [x] `state/seen.json`, `STOP`, `config.json`, `.env`: not in the repo
      (covered by `.gitignore`); verify with `git status` before pushing.

## Keep internal files out
- [x] `PLAN.md` is an internal working document: exclude it from the public
      repository (delete from the publish copy or list it in `.gitignore`
      for the publish step).
- [x] This checklist itself can stay or go; it contains nothing private.

## Privacy re-check (run the searches, read the hits)
- [x] Grep the whole publish copy for real names, real account handles,
      email addresses, health-related words, and any canary-like strings.
- [x] Confirm the only personal-data-shaped content is the fictional
      `config.example.json` sample and the fictional demo samples.
- [x] Confirm no `.env`, API key, or secret value exists anywhere in the copy.

## Fresh-clone end-to-end check
- [x] Clone the publish copy into a brand-new folder.
- [x] `python tests/run_tests.py` — all green.
- [x] `python -m src.main --demo` — completes offline, digest + trace written.
- [x] Kill switch from the fresh clone: `touch STOP` during a paced demo run
      halts with exit code 130 and a PARTIAL digest.
- [x] Follow the README quickstart's first live run (arXiv) once, end to end.
- [x] Read the README top to bottom once as a judge would; fix anything that
      contradicts the code before publishing.

## Only after the go-ahead
- [x] Create the public repository and push.
- [ ] Record the demo video per PLAN.md section 10.1 and upload it
      (unlisted), then submit the form. (External actions: main channel
      confirms first.)
