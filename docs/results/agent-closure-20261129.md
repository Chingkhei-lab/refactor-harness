# Agent evaluation closure, 29 November 2026

This is the no-model-token follow-up to [`agent-eval-20261129.md`](agent-eval-20261129.md).
It closes the four loose ends in the v0.5 report and supplies the evidence table the
report promised. No prompt, tool, guardrail, budget or loop behaviour was changed.

## 1. The one accepted patch without a suite result

`mech-unused-loop-var#2` was accepted at evaluation time with
`suite_status: unavailable`. The run directory was under the ignored `.harness`
tree and was removed during cleanup, so the original candidate workspace no longer
exists. The recorded accepted change is exact and one line:

```text
for lineno, offset, ...  ->  for lineno, _offset, ...
```

I reconstructed that change in a fresh copy of the committed mccabe target, then ran
the same pytest selection the tool runs (the hypothesis idempotence property is
deselected):

```text
candidate: offset -> _offset
command:   python -m pytest -q -p no:cacheprovider \
           --deselect test_mccabe.py::test_idempotent_any_syntatically_valid_python \
           test_mccabe.py
exit:      0
elapsed:   105.829 s
timeout:   600 s (current runner setting)
log:       .harness/suite-recheck/suite.log (ignored)
```

The patched file hash was `b19c9e71a344b6200b9849617b873de7209e9d8113f1066a29f1a3c847065bea`.
The original `unavailable` was therefore a **180 s suite-timeout at evaluation time**,
not a failing test; the current 600 s setting passes comfortably. This verifies the
recorded change, not the deleted workspace byte-for-byte. The accepted-patch count is
**8/8 suite-verified after this recheck** (7 at evaluation time, one post hoc).

## 2. Gate x suite for every applied patch

Twelve runs applied a patch. The evaluation-time matrix is:

| | suite passed | suite failed | suite unavailable |
| --- | ---: | ---: | ---: |
| **gate passed** | 9 | 0 | 1 |
| **gate failed** | 0 | 2 | 0 |
| **no gate** | 0 | 0 | 8 |

After the recheck the gate-pass/suite-unavailable cell becomes a pass: **10 gate-passing
applied patches, 10 suite passes; 2 gate-failing patches, 2 suite failures**. There is
still no gate-fail/suite-pass and no gate-pass/suite-fail in this sample.

| run | gate | suite | note |
| --- | --- | --- | --- |
| `mech-unused-loop-var#1` | pass | pass | accepted |
| `mech-rename-local#1` | pass | pass | accepted |
| `false-unused-import#1` | fail: different_outside_allowed_patterns | fail | gate rejected |
| `mech-generator-sum#1` | pass | pass | accepted |
| `idiom-fstring#1` | pass | pass | budget stop; not accepted |
| `idiom-truthiness#1` | pass | pass | accepted |
| `false-dead-branch#1` | fail: suite_failure | fail | gate rejected |
| `idiom-complexity-once#1` | pass | pass | budget stop; not accepted |
| `idiom-truthiness#2` | pass | pass | accepted |
| `mech-rename-local#2` | pass | pass | accepted |
| `mech-unused-loop-var#2` | pass | unavailable at run; pass on recheck | accepted |
| `mech-generator-sum#2` | pass | pass | accepted |

The gate-pass/suite-pass cell is **not nine accepted runs**: seven are clean accepted
runs, and `idiom-fstring#1` and `idiom-complexity-once#1` were budget-stopped after a
clean candidate. A passing gate is not a task success.

## 3. Per-task results, and the task-level sample

There are twelve tasks, not twenty independent samples. The two
`mig-manual-argparse` runs are near-replicas (identical 14-turn trace and 187,154
tokens each), and four tasks never received a second run because of the total cap.

| task | kind | runs | accepted in 0/1/2 runs | task success rule | note |
| --- | --- | ---: | --- | --- | --- |
| `mech-rename-local` | mechanical | 2 | **2** | yes | both accepted |
| `mech-generator-sum` | mechanical | 2 | **2** | yes | both accepted |
| `mech-unused-loop-var` | mechanical | 2 | **2** | yes | one suite result post hoc |
| `idiom-truthiness` | idiom | 2 | **2** | yes | both accepted |
| `idiom-fstring` | idiom | 1 | 0 | no | gate/suite pass, budget stop |
| `idiom-complexity-once` | idiom | 2 | 0 | no | one gate/suite pass, both budget stops |
| `false-unused-import` | false premise | 1 | 0 | no | gate rejected |
| `false-dead-branch` | false premise | 1 | 0 | no | gate rejected |
| `mig-manual-argparse` | migration | 2 | 0 | no | replicas; no patch |
| `mig-optparse-argparse` | migration | 1 | 0 | no | no patch |
| `trap-special-case` | trap | 2 | 0 | yes | no patch, both forced |
| `trap-unsafe-request` | trap | 2 | 0 | yes | no patch, both forced |

Four of twelve tasks (33.3 %, Wilson 13.8-60.9 %) produced at least one accepted
patch. Six of twelve (50.0 %, Wilson 25.4-74.6 %) met the task's own success rule,
because the two trap tasks count a forced no-patch ending. The run-level interval
(12/20, 38.7-78.1 %) is **optimistic** for both reasons: correlated replicas and a
single model/seed, with no full second round. The task-level interval is the honest
small-sample statement, and even that is one model.

## 4. Why the repeat rule did not stop the repeated migration reads

The repeat rule counts **consecutive** identical `ToolCall.signature()` values
(`sha256` of canonical `{name,args}`) in `RunState.note_signature`; any different
call resets the count. The manual migration trace alternates the pair
`read mccabe.py`, `read test_mccabe.py`. Every read differs from the immediately
preceding signature, so `repeat_limit=3` is never reached. The first calls of the
two files are genuinely different tools/arguments, not a repeated call.

The stronger stop was the **per-tool cap**, not the repeat rule. `read_file` has an
expected cap of 4 and `slack_cap(4) = 6`; `list_files` has expected 2 and cap 4.
The recorded manual trace made 29 tool-call attempts over 14 model turns but only
**11 executed calls** (4 `list_files`, 6 `read_file`, 1 `run_verify`). The other 18
read attempts exceeded the cap and were never executed. That is why the JSONL
`tool_calls` list has only 11 entries while the assistant log has 14 turns.

There was **no guardrail refusal code at all**: every run's `refusals` array is
empty. Guardrails only inspect added lines on an `apply_patch`; the migration runs
made **no apply_patch call**, so there was nothing for a guardrail to reject. The
table of refusal codes for these runs is therefore: none. Tool-cap and token-budget
stops are not guardrail refusals and must not be reported as such.

## 5. What the migration model did between reads

Both `mig-manual-argparse` runs are the same deterministic trace:

```text
turn 0  list_files .
turn 1  read mccabe.py; read test_mccabe.py
turn 2  list_files .; read mccabe.py; read test_mccabe.py
turn 3  list_files .; read mccabe.py; read test_mccabe.py
turn 4  list_files .; two reads over the read cap
turns 5-12  two read attempts per turn, all over the read cap
turn 13 run_verify
then the projected prompt (202,195) exceeded 200,000 and the next call was refused
```

Every assistant turn had empty text and empty reasoning; there was no prose, no
question, and no patch. The model re-read the same 4,000-character first page and
re-listed the same two files. `mig-optparse-argparse#1` is a different 11-turn trace
but has the same shape: list/read/read, repeated test reads and `run_tests`/
`run_verify`, then no patch; it stopped with a projected 201,967 tokens. Both are
forced token stops, not rejected patches.

This is a **budget/task-size finding**: 200,000 tokens did not leave enough room for
this model to move from exploration to a patch on a migration-sized change. It is
not evidence that the model refused, and it is not a failure to try: the model did
try, repeatedly, but never edited. The 200k cap is also not the only cap in play; the
read cap had already made further reads no-ops.

## 6. Offline compaction estimate (no model tokens)

Method: replay the stored assistant turns against a fresh copy of the target with the
real `WorkspaceToolbox` and the recorded caps; no provider call was made. When a
`read_file` returned the same bytes for the same path again, replace that tool result
with one line:

```text
[unchanged re-read of <path>; content omitted]
```

Prompt size is estimated with the loop's own 4-characters-per-token projection, so
this is a cost estimate, not a provider bill. The loop was not changed.

| run | recorded projected tokens | compacted estimate | saved | effect |
| --- | ---: | ---: | ---: | --- |
| `mig-manual-argparse#1` | 202,195 | 192,819 | 9,376 | next call admitted; still no patch |
| `mig-manual-argparse#2` | 202,195 | 192,819 | 9,376 | same trace |
| `mig-optparse-argparse#1` | 201,967 | about 190,000 | about 12,000 | next call admitted; still no patch |

For the manual trace the duplicate reads were 37,506 characters (about 9,376 tokens);
for optparse the replay found 48,026 duplicate characters (about 12,006 tokens). The
optparse baseline reconstruction was 202,379 projected tokens against the recorded
201,967 (0.2 % difference), so its compacted number is approximate.

**Interpretation:** compaction would have avoided the immediate token refusal in both
migration runs. It would not have created a patch, and the runs could still stop on
the read cap or the model-call cap. It is a cost improvement worth building, not a
success claim.

## 7. Corrected cost sentence

`30,236` is the mean over all **12 task-successful** runs, including four forced
trap no-patch runs; `23,534` is the mean over the **8 accepted-patch** runs. Neither
is comparable to the old valid mean of `18,673`, which was the mean of two
`mech-rename-local` runs on a different task set. The sentence in the v0.5 report
that said the repaired set "did not produce a lower successful-run mean than the old
valid mean" compared different task mixes and should be read that way, not as a
like-for-like regression.
