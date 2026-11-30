# v0.6.1 — approved-patch export and local-only database

This is a small safety and hand-off follow-up to v0.6. It adds no model, loop, prompt
or evaluation-record behaviour, and it does not change the v0.5.1 evaluation counts.

## What changed

- **Approved patches can leave the review screen.** After a candidate is approved, the
  detail page has a one-click **Download approved patch (.diff)** link at
  `/run/<run-uuid>/patch.diff`. The response is the sealed patch, byte-for-byte, as a
  `text/plain` attachment. A human can inspect it and run `git apply` in their own
  checkout.
- **Approval still does not apply anything.** The review app writes the decision row,
  the `agent_patch_log` append (`run_ref = agent-run:<uuid>`) and the artifact's
  decided state. No workspace file, git index, branch or checkout is modified.
- **Expiry is enforced at the service layer.** `ReviewService.decide` now expires a
  candidate older than seven days before recording a decision, even if the caller
  never rendered the page and therefore never ran the UI's request-time reconcile.
- **Compose keeps PostgreSQL local.** The database port mapping is now
  `127.0.0.1:5433:5432`. The static recorded demo remains on `8080:8080`; it has no
  approve action or code-execution endpoint and is intentionally the only service
  meant to be reachable from another machine.
- **README labels the video honestly:** a 5:18 narrated slide walkthrough built from
  screenshots, with synthetic voice, not a live screen capture.

## Review UI is still not in Compose

`docker compose up` does **not** start the review UI. The WSGI app binds to loopback
and rejects non-loopback `REMOTE_ADDR`; a normal Docker bridge would make every request
look non-loopback. Publishing the page would require a deliberate trusted-proxy or
container-network design, not a port mapping. Run it on the host:

```sh
DATABASE_URL=postgresql://app:app@localhost:5433/app python scripts/review_server.py
```

Then open <http://127.0.0.1:8765/>. If no runner has published a candidate, seed a
clearly-labelled synthetic row with `python scripts/seed_review_demo.py`.

## Verification

- 21 approval tests and 3 static-demo tests pass. Final full suite: **575 passed,
  45 skipped, 0 failed (620 collected)** in 279.8 s.
- Security tests still cover `<script>` and `<img onerror=...>` in the diff,
  transcript, tool output and task instruction, plus the strict CSP header.
- The reconciler leaves a waiting candidate alone; double submit, concurrent
  approve/reject, and a decision after the seven-day window are covered.

## Limits

The export is a convenience for a human reviewer, not an application mechanism. It
does not check out the target repository, resolve conflicts, run tests, or guarantee
the patch still applies to a newer tree. The review UI is a local tool, not a
multi-user service.
