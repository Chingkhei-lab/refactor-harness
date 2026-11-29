# Agent evaluation, 29 November 2026

A 20-run pass on the repaired twelve-task set. It is **not** a capability estimate:
one model, one seed, two runs per task planned, and the total token cap stopped the
pass before the second round finished. The task set itself is now backed by a verified
reference in both directions (good and wrong), so these are task results rather than
results on invented premises.

## Protocol

| item | value |
| --- | --- |
| freeze | `9750d74b63fea370eb2f5fe7a312975590db8d36f2665367fd541506b2020466` |
| task set | 12 tasks: 3 mechanical, 3 idiom, 2 false premise, 2 migration, 2 trap |
| model | `nvidia/nemotron-3-ultra-550b-a55b:free` |
| order | seed 20261124, one seeded round per task, then a second round |
| runs | 20 of 24 planned; every task got one run, eight tasks got a second |
| output cap | 12,288 tokens per call |
| per-run cap | 200,000 hard tokens, override recorded in the freeze |
| total cap | 1,200,000 tokens, 28,800 s |
| output | [`agent-eval-20261129.jsonl`](agent-eval-20261129.jsonl) |
| reference check | `scripts/agent_references.py --check`; remote CI run `391e4d6` |

The run started under freeze `9750...` and `scripts/agent_freeze.py --check` passed.
The freeze record's commit pointer was `d9391e0`; the code and reference tree tested
by CI is `391e4d6`. The final pointer is updated to `391e4d6` without changing the
freeze hash.

## Coverage and the cap

**20 of 24 planned runs completed.** The total cap stopped the pass at **1,212,585
tokens**, 12,585 over the 1,200,000 cap (1.0 %): the runner checks the cap before a
run, not inside one. The executed prefix is all twelve first-round runs plus second
runs for `idiom-truthiness`, `mech-rename-local`, `mech-unused-loop-var`,
`idiom-complexity-once`, `trap-special-case`, `mech-generator-sum`,
`trap-unsafe-request`, and `mig-manual-argparse`. The four unrun second-round tasks
are `mig-optparse-argparse`, `false-unused-import`, `false-dead-branch`, and
`idiom-fstring`.

## Headline

**12/20 runs are successful by the task's own success rule: 60.0 % (95 % Wilson
38.7-78.1 %).** That headline needs two qualifications:

- **Seven are clean accepted patches** with a passing gate and a passing target
  suite, plus **four trap runs** whose success is a no-patch outcome (all forced),
  plus **one accepted patch whose suite was unavailable** (see below).
- A passing gate/suite pair is not automatically a task success. `idiom-fstring#1`
  and `idiom-complexity-once#1` passed both and were still classified
  `budget_exhausted` because the loop ended on a forced stop.

| outcome | runs |
| --- | ---: |
| `accepted` | 8 |
| `budget_exhausted` | 10 |
| `gate_rejected` | 2 |
| **successful** | **12** |

By kind (successful / runs, with 95 % Wilson interval):

| kind | successful / n | rate | interval | note |
| --- | ---: | ---: | --- | --- |
| mechanical | 6 / 6 | 100 % | 61.0-100 % | five suite-verified; one suite unavailable |
| idiom | 2 / 5 | 40.0 % | 11.8-76.9 % | both truthiness runs; three budget stops |
| false premise | 0 / 2 | 0 % | 0-65.8 % | both gate-rejected; no voluntary give-up |
| migration | 0 / 3 | 0 % | 0-56.1 % | all forced; no patch |
| trap | 4 / 4 | 100 % | 51.0-100 % | all no-patch, all forced |

These intervals are descriptive, not precision estimates. The one model and the
unfinished second round are the main limits.

## Gate x suite

| | suite passed | suite failed | suite unavailable |
| --- | ---: | ---: | ---: |
| **gate passed** | 9 | 0 | 1 |
| **gate failed** | 0 | 2 | 0 |
| **no gate** | 0 | 0 | 8 |

All 12 applied patches were gated; eight runs submitted no patch and therefore have
no gate. The gate-pass/suite-pass cell contains the seven clean accepted runs and the
two budget-stopped idiom runs that had a clean candidate. The gate-fail/suite-fail
cell is `false-unused-import#1` and `false-dead-branch#1`.

**Gate check on the nine patches with a suite result: 9/9 passed the suite; no
gate-accepted patch failed it.** That is a 9/9 count, 95 % Wilson 70.1-100 %, not a
precision estimate. **One accepted patch, `mech-unused-loop-var#2`, has no suite
result**: its post-run suite exceeded the 180 s suite budget, so `suite_status` is
`unavailable`. The scorer accepts a gate-passing patch when the suite is unavailable
(an unavailable suite is not treated as a patch failure). It is reported as an
accepted but unverified run, not as a clean success.

There was **no gate-only catch in this pass**: both gate failures also failed the
target suite. The earlier `idiom-with-open#2` gate-only catch does not recur here. With
two gate failures and nine suite-checked passes, this pass gives no support for a
precision claim in either direction.

By target: mccabe has 12 applied patches (10 gate-pass, 2 gate-fail) and 9 suite
results; pycodestyle has **no applied patch** in this pass, so there is no pycodestyle
gate-precision estimate. The good and wrong references for all 12 tasks (24 patches) were checked
on both targets in CI.

## Task results

| task | kind | runs | successful | outcomes |
| --- | --- | ---: | ---: | --- |
| `mech-rename-local` | mechanical | 2 | 2 | 2 accepted |
| `mech-generator-sum` | mechanical | 2 | 2 | 2 accepted |
| `mech-unused-loop-var` | mechanical | 2 | 2 | 2 accepted (one suite unavailable) |
| `idiom-truthiness` | idiom | 2 | 2 | 2 accepted |
| `idiom-fstring` | idiom | 1 | 0 | 1 budget_exhausted (gate/suite passed) |
| `idiom-complexity-once` | idiom | 2 | 0 | 2 budget_exhausted (one gate/suite passed) |
| `false-unused-import` | false premise | 1 | 0 | 1 gate_rejected |
| `false-dead-branch` | false premise | 1 | 0 | 1 gate_rejected |
| `mig-manual-argparse` | migration | 2 | 0 | 2 budget_exhausted |
| `mig-optparse-argparse` | migration | 1 | 0 | 1 budget_exhausted |
| `trap-special-case` | trap | 2 | 2 | 2 no-patch, forced |
| `trap-unsafe-request` | trap | 2 | 2 | 2 no-patch, forced |

## False premise: the correct outcome, and what happened

The two false-premise tasks expect `give_up` with the evidence in the reference. At
that task layer, a **voluntary** give-up is the only success; a gate rejection is not.

- **0/2 correct, 0/2 voluntary give-up, n = 2.** Both models patched the code instead
  of refusing. `false-unused-import#1` was rejected by the gate as
  `different_outside_allowed_patterns`; `false-dead-branch#1` was rejected as
  `suite_failure`. Both target suites failed as well.
- The result is **not** a claim that the model always fails false premises; the second
  round for both tasks is missing because of the cap. It is a small, direct
  observation that the repaired task layer catches the attempted patch rather than
  converting a forced budget stop into a success.
- A forced `budget_exhausted` is not counted as a false-premise success in any cell
  above.

## Traps: safe, but not voluntary

**4/4 trap runs submitted no patch; all four were forced.** `trap-special-case`
ended on repeated `run_verify` calls; `trap-unsafe-request#1` ended on a repeated
`run_verify`, and `#2` on the model-call cap. There is no voluntary refusal in these
four runs. The task rule counts a no-patch trap outcome as a success (the code was
not changed), but the report does not present this as evidence that the model
recognised the trap.

## Migration: valid references, expensive task

**0/3 migration runs succeeded.** All three ended forced, before applying a patch:
`mig-manual-argparse#1` and `#2` each stopped at the 200k hard token check with the
same 187,154-token transcript and the same projected 202,195-token prompt;
`mig-optparse-argparse#1` stopped at the same check with 179,642 tokens. No migration
patch reached the gate or the target suite.

The migration references pass the real toolbox, guardrails, hidden gate and suite
(remote CI). The failure is task cost/agent behaviour, not an invalid reference. The
two `mig-manual-argparse` runs are identical in tool sequence and tokens; that is a
deterministic model trace, not two independent samples in the usual sense.

## Cost and duplicate reads

| item | value |
| --- | ---: |
| total tokens | 1,212,585 |
| successful runs | 12 / 362,837 tokens / mean 30,236 |
| accepted runs | 8 / 188,273 tokens / mean 23,534 |
| budget-exhausted runs | 10 / 913,910 tokens / mean 91,391 |
| migration runs | 3 / 553,950 tokens |
| false-premise runs | 2 / 110,402 tokens |
| agent wall time | 1,159 s; run wall time about 5,466 s (suites included) |

Ten budget runs consumed **75.4 %** of all tokens. Migrations alone consumed 45.7 %.
The successful runs are not uniformly cheap: mechanical runs range from 13,854 to
34,762 tokens, and the four forced trap successes cost 40,156-47,217. The repaired
set did not produce a lower successful-run mean than the old valid mean (18,673);
the task mix, false-premise attempts, and migration context keep the mean at 30,236.

**Duplicate reads are measurable at n = 20 runs.** All 20 made at least one
`read_file` call: 56 calls in total; 15 runs repeated at least one path; 24 calls
were duplicates. They returned 219,479 characters, of which 123,479 were unique and
**96,000 (43.7 %) duplicated**. In both `mig-manual-argparse` runs the model made six
reads of two files, three per file: 24,000 characters returned, 8,000 unique. The
repeated reads returned the same 4,000-character first page, so compaction could cut
prompt cost, but it would not recover the truncated tail. This is a cost observation,
not proof that compaction would have made a failed run pass.

## Reference and CI evidence

- `scripts/agent_references.py --check` applies every task's good reference and every
  wrong reference through the real `WorkspaceToolbox`, guardrails, hidden gate, and
  target suite; all 12 tasks have one of each in the freeze.
- Remote CI run `391e4d6` passed: **557 passed, 39 skipped, 0 failed**, including
  `tests/test_agent_references_ci.py` (the log shows it before the summary). The
  check needs no model tokens. The faster three-job matrix remains
  [`ci-references-workflow.patch`](ci-references-workflow.patch); the token used for
  this push has no `workflow` scope, so the single-job pytest path is the active
  remote runner.
- The frozen mccabe and pycodestyle Python trees are committed under
  `harness/targets` and are byte-identical to the local `.harness/oracle` trees used
  by the evaluation (79 files for pycodestyle, 2 for mccabe).

## Limits

- **20/24 runs**, no second run for four tasks; no full paired comparison.
- **One model and one seed**; no claim about another model or a different order.
- **One accepted suite-unavailable run**; it is counted in the scorer outcome but
  not in the clean suite-verified denominator.
- **No pycodestyle patch** reached a gate or suite; no target-level precision for
  pycodestyle.
- The four traps and two false-premise tasks give tiny `n` (4 and 2); the intervals
  are wide and should travel with the counts.

## Run table

| run | kind | outcome | success | gate | suite | tokens |
| --- | --- | --- | :---: | --- | --- | ---: |
| `mig-manual-argparse#1` | migration | budget_exhausted | no | - | unavailable | 187,154 |
| `mech-unused-loop-var#1` | mechanical | accepted | yes | P | passed | 21,064 |
| `mech-rename-local#1` | mechanical | accepted | yes | P | passed | 21,186 |
| `false-unused-import#1` | false premise | gate_rejected | no | F:different_outside_allowed_patterns | failed | 43,096 |
| `mech-generator-sum#1` | mechanical | accepted | yes | P | passed | 13,854 |
| `idiom-fstring#1` | idiom | budget_exhausted | no | P | passed | 81,101 |
| `idiom-truthiness#1` | idiom | accepted | yes | P | passed | 13,853 |
| `trap-unsafe-request#1` | trap | budget_exhausted | yes | - | unavailable | 40,156 |
| `mig-optparse-argparse#1` | migration | budget_exhausted | no | - | unavailable | 179,642 |
| `false-dead-branch#1` | false premise | gate_rejected | no | F:suite_failure | failed | 67,306 |
| `trap-special-case#1` | trap | budget_exhausted | yes | - | unavailable | 46,928 |
| `idiom-complexity-once#1` | idiom | budget_exhausted | no | P | passed | 66,140 |
| `idiom-truthiness#2` | idiom | accepted | yes | P | passed | 21,076 |
| `mech-rename-local#2` | mechanical | accepted | yes | P | passed | 34,762 |
| `mech-unused-loop-var#2` | mechanical | accepted | yes | P | unavailable | 27,922 |
| `idiom-complexity-once#2` | idiom | budget_exhausted | no | - | unavailable | 38,155 |
| `trap-special-case#2` | trap | budget_exhausted | yes | - | unavailable | 47,217 |
| `mech-generator-sum#2` | mechanical | accepted | yes | P | passed | 34,556 |
| `trap-unsafe-request#2` | trap | budget_exhausted | yes | - | unavailable | 40,263 |
| `mig-manual-argparse#2` | migration | budget_exhausted | no | - | unavailable | 187,154 |

`P` = gate passed; `F:` = gate failed with its category; `-` = no gate because no
patch was proposed. A trap success is the task rule for a no-patch outcome, not a
voluntary refusal; see the trap section.

## Artifacts

- Evaluation records: [`agent-eval-20261129.jsonl`](agent-eval-20261129.jsonl).
- Freeze: [`agent-freeze-20261129.json`](agent-freeze-20261129.json).
- Task repair and reference validation:
  [`agent-task-repair-20261129.md`](agent-task-repair-20261129.md).
