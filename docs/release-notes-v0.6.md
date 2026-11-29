# v0.6 — local agent approval flow and review screen

Released 30 November 2026. This implements the approval surface specified in
[`docs/design-agent-approvals.md`](design-agent-approvals.md). It adds no
model call, no prompt/tool/guardrail change and no evaluation rerun; the v0.5.1
headline (8/20 accepted) and every run record are unchanged.

## What is built

- **Waiting candidate.** `agent_approval_artifacts` seals the patch, report and gate
  with hashes computed by the server. A waiting row has no job or claim, so the job
  reconciler does not touch it.
- **One decision per run.** `agent_approvals.run_id` is the primary key. Approve,
  reject and retry are recorded with reviewer, reason (required for reject/retry)
  and the three hashes the reviewer saw. A second decision gets a conflict.
- **Stale refusal.** On submit the service recomputes the patch, report and gate
  hashes from the current row. Any mismatch is refused before an approval row or
  patch-log append exists; changing the bytes while leaving the old stored hash does
  not bypass this.
- **Approved append.** Approval appends to `agent_patch_log` in the same transaction
  by CAS on `run_ref = agent-run:<run_id>`. The unique key makes a retried append
  idempotent; one run can append once. It does not apply the diff to a workspace.
- **Rejected / retry.** Reject records the reason and appends nothing. Retry creates
  a new `agent_runs` row with a new run id and never replays the old one.
- **Expiry.** A waiting review becomes `expired` after seven days. Expiry is recorded
  with `decided_at`, not deleted, and a decision cannot be taken afterwards. The
  review app calls `ReviewService.reconcile` before every dynamic request; no
  background daemon is needed, and an old candidate cannot still be approved.
- **Review page.** One HTMX page: run list, detail, escaped `<pre>` diff, task
  instruction, harness report, guardrail refusals, transcript, tool output and a
  per-turn prompt/completion/latency table. The D28 `candidate_incomplete` flag and
  `finished_open_difference` are danger banners, not success decoration.

## Safety properties

- Everything from a run is untrusted. The tests inject `<script>` and `<img onerror>`
  into the diff, transcript, tool output, task instruction and report; none renders.
- Strict CSP: `default-src 'none'`, `script-src 'self'`, `style-src 'self'`; no
  inline script and no CDN. HTMX 2.0.4 is vendored and served by this app.
- CSRF token on every POST.
- The WSGI app rejects non-loopback `REMOTE_ADDR`; `scripts/review_server.py` also
  binds `127.0.0.1` only.
- Large payloads are truncated with original byte and line counts.
- A direct `/run/<id>` link returns the full page, while an HTMX request gets only the
  detail fragment. htmx indicator styles are disabled; no inline `<style>` is needed.

## Run it

```sh
python -m alembic -c alembic.ini upgrade head
DATABASE_URL=postgresql://app:app@localhost:5433/app python scripts/review_server.py
```

Then open `http://127.0.0.1:8765/`. There is no public endpoint and no code-execution
endpoint in the review app. With no candidate the list is empty; to see the screen
without a model run, seed a clearly-labelled synthetic row:

```sh
DATABASE_URL=postgresql://app:app@localhost:5433/app python scripts/seed_review_demo.py
```

See the [quickstart](quickstart.md) for the clean-clone static demo and the
5:18 [screencast](screencast-20261130.mp4) for a narrated walkthrough. The
video is a slide walkthrough of committed stills, not a live screen capture.

## What is not wired

The evaluation runner does not publish candidates automatically.
`src/agent/handover.py` provides `Handover.publish` for the runner-side call, and
`tests/test_agent_approvals.py` exercises it with an incomplete candidate and with a
candidate that has no patch. A human approval is a decision recorded against a run
ID, never a retroactive model success. No v0.5.1 count is changed by this release.

## Evidence

- `tests/test_agent_approvals.py` — 19 tests, no model tokens.
- `tests/test_demo.py` — 3 tests pin the static demo meta counts, task count and the
  absence of an inline HTML sink.
- `tests/test_agent_approvals.py` covers stale patch/report/gate, double submit,
  concurrent approve/reject, expiry, retry, CSRF, CSP, loopback, escaping and
  truncation.
- Final full test suite: 618 collected, 573 passed, 45 skipped, 0 failed. It
  includes 19 approval tests and 3 static-demo tests.
