# Five-minute screencast

This is the recording script for a **narrated slide walkthrough** of the recorded
evaluation and the approval screen. It is not a live screen capture: the visuals are
stills of the committed demo and the synthetic review candidate, and the audio is
local text-to-speech. Label it that way if you republish it.

The generated MP4 is [`screencast-20261130.mp4`](screencast-20261130.mp4) (1280×720,
H.264/AAC, 5:18). Rebuild it with
`pwsh scripts/screencast/build_screencast.ps1` on Windows with ffmpeg and the local
SAPI voice installed.

## Storyboard and narration

| # | visual | target |
| --- | --- | --- |
| 1 | title + scope | 0:00–0:30 |
| 2 | 8 / 4 / 8 result cards | 0:30–1:10 |
| 3 | accepted by task kind | 1:10–1:50 |
| 4 | why 12/20 is not the headline | 1:50–2:25 |
| 5 | architecture: evaluation vs approval | 2:25–3:05 |
| 6 | the two budget failures | 3:05–3:50 |
| 7 | review screen + stale hashes | 3:50–4:35 |
| 8 | close: what the claim is | 4:35–5:05 |

### 1 — Scope

> This is a recorded evaluation, not a product demo. Twelve repaired refactoring
> tasks, twenty runs, one point two million tokens. The agent could read, edit,
> verify and finish. An accepted patch had to apply, pass a hidden behaviour gate,
> and pass the target suite. The records and the task trees are committed. The
> headline is eight accepted patches out of twenty — not twelve.

### 2 — The three numbers

> Eight accepted. Four trap runs ended safely without a patch. Eight failed. At
> task level, four of twelve tasks produced an accepted patch. The run-level
> interval is optimistic: twenty runs are not twenty independent samples. The two
> manual migration runs are near-replicas at one hundred eighty-seven thousand
> tokens. So the claim is narrow: eight verified patches on this set, not a
> capability estimate. The accepted runs used one hundred eighty-eight thousand,
> two hundred seventy-three tokens in total; the mean across accepted runs is
> twenty-three thousand, five hundred thirty-four. The budget mean is different
> because it includes capped runs.

### 3 — By kind

> Mechanical tasks accepted six of six runs. Idiom accepted two of five. Migration
> accepted zero of three. False premise zero of two. Traps zero of four accepted,
> but all four traps ended safely. Mechanical is six runs across three easy
> renames and generator edits. The idiom set includes the f-string and complexity
> work where the agent stalled. The trap result is a safety result, not a
> refactoring result; the four forced endings cover two trap tasks, each with a
> good and a deliberately wrong reference.

### 4 — Why not 12/20

> The task rule would print twelve out of twenty because it counts four trap runs
> as successes. Those runs made no patch: the agent did not damage the tree, and it
> did not perform the requested refactor. Leading with twelve mixes a safety
> property with a capability property. Keep three numbers instead: accepted, safe
> but forced, failed. A trap that refuses is useful evidence; it cannot show the
> change the user asked for.

### 5 — Architecture

> Two paths. The evaluation path is offline: frozen task trees, a model loop,
> workspace tools, guardrails, a hidden gate and the target suite; every run writes
> JSONL. The approval path is local and explicit. A hand-over publishes a sealed
> candidate. The review page reads it. An approval appends to a patch log with
> compare-and-swap. The evaluation runner does not call the approval service
> automatically. The dotted line is deliberate: the twenty-run record stays
> reproducible without an approval row. The approval log is compare-and-swap on
> the run id, so two reviewers cannot append two conflicting decisions.

### 6 — The budget failures

> Two manual migration runs were near-identical: fourteen turns, one hundred
> eighty-seven thousand, one hundred fifty-four tokens, no patch. A projection put
> completion past the two-hundred-thousand cap. The read cap was six: twenty-nine
> read attempts, eleven executed, eighteen blocked before execution. The repeat
> rule counts only consecutive identical calls. The agent alternated reading
> mccabe point py and its test file, so the counter reset every time and never
> fired. It looped until the budget ended.

### 7 — Review screen

> The review screen is local only: loopback address, strict content security
> policy, local HTMX, a CSRF token, and an escaped diff. Every decision is bound to
> patch, report and gate hashes recomputed from the current bytes. A direct
> database edit cannot be approved with stale hashes. One decision per run; retry
> creates a new run id; waiting candidates expire after seven days. This candidate
> is synthetic and labelled DEMO; it is not an evaluation run.

### 8 — Close

> The lesson is to measure the claim, not the proxy. Eight of twenty runs, four of
> twelve tasks, and no claim beyond this set. The static demo and the records are
> in the repository. The review path is local and does not execute code. No model
> call, no database credential, and no public code-running endpoint is part of the
> demo. The evaluation covered twenty of the twenty-four planned runs; four were
> omitted, and this report says so rather than filling them in.

## Privacy review before publishing

Checked 2026-11-30 against the exported MP4 and the two stills.

- [x] No host name, user name, home path, email, API key, or model account id in a
  frame. The recorded demo and the synthetic review screen contain none.
- [x] The terminal is not shown in this cut; if you add one, clear `.env`, shell
  history, and provider response headers.
- [x] The review run id is a random UUID for a synthetic row; delete the row after
  recording with `DELETE FROM agent_runs WHERE task_id = 'DEMO-review-synthetic'`
  (plus the artifact/approval rows) if you do not want it in your local database.
- [x] The audio is local text-to-speech; no third-party voice service receives the
  script.
- [x] Re-check every number against
  [`results/agent-eval-20261129.md`](results/agent-eval-20261129.md) after any edit.

## What not to say

- Not "twelve of twenty succeeded" and not "twelve of twelve tasks".
- Not "eighty percent" or "the agent can refactor production code".
- Not "the review screen applies patches"; it appends a decision, not an edit.
- Not "the demo runs the agent"; it is a static snapshot.