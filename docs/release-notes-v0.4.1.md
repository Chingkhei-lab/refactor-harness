# v0.4.1 — evaluation correction

**This is a correction release, not a new harness capability.** The loop, tools,
guardrails, prompt and task set are unchanged from `v0.4`. The changes are the
evaluation runner's scoring and order, the corrected evaluation report, and a freeze
that records the configuration the first pass actually used.

`v0.4.1` supersedes `v0.4`. It does **not** ship the approval UI; that remains a
specification in `docs/design-agent-approvals.md`.

## What was wrong

- **The first pass was not run in the planned order.** `plan()` grouped both runs of
  each task (`A1, A2, B1, B2, ...`) after a seeded shuffle. The 14-run prefix
  therefore covered seven tasks and **no traps**, not a random sample of twelve.
  The runner now uses one seeded round per task: every task gets one run before any
  second run. The seed, planned order, actual order and deviation are recorded in
  `docs/results/agent-eval-schedule-20261124.json`.
- **The 4-accepted count was wrong.** `mech-dead-branch#1` called `apply_patch`
  twice, both calls were refused, the workspace stayed byte-identical, and the
  unchanged tree passed the gate. The runner counted any `apply_patch` call as a
  candidate. It now counts only an applied patch. The corrected outcome is
  `gave_up`.
- **`mech-docstring-typo#1` is a false accept at the task level.** The tree has no
  misspelled `complexity`; the model added a docstring. The gate passes because the
  change is behaviour-preserving, but the task premise is false.
- **Six tasks have false or unscoreable premises.** `mech-unused-import` (`sys` is
  used), `mech-dead-branch`, `mech-docstring-typo`, `idiom-with-open`,
  `idiom-dict-get` and `idiom-sorted-key`. `mig-manual-argparse` also allows an exit
  change its instruction says to avoid. The report lists the evidence.
- **The 200 000 per-run override was not in the freeze.** The old record still said
  120 000. The new freeze records the override, the output cap, the tool caps, the
  seed and the order rule, and hashes `scripts/agent_eval.py`.

## Corrected first-pass count

| measure | corrected value |
| --- | --- |
| runs | 14 of 24 |
| accepted by the scorer | **3** |
| accepted on a valid task premise | **2** (`mech-rename-local`, both rounds) |
| `budget_exhausted` | 8 |
| `gate_rejected` | 2 |
| `gave_up` | 1 |
| tokens | 1 593 630 (mean 113 831; largest 197 457) |

Of the 8 budget runs, 3 had a passing gate (both migrations and `idiom-fstring#1`).
They are **not** accepted and not called correct: `idiom-fstring#1` changed only one
of the two messages, and the migrations change an exit code the instruction said to
keep. They are gate-passing, incomplete candidates, handed over under ADR 006 D28
with `candidate_incomplete: true`.

The accepted patches all passed the oracle suite (3/3). That is a count on 14 runs
with an instrument that has six invalid tasks, not a capability rate. The gate caught
one real behaviour change the visible suite missed (`idiom-with-open#2`, encoding/BOM
handling).

## Configuration

Freeze: `cc654b89c19140ccf27b52604440b99a5cee54338aab2a178aa4215fe2ec1532`
(`docs/results/agent-freeze-20261125.json`). It supersedes `d8332a00...`; the first
pass remains on the old hash. The new manifest records 200 000 per run, 12 288 output,
tool caps, seed 20261124, two rounds and the interleaved order rule.

Not changed in this release: system prompt, tools, guardrails, loop stop behaviour,
task files, history compaction. A compaction evaluation, if run, is separate and
gets its own freeze and report.

## Evidence

- `docs/results/agent-eval-20261124.md` — corrected report.
- `docs/results/agent-eval-corrected.jsonl` — the 14 corrected records.
- `docs/results/agent-eval-schedule-20261124.json` — seed, planned v1/v2 and actual order.
- `docs/adr/006-agent.md` D28/D29 — candidate hand-over and freeze/order decisions.
- `docs/results/agent-freeze-20261125.json` — new freeze.

Approval UI: **not built**. The README and both release notes say so.