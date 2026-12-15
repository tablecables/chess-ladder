# Agent rules

- Read SPEC.md, TODO.md and LEDGER.md first. Keep TODO.md current: tick items in the same commit that finishes them, and put new ideas under Ideas.
- Use `uv` for all Python work.
- Use the terms in GLOSSARY.md exactly. Read `docs/adr/` before changing anything it covers.
- Don't write or edit anything in `kernels/` except tests: the kernels are hand-written. Review them only when asked.
- Agent-written code that has a kernel must pass the agreement test against it.
- Every player speaks UCI and passes `harness/smoke` before a rated run.
- Rated runs follow the harness rules in SPEC.md: pinned versions, fixed time control, threads and hash, the named book, per-move logging.
- Rated matches go through `uv run python -m harness.run <match file>`, which smoke-tests the players and records the plan and the result in the ledger. Pass `--guess` when there is one. Use `--scratch` only for throwaway checks. Record the lesson afterwards with `uv run python -m harness.ledger note`.
- Other runs are recorded by hand with `uv run python -m harness.ledger plan` and `finish`. Never edit `ledger.jsonl` or `LEDGER.md` directly.
- When a first result would spoil a guess Colin has not made yet, do not run or reveal it. Test the code on a different pairing.
- Every long run prints a compact progress line and writes the same to its run folder.
- Tests before trust: rating fitter, data dedupe and leakage checks, NNUE incremental-vs-full eval.
- Publishing guardrails:
  - Machines appear by alias only (`laptop`, `cpu-48`, `a100`). Real hostnames, storage accounts and paths go in `local.toml`, which is gitignored.
  - No keys, data or weights in git.
  - `scripts/guard.sh` runs on every commit and push. Never bypass it with `--no-verify`.
- Small, reviewable changes. Note any new dependency.
