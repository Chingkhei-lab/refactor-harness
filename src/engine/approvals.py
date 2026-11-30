"""Durable approvals for agent candidates (design: docs/design-agent-approvals.md).

A run ends in a "waiting" review row with no job. The row carries every hash the
reviewer saw. A decision compares those hashes with the current row in one
transaction; an approved decision appends the candidate to the review patch log by
CAS on the run id, a rejected decision records the reason, and a retry creates a new
run id and never replays the old one.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

WAITING = "waiting"
DECIDED = "decided"
EXPIRED = "expired"
DECISIONS = ("approved", "rejected", "retry")
WAITING_DAYS = 7


class ReviewError(Exception):
    """A review operation the caller can report, not a crash."""


class ArtifactNotFound(ReviewError):
    pass


class StaleReview(ReviewError):
    """The row changed after the form was rendered. Nothing was applied."""

    def __init__(self, field: str, expected: str, observed: str) -> None:
        super().__init__(
            f"stale approval: {field} changed (form {expected[:12]}, now {observed[:12]})"
        )
        self.field = field
        self.expected = expected
        self.observed = observed


class AlreadyDecided(ReviewError):
    def __init__(self, decision: str) -> None:
        super().__init__(f"this run already has a decision: {decision}")
        self.decision = decision


class ExpiredReview(ReviewError):
    pass


class InvalidDecision(ReviewError):
    pass


class AlreadyPublished(ReviewError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


@dataclass(frozen=True)
class Artifact:
    run_id: UUID
    patch_text: str
    patch_sha256: str
    report: dict[str, Any]
    report_sha256: str
    gate: dict[str, Any]
    gate_sha256: str
    candidate_incomplete: bool
    state: str
    created_at: datetime
    decided_at: datetime | None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Artifact:
        report = row["report"]
        gate = row["gate"]
        return cls(
            run_id=UUID(str(row["run_id"])),
            patch_text=str(row["patch_text"]),
            patch_sha256=str(row["patch_sha256"]),
            report=dict(report) if isinstance(report, dict) else {},
            report_sha256=str(row["report_sha256"]),
            gate=dict(gate) if isinstance(gate, dict) else {},
            gate_sha256=str(row["gate_sha256"]),
            candidate_incomplete=bool(row["candidate_incomplete"]),
            state=str(row["state"]),
            created_at=row["created_at"],
            decided_at=row["decided_at"],
        )


@dataclass(frozen=True)
class Decision:
    run_id: UUID
    decision: str
    patch_appended: bool
    retry_run_id: UUID | None


@dataclass(frozen=True)
class PatchLogEntry:
    run_id: UUID
    patch_sha256: str
    run_ref: str
    applied_at: datetime


_ARTIFACT_COLUMNS = """
    run_id, patch_text, patch_sha256, report, report_sha256, gate, gate_sha256,
    candidate_incomplete, state, created_at, decided_at
"""

_SELECT_ARTIFACT = f"SELECT {_ARTIFACT_COLUMNS} FROM agent_approval_artifacts "

_INSERT_ARTIFACT = f"""
INSERT INTO agent_approval_artifacts (
    run_id, patch_text, patch_sha256, report, report_sha256,
    gate, gate_sha256, candidate_incomplete, created_at
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s::timestamptz, now()))
RETURNING {_ARTIFACT_COLUMNS}
"""


class ReviewService:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    def _connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(self._url, row_factory=dict_row)

    def create_run(
        self,
        *,
        task_id: str,
        provider: str,
        model: str,
        system_prompt_version: str = "review-fixture",
        system_prompt_sha256: str = "0" * 64,
        budget: dict[str, Any] | None = None,
        run_id: UUID | None = None,
    ) -> UUID:
        """Insert the run row a review artifact belongs to (tests and runner)."""
        new_id = run_id or uuid4()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_runs (
                    id, task_id, provider, model, system_prompt_version,
                    system_prompt_sha256, temperature, budget, status
                ) VALUES (%s, %s, %s, %s, %s, %s, 0, %s, 'running')
                """,
                (
                    new_id,
                    task_id,
                    provider,
                    model,
                    system_prompt_version,
                    system_prompt_sha256,
                    Jsonb(budget or {}),
                ),
            )
        return new_id

    def publish(
        self,
        run_id: UUID | str,
        *,
        patch_text: str,
        report: dict[str, Any],
        gate: dict[str, Any],
        candidate_incomplete: bool = False,
        created_at: datetime | None = None,
    ) -> Artifact:
        """Seal a candidate for review. Hashes are computed here, not trusted."""
        rid = UUID(str(run_id))
        report_hash = digest(report)
        gate_hash = digest(gate)
        patch_hash = sha256_text(patch_text)
        with self._connect() as conn:
            try:
                row = conn.execute(
                    _INSERT_ARTIFACT,
                    (
                        rid,
                        patch_text,
                        patch_hash,
                        Jsonb(report),
                        report_hash,
                        Jsonb(gate),
                        gate_hash,
                        candidate_incomplete,
                        created_at,
                    ),
                ).fetchone()
            except psycopg.errors.UniqueViolation as exc:
                raise AlreadyPublished(str(rid)) from exc
        if row is None:
            raise ReviewError("publish returned no row")
        return Artifact.from_row(row)

    def get(self, run_id: UUID | str) -> Artifact | None:
        with self._connect() as conn:
            row = conn.execute(
                _SELECT_ARTIFACT + "WHERE run_id = %s",
                (UUID(str(run_id)),),
            ).fetchone()
        return None if row is None else Artifact.from_row(row)

    def list(self) -> list[Artifact]:
        with self._connect() as conn:
            rows = conn.execute(
                _SELECT_ARTIFACT + "ORDER BY created_at DESC, run_id"
            ).fetchall()
        return [Artifact.from_row(row) for row in rows]

    def decision(self, run_id: UUID | str) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT decision FROM agent_approvals WHERE run_id = %s",
                (UUID(str(run_id)),),
            ).fetchone()
        return None if row is None else str(row["decision"])

    def patch_log_entry(self, run_id: UUID | str) -> PatchLogEntry | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT run_id, patch_sha256, run_ref, applied_at "
                "FROM agent_patch_log WHERE run_id = %s",
                (UUID(str(run_id)),),
            ).fetchone()
        if row is None:
            return None
        return PatchLogEntry(
            run_id=UUID(str(row["run_id"])),
            patch_sha256=str(row["patch_sha256"]),
            run_ref=str(row["run_ref"]),
            applied_at=row["applied_at"],
        )

    def decide(
        self,
        run_id: UUID | str,
        *,
        decision: str,
        reviewer: str,
        reason: str = "",
        patch_sha256: str,
        report_sha256: str,
        gate_sha256: str,
        now: datetime | None = None,
    ) -> Decision:
        if decision not in DECISIONS:
            raise InvalidDecision(f"decision must be one of {DECISIONS}")
        reviewer = reviewer.strip()
        reason = reason.strip()
        if not reviewer:
            raise InvalidDecision("reviewer is required")
        if decision != "approved" and len(reason) < 12:
            raise InvalidDecision("a reason is required for reject and retry")
        rid = UUID(str(run_id))
        clock = now or datetime.now(UTC)
        # Enforce expiry in the service, not only in the page. A direct POST or a
        # caller that never rendered the review page must not approve an overdue
        # candidate merely because no request happened to run reconcile first.
        with self._connect() as conn:
            conn.execute(
                "UPDATE agent_approval_artifacts SET state = %s, decided_at = %s "
                "WHERE run_id = %s AND state = %s AND created_at < %s",
                (EXPIRED, clock, rid, WAITING, clock - timedelta(days=WAITING_DAYS)),
            )
        with self._connect() as conn, conn.transaction():
            row = conn.execute(
                _SELECT_ARTIFACT + "WHERE run_id = %s FOR UPDATE",
                (rid,),
            ).fetchone()
            if row is None:
                raise ArtifactNotFound(str(rid))
            if row["state"] == EXPIRED:
                raise ExpiredReview("this review expired after seven days")
            existing = conn.execute(
                "SELECT decision FROM agent_approvals WHERE run_id = %s",
                (rid,),
            ).fetchone()
            if existing is not None or row["state"] == DECIDED:
                raise AlreadyDecided(
                    str(existing["decision"]) if existing is not None else "decided"
                )
            # Compare the form hash with a hash recomputed from the bytes in the
            # row, not only with the stored hash: a direct edit of patch_text or
            # JSON must not inherit the old seal.
            current_hashes = {
                "patch": sha256_text(str(row["patch_text"])),
                "report": digest(row["report"]),
                "gate": digest(row["gate"]),
            }
            stored_hashes = {
                "patch": str(row["patch_sha256"]),
                "report": str(row["report_sha256"]),
                "gate": str(row["gate_sha256"]),
            }
            for field, expected in (
                ("patch", patch_sha256),
                ("report", report_sha256),
                ("gate", gate_sha256),
            ):
                current = current_hashes[field]
                if expected != current or stored_hashes[field] != current:
                    raise StaleReview(field, expected, current)
            inserted = conn.execute(
                """
                INSERT INTO agent_approvals (
                    run_id, decision, reviewer, reason, patch_hash,
                    report_hash, gate_hash
                ) VALUES (%s, %s, %s, NULLIF(%s, ''), %s, %s, %s)
                RETURNING run_id
                """,
                (rid, decision, reviewer, reason, patch_sha256, report_sha256, gate_sha256),
            ).fetchone()
            if inserted is None:
                raise AlreadyDecided("decided")
            appended = False
            retry_id: UUID | None = None
            if decision == "approved":
                log_row = conn.execute(
                    "INSERT INTO agent_patch_log (run_id, patch_sha256, run_ref) "
                    "VALUES (%s, %s, %s) ON CONFLICT (run_id) DO NOTHING "
                    "RETURNING run_id",
                    (rid, patch_sha256, f"agent-run:{rid}"),
                ).fetchone()
                if log_row is None:
                    logged = conn.execute(
                        "SELECT patch_sha256 FROM agent_patch_log WHERE run_id = %s",
                        (rid,),
                    ).fetchone()
                    if logged is None or str(logged["patch_sha256"]) != patch_sha256:
                        raise ReviewError("patch log CAS produced a conflicting entry")
                else:
                    appended = True
            elif decision == "retry":
                retry_id = self._clone_run(conn, rid)
            conn.execute(
                "UPDATE agent_approval_artifacts SET state = %s, "
                "decided_at = COALESCE(%s::timestamptz, now()) "
                "WHERE run_id = %s",
                (DECIDED, now, rid),
            )
        return Decision(rid, decision, appended, retry_id)

    def _clone_run(self, conn: psycopg.Connection[dict[str, Any]], old: UUID) -> UUID:
        new_id = uuid4()
        row = conn.execute(
            """
            INSERT INTO agent_runs (
                id, task_id, provider, model, system_prompt_version,
                system_prompt_sha256, temperature, budget, status, outcome, reason
            )
            SELECT %s, task_id, provider, model, system_prompt_version,
                   system_prompt_sha256, temperature, budget, 'running', NULL,
                   'retry of ' || id::text
            FROM agent_runs WHERE id = %s
            RETURNING id
            """,
            (new_id, old),
        ).fetchone()
        if row is None:
            raise ArtifactNotFound(f"cannot retry missing run {old}")
        return new_id

    def expire_waiting(
        self, *, now: datetime | None = None, days: int = WAITING_DAYS
    ) -> int:
        """Record expiry, never delete. A waiting row has no job for a reconciler."""
        clock = now or datetime.now(UTC)
        cutoff = clock - timedelta(days=days)
        with self._connect() as conn:
            result = conn.execute(
                "UPDATE agent_approval_artifacts SET state = %s, decided_at = %s "
                "WHERE state = %s AND created_at < %s",
                (EXPIRED, clock, WAITING, cutoff),
            )
            return int(result.rowcount or 0)

    def reconcile(self, *, now: datetime | None = None) -> int:
        """Only expiry touches a waiting review; there is no job to reconcile.

        The normal job reconciler selects rows that hold a job. A waiting review
        has none, so it is invisible to that reconciler; this method exists to
        make the one legitimate waiting-state transition (seven-day expiry) explicit.
        """
        return self.expire_waiting(now=now)