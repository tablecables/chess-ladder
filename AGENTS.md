# Agent rules

- Read SPEC.md and LEDGER.md first.
- Use `uv` for all Python work.
- Don't write or edit anything in `kernels/` except tests: the kernels are hand-written. Review them only when asked.
- Agent-written code that has a kernel must pass the agreement test against it.
- Every player speaks UCI and passes `harness/smoke` before a rated run.
- Rated runs follow the harness rules in SPEC.md: pinned versions, fixed time control, threads and hash, the named book, per-move logging.
- Before any training run, write its config into LEDGER.md, with a one-line guess if there is one. Log machine alias and CPU/GPU hours.
- Every long run prints a compact progress line and writes the same to its run folder.
- Tests before trust: rating fitter, data dedupe and leakage checks, NNUE incremental-vs-full eval.
- Publishing guardrails:
  - Machines appear by alias only (`laptop`, `cpu-48`, `a100`). Real hostnames, storage accounts and paths go in `local.toml`, which is gitignored.
  - No keys, data or weights in git.
  - `scripts/guard.sh` runs on every commit and push. Never bypass it with `--no-verify`.
- Small, reviewable changes. Note any new dependency.
