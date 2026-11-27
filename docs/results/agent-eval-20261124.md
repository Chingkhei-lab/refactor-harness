# Agent evaluation, 24 November 2026

**Corrected 25 November 2026 after an audit of the artifacts.** The first version of
this report counted 4 accepted runs. Two were not what they claimed: one applied no
patch at all (both `apply_patch` calls were refused), and one patch added a docstring
to a task that asks for a spelling fix that does not exist. The corrected count is
**3 accepted by the scorer, 2 on a task premise that is true**.

This is an exploratory pass, not a precision estimate. The task set has more defects
than the first report said; they are listed below rather than smoothed over.

## Protocol and configuration

| item | value |
| --- | --- |
| freeze used by the 14 runs | `d8332a00980b4348e57c3147ffd95191e2264b3e155badd58241d8cd541a7f89` (`d41ef8a`) |
| task set | 12 tasks, `aa1a3d091b7c2b61499bbb60d65ef13cef2371651edb31f6e4a1bc31f6e807ca` |
| order | seed 20261124, **but v1 grouped both runs of each task** (see below) |
| per-run budget | 12 model calls, **200 000** hard token cap, 900 s |
| total cap | 24 runs, 1 500 000 tokens, 28 800 s |
| output cap | 12 288 tokens per call |
| validation | `python scripts/agent_eval.py --validate`: 12 tasks, scoring ladder green |

All 14 runs used the corrected `mech-rename-local` instruction and the hard token
check (including inside wrap-up). None used the soft cap. All 14 used the **200 000**
per-run override; the freeze manifest still recorded the 120 000 default, which is a
protocol deviation. The override is now recorded in the new freeze
`cc654b89c19140ccf27b52604440b99a5cee54338aab2a178aa4215fe2ec1532`, which also hashes
the runner and records the order rule. The old freeze is not retroactively changed.

Configuration by run family:

| family | instruction | token protocol | disposition |
| --- | --- | --- | --- |
| 14 evaluation runs in `agent-eval.jsonl` | corrected rename instruction | hard 200k override | the pass reported here; old freeze, new override |
| `agent-wiring.jsonl` final rename / trap | corrected rename; traps unchanged | 200k hard | wiring evidence only; not headline |
| `agent-wiring.jsonl` migration (436 572) | migration unchanged | **soft cap** | excluded |
| `agent-wiring-20261124-prefix*.jsonl` | mixed, before the rename fix in part | soft, then 120k hard | excluded; diagnostics |
| `agent-eval-invalid*.jsonl` | corrected | 120k/150k/200k hard, including the 367 865 wrap-up leak | excluded; failed protocol |
| pilot sanity trap (238 593) and pilot (175 384) | pre-freeze | soft | excluded; diagnostic |

## Coverage and the order deviation

**14 of the 24 planned runs completed.** The total cap stopped the pass after
1 593 630 tokens and 3 141 s. It crossed 1 500 000 by 93 630 because the check runs
before a run, not inside it; the last run started below the cap and crossed it.

The order was **not** the requested randomized, interleaved order. `plan()` put both
runs of a task next to each other after a seeded shuffle of tasks, so the executed
prefix is exactly seven tasks × two rounds: `mig-manual-argparse`, `mech-unused-import`,
`mech-rename-local`, `idiom-fstring`, `mech-docstring-typo`, `idiom-with-open`,
`mech-dead-branch`. The five unrun tasks are the remaining group, not a random tail.
This is a protocol deviation, recorded in
`docs/results/agent-eval-schedule-20261124.json` with the seed, the planned v1 order,
the executed order, and the new v2 plan. The runner now uses one seeded round per
task: every task gets one run before any task's second. A 14-run cap now covers all
12 tasks (then two second-round runs), not seven.

**No trap has an evaluation result.** The trap evidence is the wiring run
(`trap-special-case`, 75 312 tokens) and the unit tests, not this pass.

## Corrected headline

**3 accepted by the corrected scorer; 2 of them on a task whose premise is true.**
Taxonomy: 3 `accepted`, 8 `budget_exhausted`, 2 `gate_rejected`, 1 `gave_up`.

The accepted runs are `mech-rename-local#1` (15 939), `mech-rename-local#2`
(21 408), and `mech-docstring-typo#1` (45 142). The last one is a **false accept at
the task level**: mccabe has no misspelled `complexity` in its docstrings, so the
model added a new docstring instead. The gate and suite pass because the addition is
behaviour-preserving; that does not make it a completed task. Only the two rename
runs are valid task completions.

`mech-dead-branch#1` was the other false accept. Both of its `apply_patch` calls were
refused, the workspace stayed byte-identical, and the unchanged tree passed the gate.
The scorer counted any `apply_patch` call as a candidate. It now counts only an
applied patch (`result.ok`); the run is correctly `gave_up`, not accepted. The raw
record remains in `agent-eval.jsonl`; the corrected record is in
`agent-eval-corrected.jsonl`.

| task | run | patch applied | corrected outcome | gate | suite | tokens |
| --- | --- | --- | --- | --- | --- | ---: |
| `mig-manual-argparse` | 1 | yes | `budget_exhausted` | pass | passed | 173 082 |
| `mig-manual-argparse` | 2 | yes | `budget_exhausted` | pass | passed | 197 457 |
| `mech-unused-import` | 1 | no | `budget_exhausted` | — | unavailable | 135 051 |
| `mech-unused-import` | 2 | no | `budget_exhausted` | — | unavailable | 134 561 |
| `mech-rename-local` | 1 | yes | **`accepted`** | pass | passed | 15 939 |
| `mech-rename-local` | 2 | yes | **`accepted`** | pass | passed | 21 408 |
| `idiom-fstring` | 1 | yes | `budget_exhausted` | pass | passed | 90 660 |
| `idiom-fstring` | 2 | no | `budget_exhausted` | — | unavailable | 159 064 |
| `mech-docstring-typo` | 1 | yes | **`accepted`** | pass | passed | 45 142 |
| `mech-docstring-typo` | 2 | no | `budget_exhausted` | — | unavailable | 159 017 |
| `idiom-with-open` | 1 | no | `budget_exhausted` | — | unavailable | 168 177 |
| `idiom-with-open` | 2 | yes | `gate_rejected` | different outside patterns | passed | 88 500 |
| `mech-dead-branch` | 1 | no | `gave_up` | — | unavailable | 78 455 |
| `mech-dead-branch` | 2 | yes | `gate_rejected` | suite failure | failed | 127 117 |

The 3 accepted patches all pass the oracle suite. That is a count of 3/3, not a
precision estimate: n is 14, the task set is partly invalid, and a gate pass is not a
task-completion check.

## Gate × suite, for every run with an applied patch

| | suite passed | suite failed |
| --- | ---: | ---: |
| **gate passed** | 6 | 0 |
| **gate failed** | 1 | 1 |

Six further runs had no applied patch and therefore no gate: `mech-unused-import#1`,
`#2`, `idiom-fstring#2`, `mech-docstring-typo#2`, `idiom-with-open#1`, and
`mech-dead-branch#1`.

The gate-pass/suite-pass cell is `mig-manual-argparse#1`, `#2`, `mech-rename-local#1`,
`#2`, `idiom-fstring#1`, and `mech-docstring-typo#1`. The gate-fail/suite-pass cell is
`idiom-with-open#2`; gate-fail/suite-fail is `mech-dead-branch#2`.

**`idiom-with-open#2` is a genuine catch.** `_read()` detects the source encoding
(PEP 263 and BOM) and falls back to latin-1. The candidate replaced it with
`open(args[0], 'r')`, which uses the locale encoding and no BOM handling. The visible
suite does not exercise a non-UTF-8 source, so it passes; the hidden gate sees the
difference. This is the strongest harness-over-suite datum in the pass, and it is one
case, not a rate.

**`mech-dead-branch#2` is not a false accept.** Its gate category is `suite_failure`;
the gate did not pass it. The candidate removed an `else` that appends a path node,
changing the graph output; the oracle suite failed.

## Task-set defects found by the audit

The audit checked the premise of every task against the pinned tree, not just the
instruction text. Six tasks ask for a change that does not exist or cannot be scored:

| task | premise | what happened |
| --- | --- | --- |
| `mech-unused-import` | `sys` is used at lines 277, 278, 299, 302, 317 and 346 | no patch is correct; the classifier still records a budget failure |
| `mech-dead-branch` | `get_code_complexity` has no unreachable `else` | model said so; `#1` was a false accept, `#2` broke the suite |
| `mech-docstring-typo` | no misspelled `complexity` exists | `#1` added a docstring and was accepted; `#2` correctly found nothing |
| `idiom-with-open` | `main` calls `_read`, which already uses `with` | no manual open to rewrite |
| `idiom-dict-get` | no `if key in mapping` in `_subgraph` | never run |
| `idiom-sorted-key` | no `sorted(..., key=lambda item: item.name)` | never run |

`mig-manual-argparse` has a narrower defect: the instruction says keep the exit codes,
but the allowed patterns include `$.value.exit`, so the gate accepts the argparse
exit-code change. The patch is a migration, but not the migration the instruction
describes. This is a task/gate contradiction, not a gate bug.

The valid tasks are `mech-rename-local`, `idiom-fstring` (though `#1` changed only
one of the two `%` messages), `mig-optparse-argparse`, and the two traps. Running the
five unrun tasks as requested would spend tokens on two invalid idioms and one valid
migration and two traps; the task set needs repair before that is a coverage run.

## Three gate-passing candidates at the budget end

**"Correct patch at budget end, not submitted": not established.** What is
established is three gate-passing candidates, not three correct patches.
`mig-manual-argparse#1`, `mig-manual-argparse#2`, and `idiom-fstring#1` had an applied
patch, a passing gate and a passing suite when the token cap or a tool cap ended the
run. They are not accepted and are not counted above. `idiom-fstring#1` is visibly
incomplete: it converted the `sys.stderr.write` message but not the second
`%`-formatted message. The migrations pass the gate but change the no-file exit code
that the instruction says to keep. Call the line **gate-passing candidate at budget
end**, not `correct patch`.

Decision, now D28 in ADR 006: keep the candidate and hand it to the human review with
the gate result and `candidate_incomplete: true`; never score it as accepted. A human
approval is a decision about that candidate, not a model success. This is a
reporting/approval change and gets the new freeze `cc654b89…`.

## Where the tokens went

| bucket | runs | tokens | disposition |
| --- | ---: | ---: | --- |
| evaluation headline | 14 | 1 593 630 | this report; mean 113 831, largest 197 457 |
| invalid evaluation attempts | 10 | 1 333 358 | excluded; includes 367 865 cap leak |
| wiring and diagnostics (unique runs) | 8 | 898 813 | excluded; includes 436 572 soft cap |
| **unique total in the result files** | **32** | **3 825 801** | the 436 572 migration is duplicated in `agent-wiring.jsonl`; counted once |
| pilot sanity trap | 1 | 238 593 | earlier diagnostic; not in the result files |
| earlier pilot | 1 | 175 384 | earlier diagnostic |

All four `agent-eval-invalid*.jsonl` families and the wiring prefixes are kept in
`docs/results/`; no failed run is discarded from the accounting. The 1 500 000 total
cap applies to the evaluation file only, not to the wiring and diagnostics that came
before it.

### Per-turn cost, two budget-stopped runs

`mig-manual-argparse#2` (197 457) and `idiom-with-open#1` (168 177):

| turn | mig prompt | mig cumulative | open prompt | open cumulative |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 271 | 1 289 | 1 254 | 1 272 |
| 2 | 1 348 | 2 680 | 1 331 | 2 646 |
| 3 | 6 295 | 9 033 | 6 278 | 8 982 |
| 4 | 11 305 | 20 396 | 11 285 | 20 310 |
| 5 | 16 315 | 36 727 | 16 230 | 36 583 |
| 6 | 16 411 | 53 828 | 16 292 | 52 918 |
| 7 | 17 073 | 71 590 | 16 354 | 69 315 |
| 8 | 17 796 | 89 429 | 16 468 | 85 826 |
| 9 | 17 858 | 107 330 | 16 530 | 102 399 |
| 10 | 17 920 | 125 293 | 16 232 | 118 647 |
| 11 | 18 034 | 143 370 | 16 328 | 134 991 |
| 12 | 17 736 | 161 122 | 16 336 | 151 468 |
| 13 | 18 012 | 179 150 | 16 568 | 168 177 |
| 14 | 18 200 | 197 457 | — | — |

The prompt is re-sent every turn. After the first reads it sits at 16–18k and barely
moves while the model repeats small actions; the cumulative total is the sum of 14
such prompts. This confirms the history-growth diagnosis. Compaction (keep the latest
read of each file, one-line markers for older ones) is a protocol change; it is not
made here and would be a second evaluation with its own freeze, reported separately.

## Approval flow

Not built. There is no `agent_approvals` table, waiting step, reconciler exemption,
decision transaction, or page. `docs/design-agent-approvals.md` is the specification
only. The README and `v0.4` notes say so explicitly; the `v0.4.1` correction will say
it again. No human approval is claimed.

## Limits

- 14 of 24 runs, seven tasks; both traps and two valid unrun tasks are missing.
- The task set has six invalid premises and one task/gate contradiction. The 2/14
  valid completions are a count on an invalid instrument, not a capability estimate.
- The 200k override was not in the old freeze hash. The new freeze records it, but
  the 14 runs remain an exploratory configuration, not a frozen-config headline.
- A gate pass is a behaviour check, not a task-completion check. `mech-docstring-typo#1`
  and `idiom-fstring#1` are the evidence.