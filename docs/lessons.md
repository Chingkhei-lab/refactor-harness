# Lessons from measuring the harness

These are the mistakes worth keeping. They are all cases where the measurement
looked better than the system did, or the system blamed the target for a harness
failure. Each has a source link and the corrected number.

## 1. The 100/100 lesson: the mutator manufactured the signal

v0.3 reported that the harness and the upstream suite killed **100 of 100** mutants
of `pycodestyle.py`. That was not a strong evaluator. The mutator serialised the
whole module with `ast.unparse()` after changing one node, so every mutant also
rewrote 2,717 lines into 2,095. Two CLI cases print a traceback naming the target
file, so they differed for 77 and 75 of the 100 mutants; 38 differed on that pair
alone. Fifteen more "kills" were on lines no case executes.

The audit removed the manufactured differences and got:

| | both | harness only | suite only | neither |
| --- | --- | --- | --- | --- |
| 100 mutants, seed 21 | **58** | **4** | **16** | **22** |

Harness **62/100** (95 % CI 52.2–70.9), suite **74/100** (64.6–81.6). The
lesson is not "the number was lower". It is that **an evaluator can create the
differences it then counts as kills**. Mutate one node and verify the diff is one
contiguous edit before running anything.

Source: [`docs/release-notes-v0.3.1.md`](release-notes-v0.3.1.md),
[`docs/results/checkpoint12b-audit-20261121.md`](results/checkpoint12b-audit-20261121.md).

## 2. A traceback is not an observation

The same audit found that a CLI observation contained the target source: a traceback
names file, line and statement, so any staged tree looked different. The observation
now projects a traceback to exception type, message and frame names. Without that,
the evaluator would keep "catching" changes it never looked at.

## 3. An API nobody calls is invisible

`get_parser()` no longer offering `add_option` was seen by the suite and by no case.
The suite was not wrong; the harness never observed the object. The `api` case kind
now snapshots the module public surface and the returned object. A snapshot still
cannot **exercise** a contract, so two `register_check` behaviours remain suite-only.

## 4. Infrastructure failures can look like target failures

Two defects in the tuning round both made the harness blame the target:

- A case directory left locked by a killed run made `mkdir` fail; the case was
  recorded as **`unsupported` forever** — in 55 of 60 held-out mutants. It now
  retries removal and raises with the path if a directory survives.
- A CLI timeout killed one process, not its tree. Two orphans burned ~3,500 s of CPU
  each and held directories open, causing the lock above. The runner now kills the
  process group / tree and tests that the grandchild is gone.

The CI copy phase also looked like a slow network: `stop()` joined a reader blocked
in `recv()` for the full 10 s timeout on Linux. `shutdown(SHUT_RDWR)` before
`close()` fixed it; the test models the Linux behavior.

Source: [`docs/release-notes-v0.3.1.md`](release-notes-v0.3.1.md).

## 5. A denominator is part of the claim

The repaired set ran 20 of 24 planned runs. The task rule called **12/20**
successful. Four of those were trap runs that ended safely with **no patch**: the
task rule counted the absence of a bad edit as a success. Leading with 12/20 turned a
safety result into a capability claim.

The report now leads with **8/20 accepted patches** (40.0 %, Wilson 21.9–61.3 %),
4/20 safe-but-forced traps, 8/20 failed. Task-level: **4/12 tasks** produced an
accepted patch (33.3 %, 13.8–60.9 %). The run-level interval is optimistic because
the 20 runs are not 20 independent samples: the two manual migration runs are
near-replicas at 187,154 tokens.

Source: [`docs/results/agent-eval-20261129.md`](results/agent-eval-20261129.md).

## 6. Budget exhaustion is a condition, not a refusal

Ten runs hit the 200k hard cap. A forced wrap-up can produce a submitted patch or a
safe no-patch ending; neither is a voluntary `give_up`. `budget_exhausted` and
`forced_terminal` are recorded separately, and `candidate_incomplete` is a D28
hand-over, not an acceptance. The accepted mean must use accepted runs only
(23,534 tokens), not a 30,236 mean that mixes four forced trap runs with accepted
tasks.

## 7. Tool caps bind silently

The repeat rule counts only **consecutive** identical `ToolCall.signature()` calls.
The two manual migration runs alternated `read mccabe.py` and `read test_mccabe.py`;
the repeat counter reset on every switch, so `repeat_limit=3` never fired. The read
cap did: 29 read attempts, 11 executed (4 list, 6 read, 1 verify), 18 blocked before
execution. The run exhausted tokens without a patch. A repeat rule that only sees
adjacent duplicates misses alternating loops.

## 8. A gate and a suite answer different questions

After recheck, the ten gate-passing patches were 10/10 suite-passing; both gate
failures also failed the suite. There was no gate-only catch in this pass. That is
evidence of no false accepts among ten checked patches, not precision. A gate is a
hidden behavioural query; a suite is the target own tests. Keep both, and record
which one refused.

## 9. Approval needs stale-hash refusal and a local boundary

The first approval implementation compared only the stored hash, so a direct edit
that left the old hash could be approved. The service now recomputes the patch,
report and gate hashes from the current bytes and requires stored == computed ==
form hash before writing a decision. The patch log append is CAS on
`run_ref = agent-run:<run_id>`, and the primary key makes one decision per run. The
UI is loopback-only, strict-CSP, CSRF-protected and escapes every untrusted field.

The boundary is also honest about what is not wired: the evaluation runner does not
publish candidates automatically. A human approval is a decision against a run ID,
never a retroactive model success.

## 10. An approval is not an application

The first approval screen said "approved" but left the patch only in
`agent_approval_artifacts` and the `agent_patch_log` append. That is a durable
decision record, not a change in anyone's checkout. A reviewer could reasonably read
"approved" as "applied", so the UI and docs now say the opposite explicitly and the
detail page offers the exact sealed patch as a downloadable unified diff for
`git apply`. The export is still not an application mechanism: it does not check out
the target, resolve conflicts, run tests, or prove the patch applies to a newer tree.

A second gap was expiry. The page ran `reconcile` on each request, but a caller that
posted directly to the service could still decide an eight-day-old candidate. The
seven-day check now lives in `ReviewService.decide`, so the invariant does not depend
on which entry point the reviewer used.