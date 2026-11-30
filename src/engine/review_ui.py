"""Local review UI for agent candidates (HTMX, escaped, CSRF, strict CSP).

One page lists runs and swaps a single detail fragment. Every value from a run or
artifact is untrusted and is escaped; the only script is the vendored HTMX asset and
the only stylesheet is served by this app. The WSGI app is bound to loopback by the
``serve`` entry point and refuses non-loopback ``REMOTE_ADDR`` values as defence in
depth.
"""

from __future__ import annotations

import hmac
import json
import secrets
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs
from uuid import UUID

from .approvals import (
    AlreadyDecided,
    Artifact,
    ArtifactNotFound,
    ExpiredReview,
    InvalidDecision,
    ReviewService,
    StaleReview,
)

Environ = dict[str, Any]
Headers = list[tuple[str, str]]
StartResponse = Callable[[str, Headers], Any]

MAX_BODY = 1_000_000
PREVIEW_BYTES = 64_000
CSP = (
    "default-src 'none'; object-src 'none'; script-src 'self'; "
    "style-src 'self'; img-src 'self' data:; connect-src 'self'; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
)
HTMX_CONFIG = json.dumps(
    {
        # htmx otherwise injects an inline <style> for its indicator; that would
        # violate the strict CSP, so disable it and keep all styling in review.css.
        "includeIndicatorStyles": False,
        "responseHandling": [
            {"code": "204", "swap": False},
            {"code": "[23]..", "swap": True},
            {"code": "409", "swap": True},
            {"code": "[45]..", "swap": False, "error": True},
        ],
    },
    separators=(",", ":"),
)


def h(value: Any) -> str:
    """Escape text and attribute values. Never pass raw run data around this."""
    return escape(str(value), quote=True)


def _truncate(text: str, limit: int = PREVIEW_BYTES) -> str:
    raw = text.encode("utf-8", errors="replace")
    if len(raw) <= limit:
        return text
    kept = raw[:limit].decode("utf-8", errors="ignore")
    return kept + f"\n...[truncated: {len(raw)} bytes, {text.count(chr(10)) + 1} lines]"


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False)


def _now() -> datetime:
    return datetime.now(UTC)


def _age(created: datetime) -> str:
    seconds = max(0, int((_now() - created).total_seconds()))
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def _flag(artifact: Artifact) -> str:
    parts = []
    if artifact.candidate_incomplete:
        parts.append(
            '<p class="danger" role="alert"><strong>INCOMPLETE CANDIDATE (D28).</strong> '
            "The run hit its cap with a candidate; this is a hand-over, not an accepted "
            "run. Approving records a human decision, not a model success.</p>"
        )
    if bool(artifact.report.get("finished_open_difference")):
        parts.append(
            '<p class="danger" role="alert"><strong>FINISHED WITH AN OPEN DIFFERENCE.</strong> '
            "The model submitted, but a difference was still open; this is not a success.</p>"
        )
    return "".join(parts) or '<span class="ok">complete candidate</span>'


class ReviewApp:
    def __init__(
        self,
        service: ReviewService,
        *,
        csrf_token: str | None = None,
        static_dir: Path | None = None,
    ) -> None:
        self.service = service
        self.csrf_token = csrf_token or secrets.token_urlsafe(32)
        self.static_dir = static_dir or Path(__file__).with_name("static")

    def __call__(self, environ: Environ, start_response: StartResponse) -> Iterable[bytes]:
        try:
            remote = str(environ.get("REMOTE_ADDR") or "")
            if remote not in {"127.0.0.1", "::1", "localhost"}:
                return self._respond(
                    start_response, "403 Forbidden", "loopback clients only", "text/plain"
                )
            method = str(environ.get("REQUEST_METHOD") or "GET").upper()
            path = str(environ.get("PATH_INFO") or "/")
            if method == "GET" and path.startswith("/static/"):
                return self._static(path, start_response)
            # A waiting review has no job for the worker reconciler. The review
            # surface applies its one legitimate transition before rendering or
            # deciding, so an eight-day-old candidate cannot still be approved.
            self.service.reconcile()
            if method == "GET" and path == "/":
                return self._respond(start_response, "200 OK", self._page(), "text/html")
            if method == "GET" and path.startswith("/run/") and path.endswith("/patch.diff"):
                return self._export_patch(path, start_response)
            if method == "GET" and path.startswith("/run/"):
                return self._run_fragment(path, environ, start_response)
            if method == "POST" and path.startswith("/run/"):
                return self._decision(path, environ, start_response)
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        except Exception:
            return self._respond(
                start_response,
                "500 Internal Server Error",
                "the review request failed",
                "text/plain",
            )

    def _headers(self, content_type: str) -> Headers:
        return [
            ("Content-Type", content_type + "; charset=utf-8"),
            ("Content-Security-Policy", CSP),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "no-referrer"),
            ("Cache-Control", "no-store"),
        ]

    def _respond(
        self,
        start_response: StartResponse,
        status: str,
        body: str,
        content_type: str,
    ) -> Iterable[bytes]:
        raw = body.encode("utf-8")
        headers = self._headers(content_type)
        headers.append(("Content-Length", str(len(raw))))
        start_response(status, headers)
        return [raw]

    def _static(self, path: str, start_response: StartResponse) -> Iterable[bytes]:
        allowed = {
            "/static/htmx.min.js": ("htmx.min.js", "text/javascript"),
            "/static/review.css": ("review.css", "text/css"),
        }
        item = allowed.get(path)
        if item is None:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        file_name, content_type = item
        target = (self.static_dir / file_name).resolve()
        if self.static_dir.resolve() not in target.parents:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        try:
            body = target.read_text(encoding="utf-8")
        except OSError:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        return self._respond(start_response, "200 OK", body, content_type)

    def _page(self, error: str = "", selected: Artifact | None = None) -> str:
        artifacts = self.service.list()
        rows = "".join(self._row(artifact) for artifact in artifacts)
        if not rows:
            rows = '<tr><td colspan="10">No candidates are waiting.</td></tr>'
        first = selected if selected is not None else (artifacts[0] if artifacts else None)
        detail = self._detail(first) if first is not None else self._empty_detail()
        error_html = f'<p class="danger" role="alert">{h(error)}</p>' if error else ""
        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="htmx-config" content="{h(HTMX_CONFIG)}">
<title>Agent review</title>
<link rel="stylesheet" href="/static/review.css">
<script src="/static/htmx.min.js" defer></script>
</head><body><header><h1>Agent review</h1>
<p>Local candidate hand-over. Untrusted content is escaped; a decision is bound to
the patch, report and gate hashes shown with it. Approval appends the patch to the
review log; it does not modify a checkout. An approved candidate can be downloaded
as a unified diff and applied with <code>git apply</code>.</p></header>
<main><section id="runs"><h2>Runs</h2>{error_html}
<table><thead><tr><th>task</th><th>target</th><th>model</th><th>outcome</th>
<th>class</th><th>tokens</th><th>wall s</th><th>wrap-up</th><th>decision</th>
<th>waiting</th></tr></thead><tbody>{rows}</tbody></table></section>
<section id="detail">{detail}</section></main></body></html>"""

    def _row(self, artifact: Artifact) -> str:
        report = artifact.report
        decision = self.service.decision(artifact.run_id) or artifact.state
        task = h(report.get("task", artifact.run_id))
        target = h(report.get("target", "-"))
        model = h(report.get("model", "-"))
        outcome = h(report.get("outcome", "-"))
        taxonomy = h(report.get("taxonomy", "-"))
        tokens = h(report.get("tokens", "-"))
        wall = h(report.get("wall_clock_s", "-"))
        wrap = h(report.get("wrapup_reason", "-"))
        decision_html = h(decision)
        age = h(_age(artifact.created_at))
        run_id = h(artifact.run_id)
        return (
            "<tr>"
            f'<td><a href="/run/{run_id}" hx-get="/run/{run_id}" hx-target="#detail" '
            f'hx-push-url="true">{task}</a></td>'
            f"<td>{target}</td><td>{model}</td><td>{outcome}</td><td>{taxonomy}</td>"
            f'<td class="num">{tokens}</td><td class="num">{wall}</td>'
            f"<td>{wrap}</td><td>{decision_html}</td>"
            f'<td class="num">{age}</td></tr>'
        )

    def _run_fragment(
        self, path: str, environ: Environ, start_response: StartResponse
    ) -> Iterable[bytes]:
        try:
            run_id = UUID(path[len("/run/"):].strip("/"))
        except ValueError:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        artifact = self.service.get(run_id)
        if artifact is None:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        # HTMX swaps only the detail fragment; a direct link gets the full page so
        # it keeps the header, stylesheet and CSP instead of rendering bare HTML.
        if environ.get("HTTP_HX_REQUEST") == "true":
            return self._respond(start_response, "200 OK", self._detail(artifact), "text/html")
        return self._respond(
            start_response, "200 OK", self._page(selected=artifact), "text/html"
        )

    def _export_patch(
        self, path: str, start_response: StartResponse
    ) -> Iterable[bytes]:
        """Download the approved patch exactly as sealed, never transformed.

        The review UI only records the decision; the export is the hand-off that
        lets a human apply the change in their own checkout. A rejected or still
        waiting candidate has nothing to export.
        """
        suffix = "/patch.diff"
        run_part = path[len("/run/") : -len(suffix)].strip("/")
        try:
            run_id = UUID(run_part)
        except ValueError:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        if self.service.decision(run_id) != "approved":
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        artifact = self.service.get(run_id)
        if artifact is None:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        raw = artifact.patch_text.encode("utf-8")
        headers = self._headers("text/plain")
        headers.append(
            ("Content-Disposition", f'attachment; filename="approved-{run_id}.diff"')
        )
        headers.append(("Content-Length", str(len(raw))))
        start_response("200 OK", headers)
        return [raw]

    def _decision(
        self, path: str, environ: Environ, start_response: StartResponse
    ) -> Iterable[bytes]:
        parts = path.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "run" or parts[2] != "decision":
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        try:
            run_id = UUID(parts[1])
        except ValueError:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        length = int(environ.get("CONTENT_LENGTH") or "0")
        if length > MAX_BODY:
            return self._respond(
                start_response, "413 Payload Too Large", "form too large", "text/plain"
            )
        raw = environ["wsgi.input"].read(length)
        form = parse_qs(raw.decode("utf-8", errors="replace"), keep_blank_values=True)
        token = form.get("csrf_token", [""])[0]
        if not hmac.compare_digest(token, self.csrf_token):
            return self._respond(
                start_response, "403 Forbidden", "invalid CSRF token", "text/plain"
            )
        artifact = self.service.get(run_id)
        if artifact is None:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        try:
            result = self.service.decide(
                run_id,
                decision=form.get("decision", [""])[0],
                reviewer=form.get("reviewer", [""])[0],
                reason=form.get("reason", [""])[0],
                patch_sha256=form.get("patch_sha256", [""])[0],
                report_sha256=form.get("report_sha256", [""])[0],
                gate_sha256=form.get("gate_sha256", [""])[0],
            )
        except StaleReview as exc:
            return self._respond(
                start_response, "409 Conflict",
                self._detail(artifact, error=str(exc), refused="stale"), "text/html",
            )
        except (AlreadyDecided, ExpiredReview) as exc:
            return self._respond(
                start_response, "409 Conflict",
                self._detail(artifact, error=str(exc), refused="decided"), "text/html",
            )
        except InvalidDecision as exc:
            return self._respond(
                start_response, "400 Bad Request",
                self._detail(artifact, error=str(exc), refused="invalid"), "text/html",
            )
        except ArtifactNotFound:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        fresh = self.service.get(run_id)
        if fresh is None:
            return self._respond(start_response, "404 Not Found", "not found", "text/plain")
        message = f"Decision recorded: {result.decision}."
        if result.patch_appended:
            message += " Candidate appended to the review patch log (CAS on run id)."
        if result.retry_run_id is not None:
            message += f" New run id: {result.retry_run_id} (the old run was not replayed)."
        return self._respond(
            start_response, "200 OK", self._detail(fresh, message=message), "text/html"
        )

    def _empty_detail(self) -> str:
        return "<h2>Detail</h2><p>No candidate is waiting.</p>"

    def _detail(
        self, artifact: Artifact, *, message: str = "", error: str = "", refused: str = ""
    ) -> str:
        report = artifact.report
        decision = self.service.decision(artifact.run_id)
        turns = report.get("turns")
        turn_parts = []
        if isinstance(turns, list):
            for turn in turns:
                if not isinstance(turn, dict):
                    continue
                number = h(turn.get("turn", "-"))
                prompt = h(turn.get("prompt_tokens", "-"))
                completion = h(turn.get("completion_tokens", "-"))
                latency = h(turn.get("latency_ms", "-"))
                turn_parts.append(f"<tr><td>{number}</td><td>{prompt}</td><td>{completion}</td><td>{latency}</td></tr>")
        turn_rows = "".join(turn_parts) or '<tr><td colspan="4">no turn data</td></tr>'
        turns_html = (
            "<table><thead><tr><th>turn</th><th>prompt</th><th>completion</th>"
            "<th>latency ms</th></tr></thead><tbody>" + turn_rows + "</tbody></table>"
        )
        if message:
            banner = f'<p class="ok" role="status">{h(message)}</p>'
        elif error:
            banner = f'<p class="danger" role="alert" data-refused="{h(refused)}">{h(error)}</p>'
        else:
            banner = ""
        if artifact.state == "waiting" and decision is None:
            form = (
                f'<form method="post" action="/run/{h(artifact.run_id)}/decision" '
                f'hx-post="/run/{h(artifact.run_id)}/decision" hx-target="#detail">'
                f'<input type="hidden" name="csrf_token" value="{h(self.csrf_token)}">'
                f'<input type="hidden" name="patch_sha256" value="{h(artifact.patch_sha256)}">'
                f'<input type="hidden" name="report_sha256" value="{h(artifact.report_sha256)}">'
                f'<input type="hidden" name="gate_sha256" value="{h(artifact.gate_sha256)}">'
                '<label>Reviewer <input name="reviewer" required maxlength="200"></label>'
                '<label>Reason (required for reject and retry) '
                '<textarea name="reason" rows="3" maxlength="2000"></textarea></label>'
                '<div class="actions"><button name="decision" value="approved">Approve</button>'
                '<button name="decision" value="rejected" class="warn">Reject</button>'
                '<button name="decision" value="retry" class="warn">Retry (new run)</button></div>'
                "</form>"
            )
        else:
            form = f'<p>Decision: <strong>{h(decision or artifact.state)}</strong></p>'
        if decision == "approved":
            form += (
                f'<p><a href="/run/{h(artifact.run_id)}/patch.diff" download>'
                "Download approved patch (.diff)</a> — the decision is in the review log; "
                "this file is the change to apply in your checkout with <code>git apply</code>.</p>"
            )
        refusals = report.get("refusals")
        refusals_html = _json(refusals) if refusals is not None else "[]"
        harness = report.get("harness_report", report.get("report", ""))
        transcript = report.get("transcript", "")
        tool_output = report.get("tool_output", "")
        instruction = report.get("instruction", report.get("task_instruction", ""))
        gate_category = report.get("gate_category", artifact.gate.get("category", "-"))
        patch_bytes = len(artifact.patch_text.encode("utf-8"))
        patch_lines = artifact.patch_text.count("\n") + 1
        task = h(report.get("task", "-"))
        target = h(report.get("target", "-"))
        model = h(report.get("model", "-"))
        outcome = h(report.get("outcome", "-"))
        taxonomy = h(report.get("taxonomy", "-"))
        forced = h(report.get("forced_terminal", "-"))
        wrapup = h(report.get("wrapup_reason", "-"))
        open_diff = h(report.get("finished_open_difference", "-"))
        gate = h(gate_category)
        gate_passed = h(artifact.gate.get("passed", "-"))
        run_id = h(artifact.run_id)
        state = h(artifact.state)
        age = h(_age(artifact.created_at))
        patch_sha_short = h(artifact.patch_sha256[:16])
        report_sha_short = h(artifact.report_sha256[:16])
        gate_sha_short = h(artifact.gate_sha256[:16])
        return f"""<h2>Detail</h2>
<p class="muted">run {run_id} · state {state} · waiting {age}</p>
{banner}
{_flag(artifact)}
<dl class="facts">
<dt>task</dt><dd>{task}</dd>
<dt>target</dt><dd>{target}</dd>
<dt>model</dt><dd>{model}</dd>
<dt>outcome</dt><dd>{outcome}</dd>
<dt>taxonomy</dt><dd>{taxonomy}</dd>
<dt>forced_terminal</dt><dd>{forced}</dd>
<dt>wrapup_reason</dt><dd>{wrapup}</dd>
<dt>finished_open_difference</dt><dd>{open_diff}</dd>
<dt>hidden gate</dt><dd>{gate} (passed: {gate_passed})</dd>
</dl>
<h3>Task instruction</h3>
<pre>{h(_truncate(str(instruction)))}</pre>
<h3>Candidate patch</h3>
<p class="muted">{patch_bytes} bytes · {patch_lines} lines · sha256 {h(artifact.patch_sha256)}</p>
<pre class="patch">{h(_truncate(artifact.patch_text))}</pre>
<h3>Harness report</h3>
<pre>{h(_truncate(str(harness)))}</pre>
<h3>Guardrail refusals</h3>
<pre>{h(_truncate(refusals_html))}</pre>
<h3>Transcript</h3>
<pre>{h(_truncate(str(transcript)))}</pre>
<h3>Tool output</h3>
<pre>{h(_truncate(str(tool_output)))}</pre>
<h3>Turn timeline</h3>
{turns_html}
<h3>Decision</h3>
{form}
<p class="muted">Hashes bind this decision: patch {patch_sha_short}, report
{report_sha_short}, gate {gate_sha_short}.</p>"""


def serve(service: ReviewService, *, host: str = "127.0.0.1", port: int = 8765) -> None:
    """Run the local review UI. Refuses a non-loopback bind address."""
    if host not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("the review UI only binds to loopback")
    from wsgiref.simple_server import make_server

    app = ReviewApp(service)
    with make_server(host, port, app) as server:
        server.serve_forever()