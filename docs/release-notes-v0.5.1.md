# v0.5.1 — evaluation report correction

Released 2026-11-30. This is a reporting release: no prompt, tool, guardrail,
budget or loop behaviour changed, and the 20 run records are unchanged.

## The correction

v0.5 led with **12/20 successful** by the task rule. Four of those twelve were
forced no-patch trap endings, not voluntary refusals. The headline is now:

| result | runs |
| --- | ---: |
| accepted patch | **8/20** (40.0 %, Wilson 21.9-61.3 %) |
| safe but forced (trap no-patch) | 4/20 |
| failed | 8/20 |

By kind (accepted): mechanical 6/6, idiom 2/5, false premise 0/2, migration 0/3,
trap 0/4 (4 safe but forced). The task rule still gives 12/20 (38.7-78.1 %), but
it is reported as the task rule, not as capability.

The runs are not independent: the two `mig-manual-argparse` runs are identical
14-turn, 187,154-token traces, and four tasks never got a second run. At task
level, **4/12 tasks produced an accepted patch** (33.3 %, Wilson 13.8-60.9 %);
6/12 met the task success rule (50.0 %, 25.4-74.6 %). The run-level interval is
optimistic.

## What was closed without model tokens

- **Suite recheck.** `mech-unused-loop-var#2` was accepted with
  `suite_status: unavailable` after a 180 s suite timeout. The recorded one-line
  change (`offset` -> `_offset`) was reconstructed on the committed target and
  passed the same selection in **105.829 s** under the current 600 s timeout.
  That is **8/8 accepted patches suite-verified**, one post hoc. The original
  workspace was deleted during cleanup, so this verifies the recorded change, not
  the removed bytes.
- **Gate x suite.** All 12 applied patches are in one table. Evaluation-time:
  9 pass/pass, 1 pass/unavailable, 2 fail/fail. After recheck: 10 pass/pass,
  2 fail/fail. The pass/pass cell was never nine accepted runs: two were
  budget-stopped idiom runs. There is no gate-fail/suite-pass or
  gate-pass/suite-fail in this sample.
- **Repeat rule and guardrails.** The manual migration reads alternate
  `mccabe.py` and `test_mccabe.py`; the repeat rule counts only consecutive
  identical calls, so it never fires. The per-tool read cap (expected 4 + slack 2
  = 6) stopped the later reads: 29 attempts, 11 executed calls. There was no
  `apply_patch` call, so no guardrail was asked to refuse anything and every
  `refusals` array is empty. The 200k stop is a budget/task-size finding, not a
  refusal or a failure to try.
- **Offline compaction.** Replaying the stored turns (no model call, no loop
  change) with unchanged re-reads replaced by a one-line marker estimates
  **9,376 projected tokens saved** on each manual migration run and about
  **12,000** on optparse. Both projections fall below 200k, so the refused call
  would be admitted; neither run had a patch, so this is a cost result, not a
  success claim.

## Cost wording

The accepted-patch mean is **23,534** (188,273 / 8). The **30,236** figure is
the mean over all twelve task-successful runs, including the four forced trap
no-patch runs. Neither is comparable to the old valid mean of **18,673**, which
was two `mech-rename-local` runs on a different task set. The report no longer
implies a like-for-like regression.

## Still not built

The D28 incomplete-candidate hand-over and the approval UI remain design only:
no durable hand-over record, no `agent_approvals` table, and no review screen
ship in this release. The specification is
`docs/design-agent-approvals.md`. A candidate at the hard cap is not approvable
in this repository, and no run is counted as accepted through that path.

## Evidence

- [`docs/results/agent-eval-20261129.md`](../docs/results/agent-eval-20261129.md)
  — corrected report
- [`docs/results/agent-closure-20261129.md`](../docs/results/agent-closure-20261129.md)
  — suite recheck, full gate table, per-task counts, transcript, compaction method
- [`docs/results/agent-eval-20261129.jsonl`](../docs/results/agent-eval-20261129.jsonl)
  — unchanged 20 run records
