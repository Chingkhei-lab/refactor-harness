# Claims ledger

Each row is a sentence from the pitch, its scope, and the file, test, or report
that backs it. A claim without evidence is cut or rewritten. The status values are:
**measured**, **tested**, **supported with qualifier**, **design intent, not wired**,
and **cut**.

Last verified: **2026-12-03**. Targeted checks run on this tree:

```text
python -m pytest tests/test_harness_compare.py tests/test_demo.py -q   # 12 passed
TEST_DATABASE_URL=postgresql://app:app@127.0.0.1:5433/app_test \
python -m pytest tests/test_agent_approvals.py -q                     # 21 passed
```

This is evidence for the claims below, not a full-suite result and not a precision
estimate.

## The pitch

| # | Pitch sentence | Scope / qualifier | Evidence | Last verified | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | "It is a behaviour-diff checker for small Python refactors." | Small Python libraries and CLI tools, not web apps, services, or databases. | [README](../README.md); [design-harness](design-harness.md); targets in [`scripts/agent_eval.py`](../scripts/agent_eval.py) | 2026-12-03 | tested |
| 2 | "It runs old and new trees on the same cases and reports where the observation differs." | Observed behaviour on the supplied cases. It cannot see a difference no case exercises. | [`harness/compare.py`](../harness/compare.py); [`harness/runner.py`](../harness/runner.py); [compare tests](../tests/test_harness_compare.py); [parse result](results/verify-change-parse-20261119.md) | 2026-12-03 | tested |
| 3 | "It produces evidence, not proof, and it is not code review or a security scanner." | A pass means the cases did not distinguish the trees. It says nothing about style, design, security, or unexercised behaviour. | [README](../README.md); [design-harness](design-harness.md); [mutation limits](results/mutation-parse-20261119.md) | 2026-12-03 | supported with qualifier |
| 4 | "It does not apply a patch or edit your checkout." | The check edits a staged copy. In the review path, approval writes a decision and exports a diff; it does not run `git apply` or change a workspace file. | [`src/engine/approvals.py`](../src/engine/approvals.py); [approval design](design-agent-approvals.md); [`test_approved_patch_exports_only_after_approval`](../tests/test_agent_approvals.py) | 2026-12-03 | tested |
| 5 | "The Postgres job engine gives durable jobs, `SKIP LOCKED` claiming, fencing, leases, heartbeats, a reaper, and bounded retries." | This is the harness's own job path, not every command in the repository. | [`src/engine/jobs.py`](../src/engine/jobs.py); [concurrent-claim tests](../tests/test_concurrent_claim.py); [heartbeat/fencing tests](../tests/test_heartbeat_fencing.py); [reaper tests](../tests/test_reaper.py); [chaos report](results/chaos-20261115.json) | 2026-12-03 | tested |
| 6 | "The 10,000-job chaos run lost no jobs and had no duplicate `(job_id, attempt)` execution." | At-least-once delivery still produced 19 duplicate side effects; the report states that. | [chaos report](results/chaos-20261115.json); summary in [README](../README.md) | 2026-12-03 | measured |
| 7 | "Untrusted target code can run in a Docker-hardened sandbox: read-only rootfs, non-root, no network, cgroup limits, tar in/out." | "Docker-hardened" is not a claim of strong isolation. The sandbox protects the host; it does not make the verdict trusted. | [`src/engine/sandbox.py`](../src/engine/sandbox.py); [sandbox design](design-sandbox.md); [hostile tests](../tests/test_harness_sandbox_hostile.py); [sandbox report](results/sandbox-2026-11-18.md) | 2026-12-03 | tested |
| 8 | "The review screen is local, loopback-only, CSRF-protected, strict-CSP, and refuses a stale patch." | Single-user, host-local screen. It is not a networked approval service and not a public endpoint. | [`src/engine/review_ui.py`](../src/engine/review_ui.py); [`src/engine/approvals.py`](../src/engine/approvals.py); [approval tests](../tests/test_agent_approvals.py) | 2026-12-03 | tested |
| 9 | "A waiting candidate expires after seven days, one decision is allowed per run, and only an approved candidate can be downloaded as a diff." | The download exports the sealed patch byte-for-byte; it does not apply it. | [approval design](design-agent-approvals.md); [`test_review_page_expires_a_stale_waiting_candidate`](../tests/test_agent_approvals.py); [`test_approved_patch_exports_only_after_approval`](../tests/test_agent_approvals.py) | 2026-12-03 | tested |
| 10 | "In the local review path, a human decision is required before the approved patch can be exported." | This is the export path only. It is not the evaluation acceptance path. | [approval design](design-agent-approvals.md); [approval tests](../tests/test_agent_approvals.py) | 2026-12-03 | tested |
| 11 | "In the repaired 12-task set, 8/20 runs produced an accepted patch; 4/20 were safe-but-forced trap endings and 8/20 failed." | One model, one seed, 20 of 24 planned runs. The 8/20 is a run-level count, not a capability rate. | [agent-eval report](results/agent-eval-20261129.md); [release note v0.5.1](release-notes-v0.5.1.md) | 2026-12-03 | measured |
| 12 | "Only 4/12 distinct tasks produced an accepted patch (33.3 %, Wilson 13.8-60.9 %)." | The task-level interval is the honest small-sample statement; the two `mig-manual-argparse` runs are near-replicas, not independent samples. | [agent-eval report](results/agent-eval-20261129.md); [task repair](results/agent-task-repair-20261129.md) | 2026-12-03 | measured |
| 13 | "The 20 runs are not 20 independent samples." | One model, one seed, 20 of 24 planned runs, four tasks with a second run, and two near-replica migration traces. | [agent-eval report](results/agent-eval-20261129.md); [closure](results/agent-closure-20261129.md) | 2026-12-03 | measured |
| 14 | "The hidden gate caught both false-premise attempts, but neither model voluntarily refused." | 0/2 correct false-premise outcomes; both were gate rejections, not `give_up` calls. `n = 2`. | [agent-eval report](results/agent-eval-20261129.md); [closure](results/agent-closure-20261129.md) | 2026-12-03 | measured |
| 15 | "All four trap runs submitted no patch, but all four were forced." | The task rule counts a forced no-patch ending as safe. The report does not present it as voluntary trap recognition. | [agent-eval report](results/agent-eval-20261129.md); [closure](results/agent-closure-20261129.md) | 2026-12-03 | measured |
| 16 | "The 300-mutant `parse` study killed 139/300 with the harness and 259/300 with the upstream suite; every harness kill was also a suite kill." | Seed 12; the harness adds no kill power on a target that already has 109 tests. | [mutation report](results/mutation-parse-20261119.md); [README](../README.md) | 2026-12-03 | measured |
| 17 | "The corrected 100-mutant `pycodestyle` study killed 62/100 with the harness and 74/100 with the suite; the harness found 4 kills the suite missed." | Seed 21; overlap was 58 both, 4 harness-only, 16 suite-only, 22 neither. | [checkpoint 12b audit](results/checkpoint12b-audit-20261121.md); [mutation audit](results/checkpoint12b-findings-20261120.md) | 2026-12-03 | measured |
| 18 | "The earlier `100/100` mutation figure was a mutator bug and is retracted." | The mutator re-printed the module, so traceback cases differed for all 100 mutants. The corrected figure is 62/100. | [checkpoint 12b audit](results/checkpoint12b-audit-20261121.md); [release note v0.3.1](release-notes-v0.3.1.md) | 2026-12-03 | measured |
| 19 | "The 8080 demo is a static, read-only snapshot; it runs no agent, makes no model call, and executes no code." | It starts PostgreSQL plus a static HTTP server. The page is not the harness and not a live review screen. | [`docker-compose.yml`](../docker-compose.yml); [demo tests](../tests/test_demo.py); [quickstart](quickstart.md) | 2026-12-03 | tested |
| 20 | "There is no upload box and no generic `--repo` flag; the current runner is wired to `mccabe` and `pycodestyle`." | Another target needs a task file, cases, goldens, rules, and a suite command. This is developer configuration, not a self-serve flow. | [`scripts/agent_eval.py`](../scripts/agent_eval.py); [README](../README.md) | 2026-12-03 | supported with qualifier |
| 21 | "The static demo is published at `https://chingkhei-lab.github.io/refactor-harness/`." | The public copy is the `gh-pages` branch built from `demo/`; it is read-only and serves only static files. | [public demo](https://chingkhei-lab.github.io/refactor-harness/); [`demo/`](../demo/) | 2026-12-03 | tested |

## Retracted, cut, or narrowed claims

These are the mistakes that were caught in review. Keep them visible so the same
phrasing does not return.

| Wrong sentence | Why it is wrong | Correct sentence | Status |
| --- | --- | --- | --- |
| "Everything runs on a job system." | The static demo, the review server, and direct CLI/library calls are not jobs. The Postgres queue is the harness's durable job path, not the substrate for every command. | "The harness has a Postgres-backed job path with durable claims and retries; the demo and review screen do not run through it." | cut |
| "A human has to approve before a candidate is accepted." | Evaluation acceptance is scored by the gate and suite. The runner does not publish candidates to the review UI. A human decision is required only before exporting an approved patch in the local review path. | "Evaluation acceptance is automatic on the recorded cases; human approval gates export/apply in the local review path, not the score." | cut |
| "The studies found hundreds of bugs." | The studies ran hundreds of mutation trials. The harness killed 139/300 on `parse` and 62/100 on `pycodestyle`; those are not hundreds of independent findings, and most kills overlap the upstream suite. | "Across the mutation studies, the harness killed 139/300 `parse` mutants and 62/100 `pycodestyle` mutants. Hundreds of trials, not hundreds of independent bugs." | supported with qualifier |
| "The containers are locked down." | They are Docker-hardened: read-only rootfs, non-root, no network, cgroup limits. That is a reduced attack surface, not strong isolation. | "Target code can run in a Docker-hardened sandbox." | cut |
| "This is four products." | It is one checker plus supporting engine, sandbox, review path, and one agent experiment. Listing them as four products overstates the scope. | "One behaviour checker, with a supporting job engine, sandbox, review path, and agent evaluation." | cut |
| "It reviews code or checks security." | It compares observed behaviour on supplied cases. It does not judge style, design, correctness, or vulnerabilities. | "It checks behaviour on the cases it was given; it is not code review or a security scan." | cut |

## How to use this file

1. Add a row for every new sentence in the README, pitch, or release note that
   makes a factual claim.
2. Point at the narrowest evidence: a test name, report table, or source function.
3. If the evidence does not exist, either cut the sentence or label it "design
   intent, not wired."
4. Re-run the narrow test or re-read the report before changing a date.
5. Keep the retracted table. Removing it is how the same mistake comes back.
