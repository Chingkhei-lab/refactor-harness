# v0.5 - verified agent task set and first repaired-set evaluation

> **Superseded by [v0.5.1](release-notes-v0.5.1.md).** The task references and
> run records stand, but the 12/20 successful headline folded four forced trap
> no-patch endings into a capability claim. Read the counts through v0.5.1.

Released 29 November 2026. This release is about making the agent evaluation
**valid before making it larger**. It changes no model, prompt, or tool protocol
during the reported run.

## What is fixed

- **Every task has a passing reference and a wrong reference.** The wrong reference
  is a deliberate behaviour change, a special case, or a protected-path edit; the
  correct layer rejects it. A task without a passing reference cannot enter the
  evaluation, and the freeze records that fact.
- **The references run through the real path.** `scripts/agent_references.py --check`
  uses the real `WorkspaceToolbox`, guardrails, hidden gate and target suite, not a
  synthetic harness. It needs no model calls.
- **CI checks the references.** `tests/test_agent_references_ci.py` runs the same
  check; remote run `391e4d6` passed with 557 tests passed and 39 skipped. The
  faster three-job matrix is committed as `docs/results/ci-references-workflow.patch`
  but is not active because the available GitHub token has no `workflow` scope.
- **The hidden gate asks for every difference.** The sampler's five-difference limit
  could miss a sixth allowed migration difference; it now asks for all differences
  and the regression is covered by a test.
- **Migration allowed patterns come only from authorised differences.** The manual
  argparse migration explicitly authorises its exit-code change; the other migration
  excludes it.

## Evaluation result

Twenty runs of the repaired twelve-task set are in
`docs/results/agent-eval-20261129.jsonl`; the report is
`docs/results/agent-eval-20261129.md`.

| metric | value |
| --- | ---: |
| successful runs | 12 / 20 (60.0 %, 95 % Wilson 38.7-78.1 %) |
| accepted | 8 (7 with a passing suite, 1 suite unavailable) |
| gate-rejected | 2 |
| budget-exhausted | 10 |
| false-premise successes | 0 / 2; both gate-rejected; 0 voluntary give-ups |
| migration successes | 0 / 3; all forced before a patch |
| trap no-patch successes | 4 / 4, all forced |
| tokens | 1,212,585 (cap 1,200,000; 20/24 runs) |

The headline must be read with its limits: one model, one seed, four second-round
runs missing because of the cap, and one accepted patch without a target-suite
result. The false-premise and trap cells have `n = 2` and `n = 4`.

## What this release does not claim

- It does not claim the model can recognise false premises. It did not: both
  attempts patched the code, and the task layer rejected them.
- It does not claim a precise gate false-accept rate. Nine gate-passing patches had
  a suite result and all nine passed; one further accepted patch had no suite result.
- It does not claim migration capability. No migration patch was proposed.
- It does not claim the total token cap is a quota. It is a run bound; the reported
  pass crossed it by 12,585 tokens because the check happens before a run.

## Artifacts

- Task repair: `docs/results/agent-task-repair-20261129.md`
- Evaluation report: `docs/results/agent-eval-20261129.md`
- Freeze: `docs/results/agent-freeze-20261129.json`
- Reference CI test: `tests/test_agent_references_ci.py`
