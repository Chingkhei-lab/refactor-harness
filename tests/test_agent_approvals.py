"""Approval service and review UI tests (no model calls)."""

from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import psycopg
import pytest
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from agent.handover import Handover
from engine.approvals import (
    AlreadyDecided,
    AlreadyPublished,
    ArtifactNotFound,
    ExpiredReview,
    ReviewService,
    digest,
    sha256_text,
)
from engine.reconciler import reconcile
from engine.review_ui import ReviewApp


def call(
    app: ReviewApp,
    method: str,
    path: str,
    *,
    form: dict[str, str] | None = None,
    remote: str = "127.0.0.1",
    headers: dict[str, str] | None = None,
) -> tuple[str, dict[str, str], str]:
    body = urlencode(form).encode("utf-8") if form is not None else b""
    environ: dict[str, Any] = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "REMOTE_ADDR": remote,
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
        "wsgi.url_scheme": "http",
        "SERVER_NAME": "localhost",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "HTTP_HOST": "localhost",
    }
    for key, value in (headers or {}).items():
        environ["HTTP_" + key.upper().replace("-", "_")] = value
    captured: dict[str, Any] = {}

    def start_response(status: str, headers: list[tuple[str, str]]) -> Any:
        captured["status"] = status
        captured["headers"] = dict(headers)
        return lambda data: None

    payload = b"".join(app(environ, start_response))
    return str(captured["status"]), dict(captured["headers"]), payload.decode("utf-8")


def report_payload(**overrides: Any) -> dict[str, Any]:
    report: dict[str, Any] = {
        "task": "task-1",
        "target": "target-1",
        "model": "free-model",
        "outcome": "candidate",
        "taxonomy": "mechanical",
        "tokens": 1234,
        "wall_clock_s": 12.5,
        "wrapup_reason": "candidate",
        "forced_terminal": "false",
        "finished_open_difference": "false",
        "gate_category": "none",
        "refusals": [],
        "turns": [{"turn": 0, "prompt_tokens": 100, "completion_tokens": 10, "latency_ms": 20}],
        "instruction": "make the change",
        "transcript": "assistant said hello",
        "tool_output": "tool said ok",
        "harness_report": "harness ok",
    }
    report.update(overrides)
    return report


def seed(
    service: ReviewService,
    *,
    patch_text: str = "--- a/file.py\n+++ b/file.py\n@@ -1 +1 @@\n-old\n+new\n",
    report: dict[str, Any] | None = None,
    gate: dict[str, Any] | None = None,
    incomplete: bool = False,
    created_at: datetime | None = None,
) -> tuple[UUID, Any]:
    run_id = service.create_run(task_id="task-1", provider="fake", model="free-model")
    artifact = service.publish(
        run_id,
        patch_text=patch_text,
        report=report or report_payload(),
        gate=gate or {"passed": True, "category": "none"},
        candidate_incomplete=incomplete,
        created_at=created_at,
    )
    return run_id, artifact


def form_for(
    app: ReviewApp,
    artifact: Any,
    *,
    decision: str = "approved",
    reviewer: str = "reviewer",
    reason: str = "",
    patch_sha256: str | None = None,
    report_sha256: str | None = None,
    gate_sha256: str | None = None,
) -> dict[str, str]:
    return {
        "csrf_token": app.csrf_token,
        "decision": decision,
        "reviewer": reviewer,
        "reason": reason,
        "patch_sha256": patch_sha256 or artifact.patch_sha256,
        "report_sha256": report_sha256 or artifact.report_sha256,
        "gate_sha256": gate_sha256 or artifact.gate_sha256,
    }


def count(database_url: str, table: str) -> int:
    with psycopg.connect(database_url) as conn:
        row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
    assert row is not None
    return int(row[0])


def test_publish_seals_hashes_and_flags_incomplete_candidate(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service, incomplete=True)
    assert artifact.patch_sha256 == sha256_text(artifact.patch_text)
    assert artifact.report_sha256 == digest(artifact.report)
    assert artifact.gate_sha256 == digest(artifact.gate)
    assert artifact.state == "waiting"
    app = ReviewApp(service)
    status, _, body = call(app, "GET", f"/run/{run_id}")
    assert status == "200 OK"
    assert "INCOMPLETE CANDIDATE (D28)" in body
    assert "hand-over, not an accepted" in body
    # A second publish is a conflict, not a silent overwrite.
    with pytest.raises(AlreadyPublished):
        service.publish(
            run_id,
            patch_text="changed",
            report=report_payload(task="changed"),
            gate={"passed": False, "category": "changed"},
        )


def test_approve_appends_once_and_double_submit_does_not_append(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)
    status, _, body = call(
        app, "POST", f"/run/{run_id}/decision", form=form_for(app, artifact)
    )
    assert status == "200 OK"
    assert "Decision recorded: approved" in body
    assert "appended to the review patch log" in body
    assert service.decision(run_id) == "approved"
    entry = service.patch_log_entry(run_id)
    assert entry is not None
    assert entry.patch_sha256 == artifact.patch_sha256
    assert entry.run_ref == f"agent-run:{run_id}"
    # Same form submitted again: one decision row, one append.
    status2, _, body2 = call(
        app, "POST", f"/run/{run_id}/decision", form=form_for(app, artifact)
    )
    assert status2 == "409 Conflict"
    assert "already has a decision" in body2
    assert count(clean_db.database_url, "agent_approvals") == 1
    assert count(clean_db.database_url, "agent_patch_log") == 1


def test_reject_records_reason_and_never_appends(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)
    status, _, body = call(
        app,
        "POST",
        f"/run/{run_id}/decision",
        form=form_for(
            app, artifact, decision="rejected", reason="the change is incomplete and unsafe"
        ),
    )
    assert status == "200 OK"
    assert "Decision recorded: rejected" in body
    assert service.decision(run_id) == "rejected"
    assert service.patch_log_entry(run_id) is None
    rejected = service.get(run_id)
    assert rejected is not None
    assert rejected.state == "decided"


def test_reject_and_retry_require_a_reason(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)
    for decision in ("rejected", "retry"):
        status, _, body = call(
            app,
            "POST",
            f"/run/{run_id}/decision",
            form=form_for(app, artifact, decision=decision, reason="short"),
        )
        assert status == "400 Bad Request"
        assert "reason is required" in body
        assert service.decision(run_id) is None
        assert count(clean_db.database_url, "agent_approvals") == 0


def test_stale_patch_report_or_gate_is_refused_without_apply(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)
    form = form_for(app, artifact)
    with psycopg.connect(clean_db.database_url) as conn:
        conn.execute(
            "UPDATE agent_approval_artifacts SET patch_text = %s WHERE run_id = %s",
            ("tampered patch", run_id),
        )
    status, _, body = call(app, "POST", f"/run/{run_id}/decision", form=form)
    assert status == "409 Conflict"
    assert "stale approval: patch" in body
    assert service.decision(run_id) is None
    assert count(clean_db.database_url, "agent_approvals") == 0
    assert count(clean_db.database_url, "agent_patch_log") == 0
    # Restore the patch so the next attempt proves the report check itself.
    with psycopg.connect(clean_db.database_url) as conn:
        conn.execute(
            "UPDATE agent_approval_artifacts SET patch_text = %s WHERE run_id = %s",
            (artifact.patch_text, run_id),
        )
    with psycopg.connect(clean_db.database_url) as conn:
        conn.execute(
            "UPDATE agent_approval_artifacts SET report = %s WHERE run_id = %s",
            (Jsonb(report_payload(task="tampered")), run_id),
        )
    status, _, body = call(app, "POST", f"/run/{run_id}/decision", form=form)
    assert status == "409 Conflict"
    assert "stale approval: report" in body
    with psycopg.connect(clean_db.database_url) as conn:
        conn.execute(
            "UPDATE agent_approval_artifacts SET report = %s WHERE run_id = %s",
            (Jsonb(artifact.report), run_id),
        )
    with psycopg.connect(clean_db.database_url) as conn:
        conn.execute(
            "UPDATE agent_approval_artifacts SET gate = %s WHERE run_id = %s",
            (Jsonb({"passed": False, "category": "tampered"}), run_id),
        )
    status, _, body = call(app, "POST", f"/run/{run_id}/decision", form=form)
    assert status == "409 Conflict"
    assert "stale approval: gate" in body
    assert service.decision(run_id) is None
    assert count(clean_db.database_url, "agent_approvals") == 0
    assert count(clean_db.database_url, "agent_patch_log") == 0


def test_concurrent_approve_and_reject_have_one_winner(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    form = form_for(ReviewApp(service), artifact)

    def attempt(decision: str) -> str:
        try:
            service.decide(
                run_id,
                decision=decision,
                reviewer="reviewer",
                reason="concurrent review decision",
                patch_sha256=form["patch_sha256"],
                report_sha256=form["report_sha256"],
                gate_sha256=form["gate_sha256"],
            )
            return decision
        except AlreadyDecided:
            return "already-decided"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["approved", "rejected"]))
    winners = [result for result in results if result in {"approved", "rejected"}]
    assert len(winners) == 1
    assert "already-decided" in results
    assert count(clean_db.database_url, "agent_approvals") == 1
    final = service.decision(run_id)
    assert final == winners[0]
    expected_patch = 1 if final == "approved" else 0
    assert count(clean_db.database_url, "agent_patch_log") == expected_patch


def test_reconciler_ignores_waiting_until_seven_day_expiry(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    now = datetime.now(UTC)
    run_id, artifact = seed(service, created_at=now - timedelta(days=6))
    app = ReviewApp(service)
    assert service.reconcile(now=now) == 0
    waiting = service.get(run_id)
    assert waiting is not None
    assert waiting.state == "waiting"
    assert count(clean_db.database_url, "agent_approvals") == 0
    # Seven full days have not elapsed yet at 6d + 1h; it is still untouched.
    assert service.reconcile(now=now + timedelta(hours=1)) == 0
    # Once the row is older than seven days the recorded terminal state is expiry.
    assert service.reconcile(now=now + timedelta(days=2)) == 1
    expired = service.get(run_id)
    assert expired is not None
    assert expired.state == "expired"
    assert expired.decided_at is not None
    with pytest.raises(ExpiredReview):
        service.decide(
            run_id,
            decision="approved",
            reviewer="reviewer",
            patch_sha256=artifact.patch_sha256,
            report_sha256=artifact.report_sha256,
            gate_sha256=artifact.gate_sha256,
        )
    assert count(clean_db.database_url, "agent_approvals") == 0
    # Expiry records state; it does not delete the candidate.
    assert service.get(run_id) is not None
    assert "expired" in call(app, "GET", f"/run/{run_id}")[2]


def test_review_page_expires_a_stale_waiting_candidate(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    old = datetime.now(UTC) - timedelta(days=8)
    run_id, _ = seed(service, created_at=old)
    app = ReviewApp(service)
    body = call(app, "GET", "/")[2]
    assert "expired" in body
    artifact = service.get(run_id)
    assert artifact is not None and artifact.state == "expired"
    assert count(clean_db.database_url, "agent_approvals") == 0


def test_decision_on_an_overdue_candidate_expires_instead_of_approving(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    now = datetime.now(UTC)
    run_id, artifact = seed(service, created_at=now - timedelta(days=8))
    with pytest.raises(ExpiredReview):
        service.decide(
            run_id,
            decision="approved",
            reviewer="reviewer",
            patch_sha256=artifact.patch_sha256,
            report_sha256=artifact.report_sha256,
            gate_sha256=artifact.gate_sha256,
            now=now,
        )
    assert service.decision(run_id) is None
    expired = service.get(run_id)
    assert expired is not None and expired.state == "expired"
    assert count(clean_db.database_url, "agent_approvals") == 0


def test_approved_patch_exports_only_after_approval(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)

    status, _, _ = call(app, "GET", f"/run/{run_id}/patch.diff")
    assert status == "404 Not Found"

    status, headers, body = call(
        app,
        "POST",
        f"/run/{run_id}/decision",
        form=form_for(app, artifact),
    )
    assert status == "200 OK"
    assert "Download approved patch (.diff)" in body

    status, headers, exported = call(app, "GET", f"/run/{run_id}/patch.diff")
    assert status == "200 OK"
    assert headers["Content-Type"].startswith("text/plain")
    assert headers["Content-Disposition"].startswith("attachment;")
    assert exported == artifact.patch_text

    rejected_id, rejected = seed(service)
    status, _, _ = call(
        app,
        "POST",
        f"/run/{rejected_id}/decision",
        form=form_for(app, rejected, decision="rejected", reason="not safe to apply"),
    )
    assert status == "200 OK"
    status, _, _ = call(app, "GET", f"/run/{rejected_id}/patch.diff")
    assert status == "404 Not Found"


def test_retry_creates_a_new_run_and_does_not_replay_old(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    old_id, artifact = seed(service)
    app = ReviewApp(service)
    status, _, body = call(
        app,
        "POST",
        f"/run/{old_id}/decision",
        form=form_for(app, artifact, decision="retry", reason="try again with more budget"),
    )
    assert status == "200 OK"
    assert "New run id:" in body
    assert service.decision(old_id) == "retry"
    assert service.patch_log_entry(old_id) is None
    with psycopg.connect(clean_db.database_url) as conn:
        rows = conn.execute(
            "SELECT id, status, reason FROM agent_runs WHERE id <> %s", (old_id,)
        ).fetchall()
    assert len(rows) == 1
    new_id = UUID(str(rows[0][0]))
    assert new_id != old_id
    assert rows[0][1] == "running"
    assert str(old_id) in str(rows[0][2])
    # The old candidate is decided; the new run has no artifact and cannot be replayed.
    old = service.get(old_id)
    assert old is not None
    assert old.state == "decided"
    assert service.get(new_id) is None


def test_csrf_is_required_before_any_decision(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)
    form = form_for(app, artifact)
    form.pop("csrf_token")
    status, _, body = call(app, "POST", f"/run/{run_id}/decision", form=form)
    assert status == "403 Forbidden"
    assert "invalid CSRF token" in body
    assert service.decision(run_id) is None
    form["csrf_token"] = "wrong"
    status, _, _ = call(app, "POST", f"/run/{run_id}/decision", form=form)
    assert status == "403 Forbidden"
    assert count(clean_db.database_url, "agent_approvals") == 0


def test_strict_csp_loopback_only_and_local_assets(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    seed(service)
    app = ReviewApp(service)
    status, headers, body = call(app, "GET", "/")
    assert status == "200 OK"
    csp = headers["Content-Security-Policy"]
    assert "default-src 'none'" in csp
    assert "script-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp
    assert "https://" not in body
    assert "includeIndicatorStyles&quot;:false" in body
    assert "/static/htmx.min.js" in body
    status, headers, script = call(app, "GET", "/static/htmx.min.js")
    assert status == "200 OK"
    assert headers["Content-Type"].startswith("text/javascript")
    assert "htmx" in script.lower()
    status, headers, css = call(app, "GET", "/static/review.css")
    assert status == "200 OK"
    assert headers["Content-Type"].startswith("text/css")
    assert "pre.patch" in css
    status, _, body = call(app, "GET", "/", remote="10.0.0.1")
    assert status == "403 Forbidden"
    assert "loopback clients only" in body


def test_direct_detail_link_is_a_full_page_but_htmx_gets_a_fragment(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, _ = seed(service)
    app = ReviewApp(service)
    status, headers, body = call(app, "GET", f"/run/{run_id}")
    assert status == "200 OK"
    assert "<!doctype html>" in body
    assert "<title>Agent review</title>" in body
    assert "Content-Security-Policy" in headers
    assert f"run {run_id}" in body
    status, _, fragment = call(
        app, "GET", f"/run/{run_id}", headers={"HX-Request": "true"}
    )
    assert status == "200 OK"
    assert "<!doctype html>" not in fragment
    assert "<title>" not in fragment
    assert f"run {run_id}" in fragment


def test_untrusted_instruction_patch_transcript_tool_output_is_escaped(clean_db: Any) -> None:
    payload = '<script>alert(1)</script><img src=x onerror=alert(2)>'
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(
        service,
        patch_text="+" + payload + "\n",
        report=report_payload(
            task=payload,
            instruction=payload,
            transcript=payload,
            tool_output=payload,
            harness_report=payload,
            refusals=[payload],
        ),
    )
    app = ReviewApp(service)
    for path in ("/", f"/run/{run_id}"):
        status, _, body = call(app, "GET", path)
        assert status == "200 OK"
        assert "<script>alert(1)</script>" not in body
        assert "<img src=x onerror=alert(2)>" not in body
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body
        assert "&lt;img src=x onerror=alert(2)&gt;" in body


def test_large_patch_is_truncated_with_byte_and_line_counts(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service, patch_text="A" * 70_000)
    app = ReviewApp(service)
    status, _, body = call(app, "GET", f"/run/{run_id}")
    assert status == "200 OK"
    assert "70000 bytes" in body
    assert "truncated:" in body
    assert len(body) < 200_000


def test_decision_form_contains_hash_bindings_and_csrf(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, artifact = seed(service)
    app = ReviewApp(service)
    status, _, body = call(app, "GET", f"/run/{run_id}")
    assert status == "200 OK"
    assert f'action="/run/{run_id}/decision"' in body
    assert f'hx-post="/run/{run_id}/decision"' in body
    assert f'value="{artifact.patch_sha256}"' in body
    assert f'value="{artifact.report_sha256}"' in body
    assert f'value="{artifact.gate_sha256}"' in body
    assert f'value="{app.csrf_token}"' in body


def test_missing_artifact_is_404(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    app = ReviewApp(service)
    status, _, _ = call(app, "GET", "/run/00000000-0000-0000-0000-000000000001")
    assert status == "404 Not Found"
    with pytest.raises(ArtifactNotFound):
        service.decide(
            "00000000-0000-0000-0000-000000000001",
            decision="approved",
            reviewer="reviewer",
            patch_sha256="0" * 64,
            report_sha256="0" * 64,
            gate_sha256="0" * 64,
        )

def test_handover_publishes_waiting_candidate_without_a_job(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id = service.create_run(task_id="task-1", provider="fake", model="free-model")
    handover = Handover(
        run_id=str(run_id),
        task="task-1",
        target="target-1",
        model="free-model",
        outcome="budget_exhausted",
        taxonomy="mechanical",
        patch_text="--- a/file.py\n+++ b/file.py\n-old\n+new\n",
        gate={"passed": True, "category": "none"},
        instruction="make the change",
        transcript="assistant transcript",
        tool_output="tool output",
        turns=({"turn": 0, "prompt_tokens": 10, "completion_tokens": 2, "latency_ms": 5},),
        refusals=(),
        forced_terminal=True,
        wrapup_reason="budget:tokens",
        finished_open_difference=False,
        harness_report="harness report",
        candidate_incomplete=True,
    )
    artifact = handover.publish(service)
    assert artifact.state == "waiting"
    assert artifact.candidate_incomplete is True
    assert artifact.report["candidate_incomplete"] is True
    assert artifact.report["forced_terminal"] is True
    assert count(clean_db.database_url, "jobs") == 0
    with psycopg.connect(clean_db.database_url, row_factory=dict_row) as conn:
        assert reconcile(conn, settings=clean_db) == {
            "dead_steps": 0,
            "missing_jobs": 0,
            "inconsistent": 0,
        }
    still_waiting = service.get(run_id)
    assert still_waiting is not None
    assert still_waiting.state == "waiting"
    app = ReviewApp(service)
    status, _, body = call(app, "GET", f"/run/{run_id}")
    assert status == "200 OK"
    assert "INCOMPLETE CANDIDATE (D28)" in body
    assert "budget:tokens" in body


def test_handover_refuses_an_incomplete_candidate_without_a_patch(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id = service.create_run(task_id="task-1", provider="fake", model="free-model")
    handover = Handover(
        run_id=str(run_id),
        task="task-1",
        target="target-1",
        model="free-model",
        outcome="budget_exhausted",
        taxonomy="mechanical",
        patch_text="",
        gate={"passed": False, "category": "none"},
        instruction="make the change",
        transcript="",
        tool_output="",
        candidate_incomplete=True,
    )
    with pytest.raises(ValueError, match="must carry a patch"):
        handover.publish(service)
    assert service.get(run_id) is None


def test_finished_open_difference_is_shown_as_not_a_success(clean_db: Any) -> None:
    service = ReviewService(clean_db.database_url)
    run_id, _ = seed(service, report=report_payload(finished_open_difference=True))
    app = ReviewApp(service)
    status, _, body = call(app, "GET", f"/run/{run_id}")
    assert status == "200 OK"
    assert "FINISHED WITH AN OPEN DIFFERENCE" in body
    assert "this is not a success" in body
