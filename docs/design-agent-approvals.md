# Agent approvals and review UI — specification

Status: implemented 2026-11-30 in `src/engine/approvals.py`,
`src/engine/review_ui.py`, `src/agent/handover.py`, migration
`migrations/versions/0010_agent_approvals.py`, and `tests/test_agent_approvals.py`.
This file remains the source of truth for the approval flow. The evaluation runner
does not publish candidates automatically yet; `Handover.publish` is the explicit
runner-side call, and no task is counted as accepted through it.

## Data

`agent_approvals`:

| column | type | rule |
| --- | --- | --- |
| `run_id` | uuid, primary key | one decision per run; the key makes double submit a no-op |
| `decision` | text | `approved`, `rejected`, `retry` |
| `reviewer` | text | who decided |
| `reason` | text | required for `rejected` and `retry` |
| `patch_hash` | text | the hash the form displayed |
| `report_hash` | text | the report the form displayed |
| `gate_hash` | text | the hidden-gate result the form displayed |
| `decided_at` | timestamptz | server clock |

Implementation has a sealed-candidate row in `agent_approval_artifacts` (patch text,
report, gate and their hashes) and an append row in `agent_patch_log` (`run_ref`
unique, patch hash, applied time). `agent_approvals` stores the decisions and the
three hashes the reviewer saw. The candidate table is separate so the approval row
can be the single-decision key without duplicating the potentially large patch.

## Workflow

1. A run ends in a **waiting** step with no job. The reconciler must leave that step
   alone; it only reconciles runs that hold a job. A test pins this.
2. A waiting run **expires after 7 days** without a decision; expiry is a separate
   terminal state and is recorded, not deleted. The review app calls
   `ReviewService.reconcile` on each dynamic request, so opening or deciding on a
   stale candidate applies the transition without a background daemon.
3. The review form carries the three hashes it displayed. On submit, the server
   compares them with the current values and rejects the decision as **stale** if any
   differs. No partial apply.
4. One transaction applies the decision:
   - `approved`: append to the patch log by compare-and-swap with the run id as
     `run_ref`. The CAS makes a retried apply idempotent: the same run id cannot
     append twice. This is the **only** destination: approval does not write a
     workspace file, run `git apply`, or modify a checkout. The approved patch can
     be downloaded as a unified diff from `/run/<run-uuid>/patch.diff` and applied
     by a human with `git apply`.
   - `rejected`: record the reason, no patch.
   - `retry`: create a **new run** (new run id); never replay the old one.
5. Concurrent approve and reject: the unique `run_id` means exactly one insert wins;
   the loser gets a conflict, not a second decision.

## Review UI

Pages:

- **Run list**: task, target, model, outcome, taxonomy class, tokens, wall clock,
  wrap-up flags, decision state, waiting age.
- **Run detail**: outcome; `forced_terminal` and `wrapup_reason`;
  `finished_open_difference` shown prominently (never as a success); hidden-gate
  category; harness report; guardrail refusals; timeline of turns with per-turn
  prompt/completion tokens and latency.
- **Diff**: the patch, rendered as plain text in `<pre>`, with sizes.
- **Actions**: approve, reject with a reason, retry.
- **Export**: after approval only, a one-click `Download approved patch (.diff)`
  returns the exact sealed patch (`text/plain`, attachment) for `git apply` in a
  human checkout. Rejected, waiting and expired candidates return 404.

## Safety

Everything displayed — task instruction, transcript, tool output, diff — is untrusted.

- Template autoescape on. Diffs are text inside `<pre>`; no HTML rendering.
- Large payloads are truncated with their original byte and line counts.
- Strict Content-Security-Policy: no inline script, no CDN; htmx served from this app.
- CSRF token on every POST.
- The server binds to `127.0.0.1` only.

## Tests

- A `<script>` and an `<img onerror=...>` payload in a diff, a transcript, a tool
  output and a task instruction render inert.
- Stale approval: change the patch after the form was rendered, submit the old hashes,
  get a refusal and no append.
- Double submit: two identical approvals, one row, one append.
- Concurrent approve and reject: exactly one row; the other is a conflict.
- The reconciler ignores a waiting run.
- Apply is idempotent on retry (same `run_ref` does not append twice).
- Expiry at 7 days; a direct decision on an overdue row expires it instead of
  approving, even if no page request ran reconcile first.
- The approved patch exports byte-for-byte as a `.diff`; waiting and rejected
  candidates cannot export.

## Ordering

This is built after the first evaluation is running: it must not change the prompt,
tools, budgets or guardrails inside a freeze.
