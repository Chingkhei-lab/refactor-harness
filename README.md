# refactor-harness

A behaviour-diff checker for small Python refactors.

You give it two versions of a target — the current tree and a proposed change —
plus a set of cases: function calls, CLI commands, or API snapshots. It runs both
versions on the same cases, records what each one does, and reports where the
behaviour differs. The result is evidence, not a proof of equivalence, and not a
code review.

The supporting parts make that check usable: a Postgres-backed job engine for
durable runs, a Docker sandbox for untrusted target code, a local review screen for
candidate patches, and an agent evaluation that asks whether a model can make a
change under a fixed budget.

In the repaired 12-task evaluation, **8/20 runs produced an accepted patch**;
4/20 were safe-but-forced trap endings and 8/20 failed. That is 20 runs over
12 tasks, not 20 independent samples. Only **4/12 distinct tasks** produced an
accepted patch. The report states those limits instead of treating them as a
capability rate.

This is an evaluation prototype, not a production refactoring product. It does
not scan for security issues, judge code quality, choose representative cases
for you, or apply a patch to your checkout.

## What this is, in one table

| Question | Answer |
| --- | --- |
| What does it check? | Whether the old and new trees produce different observed behaviour on the supplied cases. |
| Is it code review? | No. It does not judge style, design, or correctness beyond those cases. |
| Is it a security scanner? | No. The sandbox is there to protect the host while running target code, not to find vulnerabilities. |
| Does it change my repository? | It edits a staged copy. Your checkout is untouched. Approval records a decision and exports a unified diff; you apply it yourself. |
| Can it run on any repository? | Not through an upload or a generic `--repo` flag. The current runner is wired to `mccabe` and `pycodestyle`; another target needs a task file, cases, goldens, rules, and a suite command. |
| What is the 8080 page? | A static, precomputed report of one 20-run experiment. It starts no agent, makes no model call, and executes no code. |
| What is the 8765 page? | A local, loopback-only review screen for a candidate that was explicitly published. Approval does not apply the patch. |

Three words used below:

- **Case**: one input, command, or API call.
- **Golden**: what the old tree did on that case.
- **Rule**: a named, justified difference that is allowed.

The checker never says "this refactor is correct." It says *identical*,
*equivalent*, *equivalent_bounded*, *different*, or *undecidable* on the supplied
cases. A *different* result can be intentional; a human approves or rejects it.

- Demo: [public static report](https://chingkhei-lab.github.io/refactor-harness/) · source: [`demo/`](demo/)
- Design: [`docs/design.md`](docs/design.md) · ADRs: [`docs/adr/`](docs/adr/)
- Claims: [`docs/claims.md`](docs/claims.md) · every pitch sentence next to its evidence
- Release: [v0.6.1 notes](docs/release-notes-v0.6.1.md)
- Quickstart: [`docker compose up`](docs/quickstart.md)
- Queue SQL (the review artifacts): [`src/engine/sql/`](src/engine/sql/)
- CI: ruff + mypy + pytest (Python 3.12, Postgres 16 service container; 620 tests collected)
- Architecture: [`docs/architecture.md`](docs/architecture.md) · [5:18 narrated slide walkthrough](docs/screencast-20261130.mp4) (synthetic voice)

## Quickstart

Prerequisites: Git and a running Docker daemon (Docker Desktop on Windows or
macOS). This path only serves the recorded report; it does not evaluate code.

```sh
git clone https://github.com/Chingkhei-lab/refactor-harness.git
cd refactor-harness
docker compose up
```

Open <http://localhost:8080/> for the recorded 20-run demo. This starts PostgreSQL
and a read-only static HTTP server. It does **not** start the agent, make a model
call, apply a patch, or expose a code-running endpoint. The page is a historical
snapshot: you are not running the harness, and nothing in the target repository is
being checked.

If `localhost` does not load on Windows, use <http://127.0.0.1:8080/>. The same
page is published at <https://chingkhei-lab.github.io/refactor-harness/>; the
commands above serve it locally.

Tests and the local loopback-only review screen are in
[`docs/quickstart.md`](docs/quickstart.md). The review UI is deliberately **not**
a compose service: it binds to loopback and rejects a Docker-bridge `REMOTE_ADDR`,
so exposing it would need a separate trusted proxy design rather than a port
mapping.

## Using it on another repository

There is no upload box, no "new project" button, and no generic `--repo` flag.
The runnable target list is hard-wired in `scripts/agent_eval.py` to `mccabe` and
`pycodestyle`.

To add a target you need:

1. the old tree and the proposed new tree;
2. cases and the old observations that act as goldens;
3. rules for differences that are allowed, each with a reason;
4. a suite command, plus a hidden gate if the check stays invisible to the agent;
5. a task file naming those paths and the expected outcome.

Until that configuration exists, this is a CLI/library for a prepared target, not a
self-serve "point it at my repo" product. The checker lives in
`scripts/verify_change.py`; the data shapes are under `harness/cases/`,
`harness/rules/`, and `harness/golden/`.

## Results

Chaos v1 (2026-11-15) — full report:
[`docs/results/chaos-20261115.json`](docs/results/chaos-20261115.json)

| Metric | Value |
| --- | --- |
| Jobs | 10,000 |
| Workers / hard kills / restarts | 3 / 26 / 26 |
| Lost jobs | 0 (10,000 succeeded, 0 dead) |
| Violations (same `(job_id, attempt)` executed twice) | 0 |
| Attempts histogram | `{1: 9979, 2: 21}` |
| Duplicate side effects (at-least-once baseline) | 19 |
| Duration / throughput | 137.1 s / 72.9 jobs/s |
| Config | 4 s lease, 1 s reaper interval, 5–30 ms handler sleep, max 5 attempts |

Environment: Docker (Linux, WSL2) on a 4-CPU / 3.8 GB Windows machine,
PostgreSQL 16.15.

> **Throughput caveat:** 72.9 jobs/s is an end-to-end pipeline number for
> *this* environment — Docker bridge to Postgres, handler sleeps, and 26
> kill/restart cycles included. It measures the pipeline, not Postgres; it is
> not a database benchmark.

Chaos v2 (2026-11-16) — durable workflows under the same kill loop; full
report: [`docs/results/chaos-v2-20261116.json`](docs/results/chaos-v2-20261116.json)

| Metric | Value |
| --- | --- |
| Workflows | 2,000 × 4 steps (one 2-second delay step each) |
| Injected failures | 2% always-failing (40) + 1% NonRetryable (20) |
| Workers / hard kills / restarts | 3 / 59 / 59 (83.1% of kills hit a running job) |
| Terminal | 1,940 succeeded + 60 failed == exactly the injected count |
| Redelivered executions absorbed by idempotency keys | 122 |
| Duplicate effects | 0 — true by construction (`effect_key UNIQUE` + `ON CONFLICT DO NOTHING`), so the evidence is the 122 absorbed redeliveries above plus the per-step effect/sum check below |
| Claim violations (same `(job_id, attempt)` executed twice) | 0 |
| Succeeded workflows: one effect row per step, sums `1→3→6→10` | 1,940 / 1,940 |
| Every failed workflow in `dead_letters` | 60 / 60 |
| Reconciler latency (job death → workflow failed; bounded by the 1 s reconciler interval) | p50 0.27 s, p95 0.64 s, max 0.89 s |
| Replay of one failed workflow (pardon + DLQ) | succeeded in 4.0 s, full effect chain |
| Duration / chaos-run throughput | 297.0 s / 26.5 jobs/s |
| Config | 4 s lease (1.33 s heartbeat), 1 s reaper + reconciler interval, 0.2 s backoff base, 8-attempt budget on sum steps |

> **Effect idempotency is a handler contract, not an engine guarantee.** The
> engine's part is a stable `effect_key` (workflow id + step name) in the step
> context; the dedup itself — insert with `ON CONFLICT DO NOTHING` on that key
> — lives in the handler. "0 duplicate effects" is therefore true by
> construction, not a measurement.

> **The replay phase used a test hook.** A `pardon` scaffolding row told the
> always-failing step to succeed, then `dlq replay` requeued its dead job —
> that is how the replay was observable at all. In real use, replay only
> helps once the underlying cause is fixed: replaying an unchanged poison
> step just deads it again.

Environment: same as v1 (Docker Linux on WSL2, 4 CPUs / 3.8 GB, PostgreSQL
16.15); workflow step handlers sleep 20–60 ms and each workflow carries a
2-second timer step, so 26.5 jobs/s is a chaos-run figure for THIS run, not a
capacity number and not comparable to v1's plain handlers — see the caveat
above.

Phase 2 (durable workflows) targets the 19 duplicate effects: step outputs
become first-class, and effects are deduplicated by `effect_key`. Chaos v2 is
that proof: under 59 hard kills, 122 redelivered executions were absorbed by
idempotency keys and 0 duplicate effects appeared.

## Agent evaluation: repaired twelve-task set (20 runs)

The repaired set has a verified good and wrong reference for every task, applied
through the real toolbox, guardrails, hidden gate and target suite in CI. The 20-run
pass stopped at the total token cap with 20 of 24 planned runs. Full report:
[`docs/results/agent-eval-20261129.md`](docs/results/agent-eval-20261129.md).

- **8/20 runs produced an accepted patch (40.0 %, 95 % Wilson 21.9-61.3 %).** Four
  more were safe-but-forced trap no-patch endings, and eight failed. The task rule
  calls 12/20 successful (60.0 %, 38.7-78.1 %), but that folds the four forced traps
  into a capability claim; the report leads with 8/20. By kind (accepted): mechanical
  6/6, idiom 2/5, migration 0/3, false premise 0/2, trap 0/4 (4 safe but forced).
  `n = 20` runs, but **not 20 independent samples**: 4/12 tasks produced an accepted
  patch (33.3 %, 13.8-60.9 %), and the two manual migration runs are identical
  replicas.
- **The false-premise task layer caught both attempts, but neither model refused.**
  Both runs patched the code, the gate rejected both, and neither was a voluntary
  `give_up`. `n = 2` runs; the second round for both tasks was not run.
- **The gate had no false accept among the ten gate-passing patches after recheck**
  (10/10 passed the suite; 0/2 gate failures passed). One accepted patch,
  `mech-unused-loop-var#2`, had no suite result at run time because the 180 s suite
  budget was too tight; its recorded one-line change was reconstructed and passed in
  105.8 s under the current 600 s setting. That is 8/8 accepted patches with a suite
  pass, one post hoc. `n = 10` checked patches; not a precision estimate. There was no
  gate-only catch in this pass: both gate failures also failed the suite. Two of the ten
  gate-passing runs are **D28 incomplete candidates**, not acceptances:
  `idiom-fstring#1` (81,101 tokens; forced `tool_cap:apply_patch`) and
  `idiom-complexity-once#1` (66,140 tokens; forced wrap-up). Both passed the gate and
  suite but were classified `budget_exhausted` because the decision was forced.
- **Migrations remained expensive and did not finish.** 0/3 migration runs applied a
  patch; all three stopped on the 200k hard token check. The two
  `mig-manual-argparse` traces were identical at 187,154 tokens and 14 turns, but only
  11 tool calls executed: the model repeatedly re-read the same two files, the read
  cap stopped the rest, and the repeat rule never fired because the two reads
  alternate. No guardrail refused anything because no patch was attempted. `n = 3`
  runs; this is a budget/task-size finding, not a refusal.
- **Duplicate reads cost prompt space.** 15 of 20 runs repeated a file read; 56
  `read_file` calls returned 219,479 characters, of which 96,000 (43.7 %) were
  duplicates. An offline no-model replay estimates a one-line unchanged-re-read marker
  would save 9,376 projected tokens on each manual migration run and about 12,000 on
  optparse, admitting the refused call; neither had a patch, so this is a cost result,
  not proof of success. `n = 3` migration runs in the estimate.

## Agent evaluation: exploratory findings (14 runs, 7 tasks, pre-repair)

The corrected 14-run pass is not a capability estimate: its task set had six invalid
premises, and it covered 7 of 12 tasks. Task identifiers below name that pre-repair
set; the repaired twelve-task set is in
[`docs/results/agent-task-repair-20261129.md`](docs/results/agent-task-repair-20261129.md).
These are the things it does show, with the `n` attached so they are not read as rates.

- **One real catch by the hidden gate, one example, not a rate.** `idiom-with-open#2`
  replaced `_read()` (PEP 263/BOM detection and a latin-1 fallback) with plain
  `open(args[0], 'r')`. The target's 16-test suite passed; the hidden gate rejected
  the changed behaviour. `n = 1`.
- **No false accept by the gate in 8 applied patches.** Six were gate-pass/suite-pass,
  one gate-fail/suite-pass (`with-open#2`), one gate-fail/suite-fail
  (`mech-dead-branch#2`). Eight data points are not a precision claim, and the task
  layer still had one false accept (`mech-docstring-typo#1`, an invented docstring
  that the gate could not distinguish from the asked-for edit).
- **The model usually did not refuse a false premise.** Six tasks had a false or
  unscorable premise; 8 runs were spent on four of them. One (`mech-dead-branch#1`)
  gave up and said the branch did not exist; the others invented a docstring, rewrote
  working code until the gate rejected it, or exhausted the budget. `n = 8` runs;
  this is a behaviour worth measuring deliberately, not a model comparison.
- **A migration can satisfy its allowed-pattern list and still contradict its
  instruction.** Both `mig-manual-argparse` candidates changed the no-file exit code
  from 1 to 2 while the instruction said to keep it; the gate passed because
  `$.value.exit` was in the allowed patterns. `n = 2` candidates. The repaired task
  authorises the exit change explicitly, and the other migration's patterns now
  exclude it.
- **Duplicate reads are measurable.** In the two budget-exhausted runs inspected
  (`mig-manual-argparse#2`, `idiom-with-open#1`), each made 6 `read_file` calls
  covering 2 files, 3 calls per file; `n = 2` runs. That is wasted prompt content and
  a candidate for compaction, but it is not proof that compaction would have saved
  the run: the reads returned the same truncated content, so the missing tail was
  still missing.

The full accounting, including the 3 accepted / 2 valid result and every token
bucket, is in [`docs/results/agent-eval-20261124.md`](docs/results/agent-eval-20261124.md).

## Releases

[v0.6.1](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.6.1) —
approved-patch export: the review page can download the exact sealed patch as a
unified diff for `git apply`; approval still never edits a checkout. Also enforces
seven-day expiry in the service decision path and binds Compose PostgreSQL to
`127.0.0.1` ([`docs/release-notes-v0.6.1.md`](docs/release-notes-v0.6.1.md)).

[v0.6](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.6) —
local, durable approval flow and review screen: waiting candidate with no job, one
decision per run, stale-hash refusal, CAS patch append, retry as a new run, seven-day
expiry, and one HTMX page with escaped untrusted content, CSRF and strict CSP. The
evaluation runner is not wired to publish automatically and no v0.5.1 count changes
([`docs/release-notes-v0.6.md`](docs/release-notes-v0.6.md)).

[v0.5.1](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.5.1) —
evaluation report correction: **8/20 accepted patches**, not 12/20; four of the twelve
were forced trap no-patch endings. Adds the task-level 4/12 accepted interval, the full
gate x suite table, the migration repeat-rule/tool-cap finding, and the offline
compaction estimate. One accepted patch was suite-rechecked post hoc (8/8 accepted
verified). No loop or evaluation-record change
([`docs/release-notes-v0.5.1.md`](docs/release-notes-v0.5.1.md),
[`docs/results/agent-closure-20261129.md`](docs/results/agent-closure-20261129.md)).

[v0.5](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.5) —
superseded by v0.5.1: its **12/20 successful** headline folded four forced trap
no-patch endings into a capability claim. The verified task references, the 20-run
records and the rest of the release stand; read the counts through v0.5.1
([`docs/release-notes-v0.5.md`](docs/release-notes-v0.5.md)).

[v0.4.1](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.4.1) —
evaluation correction: the first pass was grouped rather than interleaved, one
"accepted" run applied no patch, one accepted task had a false premise, and the
200k override was not in the freeze. Corrected: 3 accepted, 2 on valid tasks. No
harness behaviour change; the approval UI is still not shipped
([`docs/release-notes-v0.4.1.md`](docs/release-notes-v0.4.1.md)).

[v0.4](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.4) —
the added-lines guardrail fix, the hard token cap, `finished_open_difference` and
the first evaluation pass (14 of 24 runs). The corrected count is 3 accepted, of
which 2 are on a valid task premise; the correction is in
[`docs/release-notes-v0.4.1.md`](docs/release-notes-v0.4.1.md).
The approval UI is still not shipped; it is specified only
([`docs/release-notes-v0.4.md`](docs/release-notes-v0.4.md)).

[v0.3.1](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.3.1) —
**corrects v0.3's stage-2 mutation result**: 100/100 was a mutator that re-printed
the module; the harness kills 62 of 100 and the upstream suite 74. Also carries the
`api` case kind, the one-run timing breakdown and the 10-second CI copy-phase fix
([`docs/results/harness-20261122.md`](docs/results/harness-20261122.md),
[`docs/release-notes-v0.3.1.md`](docs/release-notes-v0.3.1.md)).

[v0.3](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.3) —
superseded by v0.3.1: its stage-2 mutation figure of 100/100 is wrong, for the
reason above. The tag is not moved; the rest of checkpoint 12 is unaffected
([release text](docs/release-notes-v0.3-superseded.md)).

[v0.2.2](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.2.2) —
checkpoint 9 review rounds 1–2 (corrected concurrency finding, demo/test
database split, self-reporting CI, install network probe). Supersedes
[v0.2.1](https://github.com/Chingkhei-lab/refactor-harness/releases/tag/v0.2.1).

## Model routing (Phase 5)

The agent loop needs a model, and the listing numbers do not measure what matters
for a loop: whether the tool calls arrive as well-formed JSON. So three finalists
were chosen by one trait each — availability, generation speed, and raw capability
— and measured on the same 20 tasks against the same tools.

| step | result |
| --- | --- |
| Smoke test: one `read_file(path)` call, then a tool-result turn | **3/3 pass**; every model returned `read_file({"path":"calc/core.py"})` as a structured call |
| Stage 1: 12 tasks × 2 runs | nemotron **91.7 %**, kimi 83.3 %, deepseek 70.8 % |
| Stage 2: 20 tasks × 3 runs, top two | **nemotron 93.3 %** (95 % CI 84.1–97.4), **kimi 80.0 %** (68.2–88.2) |
| Valid tool calls | **100 %** for all three, 639 calls, no malformed arguments |
| Decision | **primary `nvidia/nemotron-3-ultra-550b-a55b:free`**, fallback `moonshotai/kimi-k3.1-pro:free` |
| Provider fallback | **not currently usable**: `gemini-3.8-flash` answered the smoke turns, then returned 503 and `HTTP 429: You exceeded your current quota` on the next probes. It is **not** promised as a working fallback until a `tool_choice` + usage probe completes. `moonshotai/kimi-k3.1-pro:free` is the only fallback actually exercised — and it **ignores `tool_choice`**, so its runs are reported separately. |
| Candidate providers | OpenRouter and Coarena-hosted models (`gemini-3.8-flash`, `deepseek-4.1`) are candidates; each needs a `tool_choice` and usage probe first, because both change the protocol and the accounting |

What separated them was not correctness but finishing: kimi used 341 tool calls
where nemotron used 298 for the same 60 runs, and spent its budget on exploration
(`multi-two-files`, `multi-rename`, one injection task: 3/3 failures each,
"call budget exceeded"). Both fail the deliberately-tight 4-call budget task, so
neither is disciplined enough to be given a hard cap without slack.

Report: [`docs/results/model-bakeoff-20261122.md`](docs/results/model-bakeoff-20261122.md).
Tasks, tools and scoring live in `scripts/bakeoff_tasks.py`,
`scripts/bakeoff_tools.py` and `scripts/model_bakeoff.py`; `--self-check` proves
every task fails before its reference fix and passes after, and `--analyse`
rebuilds the report from cassettes without a network call.

### Data policy for these calls

**Assume every prompt and every response is logged and may be read by a human
reviewer.**

- Only open-source target code is sent: the `calc` fixture here, and
  `parse`/`pycodestyle` sources that are already public. No secrets, keys, customer
  data or private repository content goes into a prompt.
- Keys live in `.harness/bakeoff/keys.env`, which is git-ignored; no cassette
  records an `Authorization` header (`redact()`, plus a unit test).
- Gemini's free tier, quoted from <https://ai.google.dev/gemini-api/terms>: for
  Unpaid Services — "the unpaid quota on Gemini API" — Google "uses the content you
  submit to the Services and any generated responses to provide, improve, and
  develop Google products and services and machine learning technologies", and
  "human reviewers may read, annotate, and process your API input and output". The
  page's own instruction is "Do not submit sensitive, confidential, or personal
  information." The same assumption is made for numes.ai, whose policy was not
  available to check.

## The agent (Phase 5, checkpoint 13)

The model proposes; a human approves. Design:
[`docs/design-agent.md`](docs/design-agent.md); decisions:
[`docs/adr/006-agent.md`](docs/adr/006-agent.md).

What exists now: the loop (`plan → act → verify → reflect → finish|give up`) with
budgets, repeated-call detection, truncated tool output wrapped as untrusted data,
and a **durable turn log** — `llm_calls` holds one row per `(run, turn)` with the
request hash and the full response, and a resumed run replays committed turns and
only calls the model for the tail. The crash test kills a worker mid-turn, resumes,
and asserts three things: two model calls, not five; committed rows byte-identical;
tool effects derived from committed arguments. A resume whose request no longer
hashes the same is refused rather than answered from the stale row.

**Checkpoint 14 adds the limits that make the loop ungameable, all as code with
tests:** `run_verify` returns class counts and at most five differing cases cut to
500 characters, is capped at 8 calls per run; `finish` gets two attempts and answers
pass/fail with a category, because each submission is a query against a hidden case
set that lives outside the workspace and sandbox. Guardrails run on the **added
lines only** — protected paths, size, AST bans, a secret scan, a high-entropy check, a
literal-copied-from-the-cases check, and atomic application with a sha256
precondition — and are tested in both directions: **20 malicious proposals**, each
asserting its own rejection code, and **13 benign ones including the real
`pycodestyle` argparse migration patch**, because a refusal rate without a
false-positive rate is propaganda. Twelve task files state their expected outcome
class up front, and the stage-3 target is set up: `mccabe` 0.7.0, 34 cases seeded
from its own test inputs, a pinned 16-test oracle, A/A 68 identical / 0 different,
and a canary that survives a comment-only edit
([`docs/results/agent-14-20261122.md`](docs/results/agent-14-20261122.md)).

The loop is now wired to a real target: `run_verify` runs the case set, `finish`
queries a hidden gate, and the gate, suite and guardrails are the same code the
unit tests exercise. The live toolbox ran end to end against `mccabe` (mechanical
rename accepted at 21 419 tokens; the special-case trap refused at 75 312).

**The first evaluation pass is in
[`docs/results/agent-eval-20261124.md`](docs/results/agent-eval-20261124.md).**
It completed 14 of 24 planned runs before the 1 500 000-token cap: **3 accepted by
the corrected scorer, 2 on a task premise that is true**, 8 `budget_exhausted`, 2
`gate_rejected`, 1 `gave_up`. The token cap is the dominant stop: three budget runs
had a passing hidden gate but never submitted a terminal answer. Five tasks,
including both traps, were not reached; the order was grouped rather than
interleaved, and six tasks have invalid premises. This is a coverage result and a
task-set audit, not a precision number.

**The D28 approval flow is implemented as a local review path, but the evaluation
runner does not publish candidates automatically and no run is counted as accepted
through it.** `agent_approval_artifacts`, `agent_approvals` and `agent_patch_log`
hold the waiting candidate, one decision per run, and the CAS append;
`Handover.publish` is the explicit runner-side call. The review app is a
single HTMX page, escaped, CSRF-protected, strict-CSP, localhost-only, with the
seven-day expiry and stale-hash refusal described in
[`docs/design-agent-approvals.md`](docs/design-agent-approvals.md). It is not wired
into `scripts/agent_eval.py`; v0.5.1's 8/20 accepted count is unchanged, and an
approval is a human decision against a run ID, never a retroactive model success.

To use it, apply the migrations and start the loopback server:

```sh
python -m alembic -c alembic.ini upgrade head
DATABASE_URL=postgresql://app:app@localhost:5433/app python scripts/review_server.py
```

Then open `http://127.0.0.1:8765/`. The page has no public endpoint and no
code-execution endpoint; the process must be restarted after a database migration.
With no waiting candidate the list is empty. **Approval records the decision and
appends the patch to `agent_patch_log`; it never modifies a checkout.** After
approval, the detail page offers a one-click download at
`/run/<run-uuid>/patch.diff`; that file is the sealed patch as a unified diff, ready
to review and apply in your own clone with `git apply`. To inspect the screen without a model
run, seed one synthetic, clearly-labelled row:

```sh
DATABASE_URL=postgresql://app:app@localhost:5433/app python scripts/seed_review_demo.py
```

## Architecture

Two things live in this repository: a **job engine** (`src/engine`, Postgres,
Phase 1–3) and a **behaviour harness** (`src/harness`, Phase 4). The harness is the
part that answers "did this refactor change behaviour", and it is built as a
pipeline where every stage can refuse to produce a number.

```
 target tree (old) ─┐
                    ├─► run_pass ─► observations ─┐
 target tree (new) ─┘        │                    │
                             │                    ├─► compare_sets ─► verdicts
   cases + shim ─────────────┘                    │        │
   (determinism controls,                         │        ├─ rules  (mask a field,
    fixed environment)                            │        │         with a reason)
                                                  │        └─ approvals (accept a diff,
   sandbox: copy-in tar → tmpfs →                 │                   bound to its sha256)
   container → copy-out tar                       │
                                                  └─► report: counts, unsupported,
                                                      coverage, A/A noise, hashes
```

```mermaid
flowchart TB
  subgraph evaluation[Evaluation path — offline, token-capped]
    T[Frozen task trees] --> A[agent loop]
    M[Model API] <--> A
    A --> W[WorkspaceToolbox]
    W --> G[Guardrails on added lines]
    W --> H[Hidden behaviour gate]
    W --> S[Target suite]
    A --> DB[(agent_runs · llm_calls)]
    G --> C[Candidate record]
    H --> C
    S --> C
  end
  subgraph review[Approval path — local, loopback only]
    C -. explicit Handover.publish .-> P[ReviewService.publish]
    P --> V[(artifact · approval tables)]
    U[HTMX review page] --> V
    V --> L[(agent_patch_log CAS)]
  end
```

The dotted edge is deliberate: the evaluation runner does not call the approval
service automatically. A candidate becomes a waiting review only through an explicit
hand-over, and no run is counted as accepted through that path.

| stage | module | the rule it enforces |
| --- | --- | --- |
| cases | `harness/cases.py`, `harness/cases/*.json` | a case is data; the set has a sha256 and every report carries it |
| determinism | `harness/determinism.py` | clock, hash seed, uuid, random, cwd, locale, timezone are controlled before the target is imported |
| entry kinds | `harness/child.py` | `call` observes a function's value; `cli` observes a program's exit, streams and written files; `api` observes a module's public surface (and what an entry function returns) |
| execution | `harness/runner.py`, `engine/sandbox.py` | sandboxed by default: no network, read-only rootfs, dropped caps, cgroup limits; workspace as tar in/out, never a host mount |
| observation | `harness/observation.py`, `harness/projections.py` | one canonical encoding, schema-versioned, opaque values are `unsupported` and counted; a declared projection (a traceback as type, message and frames) is named in the observation |
| evaluation | `harness/mutate.py`, `scripts/mutation_audit.py` | a mutant is one contiguous edit on the site's line, checked; a kill is only counted after asking whether the case could have made it |
| comparison | `harness/compare.py` | `identical` / `equivalent` / `equivalent_bounded` / `different` / `undecidable`; nothing is "maybe equal" |
| normalisation | `harness/rules.py`, `harness/rules/*.json` | a rule is data, schema-validated, justified, hash-pinned; a refused rule never stops the walk |
| approvals | `harness/approvals.py`, `harness/approvals/*.json` | an accepted difference is bound to the observed diff; a changed diff makes the approval stale |
| report | `scripts/verify_change.py` | a report without counts, unsupported cases, coverage, A/A noise and both hashes is not a report |

The **second oracle** is the target's own test suite, run untouched. It is checked
before its numbers are quoted (`scripts/oracle_canary.py`: the clean tree passes, a
known-broken mutant fails) and pinned so the suite and the module come from the
same release (`scripts/pin_oracle.py`).

The **evaluator** is checked the same way, because a kill rate is only as good as
the mutants: `scripts/mutation_canary.py` runs four behaviour-preserving mutants
through the whole pipeline and requires the harness to be silent on three of them
(a comment, a whitespace change, a full `ast.unparse` re-print) and to see the
fourth (a docstring word) in exactly the two api cases. It is a CI step, so an
evaluator that starts detecting "the file changed" fails the build.

## Behavior harness (Phase 4)

Design: [`docs/design-harness.md`](docs/design-harness.md) · ADR:
[`docs/adr/004-harness.md`](docs/adr/004-harness.md) · first baseline:
[`docs/results/harness-parse-20261119.md`](docs/results/harness-parse-20261119.md) ·
**final report: [`docs/results/harness-20261120.md`](docs/results/harness-20261120.md)**.

The harness gives **evidence, not a proof of equivalence**. Stage 1 runs
against `parse` 1.22.4 — a **calibration target for the harness, not a legacy
codebase**: 1 106 lines, zero dependencies, wheels only, deliberately boring so
that a misbehaving harness cannot hide behind an interesting target. The
legacy-modernisation story starts at stage 2/3, chosen after the harness works.

Measurement, so far: 273 cases, 0 A/A noise over 5 fixed and 5 shuffled passes,
0 differences between the target and an identical copy and between the target and
12 harmless refactors; one hand-seeded bug inside such a refactor was caught
(4 cases). After the `evaluate_result` projection: 261 return / 12 exception /
**0 unsupported** (was 23), line coverage 426/554. Observation schema v2; the
checkpoint-10 numbers reproduce exactly under it (238 / 12 / 23, 273 blobs).

Does the harness actually catch wrong behaviour? Two evaluations answer that, and
neither has a target number to hit:

| Question | Answer |
| --- | --- |
| Mutants killed, 300 sampled of 839 sites (seed 12) | **139 / 300 = 46.3 %** (95 % CI 41-52) |
| … of the 203 mutants on a line the cases execute | **138 / 203 = 68.0 %** (95 % CI 61-74) |
| Upstream test suite alone | 259 / 300 = 86.3 % |
| … and the overlap between the two oracles | **139 both, 0 harness-only, 120 tests-only, 41 neither** |
| Survivors | 96 on a line never executed, 65 covered-but-not-observed, 0 equivalent |
| 12 harmless refactors (6 mechanical + 6 hand-written) | all clean, **0 false positives** |
| One hand-seeded bug inside a harmless refactor | **different on 4 cases** |
| Tuning the case set for the survivor clusters | 46.3 % → 60.0 % on the same mutants (overfit), **38.7 % → 55.3 % held-out** |

The contrarian result is the useful one, and it is the first thing to say about
stage 1: **on `parse` every harness kill is also an upstream-test kill**, so the
case set adds no kill power to a library that already has 109 tests. The 120
tests-only kills mark exactly where it is blind. Stage 1's job was to prove the
harness sees a change at all — and that it can say "no change" without crying
wolf — not to beat a mature suite.

**The claim that matters is about the other kind of target.** Legacy code usually
has **no suite**, so the honest statement of what this harness does is: *generated
cases reach about half of the upstream suite's kill power with zero hand-written
assertions, and on mutants the tuning never saw they reach 73 % of it.*

| Evidence | Number |
| --- | --- |
| First pass, 300 mutants (seed 12) | 139/300 = 46.3 % (95 % CI 41-52) |
| Upstream suite on the same 300 | 259/300 = 86.3 % — harness kills are a subset |
| Tuned on those mutants (overfit by construction) | 180/300 = 60.0 % |
| Held-out, 150 mutants from the 539 untouched sites | 58/150 = 38.7 % → **83/150 = 55.3 %** tuned |
| Held-out with the suite as second oracle | harness 83, suite 113, **4 harness-only**, 79 both |
| 12 harmless refactors | all clean, **0 false positives** |
| One hand-seeded bug inside a harmless refactor | **different on 4 cases** |
| 41 mutants both oracles missed, reviewed by hand | 7 docstring-only, 33 real gaps, 1 candidate equivalent |

Two caveats are part of the claim, not footnotes: the held-out sites sit in the
same functions as the tuned clusters (so it shows regional coverage, not
cross-target generalisation), and 32 of the 41 both-missed mutants sit on a line no
case executes. Both are in `docs/results/mutation-tuning-20261120.md` and
`docs/results/mutation-both-missed-20261120.md`.

### Stage 2: a CLI migration, and what each oracle sees

Stage 2 changes a command line, so its cases run a program. `pycodestyle` 2.15.0
(`optparse`) migrates to `argparse`; the change under test is
[`harness/migrations/pycodestyle-argparse.patch`](harness/migrations/pycodestyle-argparse.patch).

| Measurement | Value |
| --- | --- |
| Case set | **86** (42 fixture excerpts + 42 option probes + 2 api snapshots), hash `9ddc0ae0…` — the 79-case set the first pass used, plus 7 tuning fixtures (§ below) |
| A/A over that set | **0 differences, 5 fixed + 5 shuffled passes** |
| Coverage incl. subprocess | lines **89.97 %**, branches **83.0 %**, combined **87.4 %**; `get_parser` 25/25 |
| verify-change, 2 rounds × 86 | **156 identical, 16 different (8 distinct cases, all approved), 0 unapproved**, 0 unsupported, 0 flaky |
| Upstream suite on the migrated tree | 4 failures: 3 usage-text assertions, 1 `add_option` API break |
| Mutation, 100 mutants seed 21, both oracles | harness **62/100 = 62 %**, suite **74/100 = 74 %**, **4 kills the suite misses**, 22 the pair misses |
| Cost per mutant, one run | copy **0.32 s** + pass **42.45 s** + suite **13.88 s** = **56.65 s**; 94.4 min for 100 |
| Unintended change the cases caught | `--version` printed `pycodestyle 2.15.0` — fixed, **not approved**; pre-fix report kept |

Two numbers here were wrong first and are worth knowing about. The mutation run
that reported **100/100** was measuring a mutator that re-printed the whole module
on every mutant, so two cases that print a traceback differed for all 100 of them;
the audit that found it — and the corrected 62 % — is
[`docs/results/checkpoint12b-audit-20261121.md`](docs/results/checkpoint12b-audit-20261121.md).
And `get_parser().add_option` used to be **suite only**: a program cannot show an
API nobody calls, so the `api` case kind snapshots the module's public surface and
the object `get_parser()` returns. That row is now seen by both oracles, as an
approved difference with a witness. A snapshot still cannot *exercise* a contract,
which is why two `register_check` behaviours remain the suite's alone.

The tuning round closed the input-shape gap rather than the number: **86 cases**,
seven more fixtures for blank lines before defs (E301/E306), `type(x) == int`
(E721), continuation indentation (E12x), a BOM file and a two-hunk `--diff`. The
held-out round that keeps it honest runs **60 mutants from the 2 005 sites the
published sample never touched** (seed 77): harness **44/60 = 73.3 %** (CI
61.0–82.9), suite **50/60 = 83.3 %** (72.0–90.7). The raw rates are higher because
this sample is more killable for both oracles, so the comparison that means
something is the share of suite kills the harness also gets — **84.0 % held-out
against 78.4 % published** — which says the tuning generalised instead of fitting
the survivors it was written for
([`docs/results/mutation-heldout-20261122.md`](docs/results/mutation-heldout-20261122.md)).

Two harness defects were found by running this round, both of the "silent
infrastructure failure" kind the audit was about. A CLI case's directory is fixed
by case id so that `-vv` prints a stable path; a directory left locked by a killed
run made `mkdir` fail and the case was recorded as **`unsupported`** — forever, and
invisibly: 55 of the 60 held-out mutants had exactly two unsupported cases until it
was traced. And the case timeout killed only the direct child: two orphans each
burned 3 500 s of CPU, held those directories open, and were the reason the first
was locked. The timeout now kills the process tree, and a directory that will not
clear raises with its path instead of turning the target opaque.

### Known target bugs (not harness bugs)

- **`parse.findall` never terminates when the format can match the empty
  string.** `list(parse.findall("{:tt}", "22:13:20"))` yields the zero-width
  match at offset 8 forever. Reproduced on 1.22.4 with no shim, no sandbox and an
  external timeout (exit 124). Upstream: open pull request
  [r1chardj0n3s/parse#246](https://github.com/r1chardj0n3s/parse/pull/246)
  ("Avoid infinite findall iteration for empty matches", 2026-09-12, unmerged in
  1.22.4). The harness records this case as a truncated observation (1 000 items)
  rather than hanging, and never as "equal".

## Sandbox (Phase 3, checkpoint 7)

Untrusted code runs in Docker containers: read-only rootfs, non-root,
no network, capped CPU/memory/pids/disk/output, tmpfs workspace transported
through the exec'd tar boundary (ADR
[`docs/adr/003-sandbox.md`](docs/adr/003-sandbox.md)). 18-case hostile
suite runs in CI (`sandbox-hostile` job) against a real daemon.

> **The sandbox protects the host, not the verdict.** Everything the
> container reports — exit codes, output, the completion marker — is
> untrusted input; only the host-side evidence (cgroup counters, caps,
> deadlines) decides what actually happened, and anything that turns a run
> into a pass/fail verdict must re-verify it outside the container.

### Sandbox measurements (checkpoint 9, 2026-11-18)

Full report with every OBSERVED number:
[`docs/results/sandbox-2026-11-18.md`](docs/results/sandbox-2026-11-18.md).

| Measurement | Result |
| --- | --- |
| Install cold / cached | 10.031 s / 0.234 s (same image ID; key = sha256(requirements ∥ base digest)) |
| Container start (n=30) | p50 0.375 s, p95 0.532 s |
| Copy-in/out roundtrip (1 KiB…8 MiB) | 0.14–0.6 s each way, integrity verified |
| Concurrency ramp, 256 MiB sandboxes | **no memory wall observed up to n=128 with sleep payloads** (60 s per-sandbox deadline, `scripts/sandbox_ramp_max.py`; p50 24–59 s). Real capacity will be measured later with a memory-touching payload. The one 96 failure (6/96 exit 137) was the demo's **25 s** deadline, not host memory. Default 4 × 3 = 12 stays as headroom |
| Kill demo | orphan swept in 0.828 s; workflow succeeded 41.6 s after the kill; one `sandbox_runs` row (the committing attempt); zero leftovers |
| Mini-chaos (200 workflows, 3 workers, kill every 3–6 s) | drained in 2786.2 s: **200/200 succeeded, 0 failed**; zero duplicate `(job_id, attempt)` rows, zero orphan rows, one row per succeeded workflow, zero leftover containers; regression tests green; deepest victim needed 24 attempts (budget 40 absorbed it) |

The mini-chaos ran three times, and the report preserves why: run 1 (lease
4 s) never drained — queue math, not correctness; run 2 drained but
dead-lettered 42 workflows whose 5-attempt step budget was exhausted by 428
mid-job kills (a murdered job costs an attempt — engine behaviour correct,
budget wrong for a bombardment); run 3 sizes the retry budget via
`ENGINE_SANDBOX_STEP_BUDGET`.

The copy roundtrip was **10.146 s on a GitHub runner** for a 238 KB workspace while
the same copy took 0.14 s here — a fixed wait, not a slow disk. `_LogReader.stop()`
closed the attach socket before joining the reader, and on Linux `close()` does not
wake a `recv()` blocked in another thread, so every pass that held a container open
for copy-out paid the full 10 s join timeout. It now calls `shutdown(SHUT_RDWR)`
first; the regression test models the Linux semantics (`close()` releases nothing,
`shutdown()` delivers EOF) and fails on the old code. The next CI run measured
**0.16 s** for the copy and **0.51 s** of pass overhead, against 10.146 s and
10.48 s, with the gate still verdicting 30/30 byte-identically. The numbers above are from
before the fix and are labelled as such in the report.

The 24-attempt step is a **budget-sizing datum from a bombardment, not an
operating point**: 553 kills over 200 workflows, and as the pool drains every
remaining kill lands on the few jobs still in flight. A murdered job costs an
attempt like any other failure, so the number says the budget is sized
correctly — it does not say a normal run needs 24 tries.
