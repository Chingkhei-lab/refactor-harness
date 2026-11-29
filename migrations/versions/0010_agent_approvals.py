"""Agent approvals: durable candidate hand-over and one decision per run."""

from __future__ import annotations

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | None = None
depends_on: str | None = None

_UPGRADE_SQL = """
CREATE TABLE agent_approval_artifacts (
    run_id UUID PRIMARY KEY REFERENCES agent_runs (id) ON DELETE CASCADE,
    -- the candidate diff is text, never HTML; the UI escapes it inside <pre>
    patch_text TEXT NOT NULL,
    patch_sha256 TEXT NOT NULL CHECK (patch_sha256 ~ '^[0-9a-f]{64}$'),
    -- the report is the harness/gate/transcript bundle the reviewer saw
    report JSONB NOT NULL,
    report_sha256 TEXT NOT NULL CHECK (report_sha256 ~ '^[0-9a-f]{64}$'),
    -- gate is its own object so a reviewer can see the category, not a bool
    gate JSONB NOT NULL,
    gate_sha256 TEXT NOT NULL CHECK (gate_sha256 ~ '^[0-9a-f]{64}$'),
    candidate_incomplete BOOLEAN NOT NULL DEFAULT FALSE,
    state TEXT NOT NULL DEFAULT 'waiting'
        CHECK (state IN ('waiting', 'decided', 'expired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ
);

CREATE INDEX agent_approval_artifacts_waiting_idx
    ON agent_approval_artifacts (created_at)
    WHERE state = 'waiting';

CREATE TABLE agent_approvals (
    -- the primary key IS the idempotency rule: one decision per run
    run_id UUID PRIMARY KEY REFERENCES agent_approval_artifacts (run_id) ON DELETE CASCADE,
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected', 'retry')),
    reviewer TEXT NOT NULL CHECK (length(btrim(reviewer)) > 0),
    reason TEXT,
    patch_hash TEXT NOT NULL CHECK (patch_hash ~ '^[0-9a-f]{64}$'),
    report_hash TEXT NOT NULL CHECK (report_hash ~ '^[0-9a-f]{64}$'),
    gate_hash TEXT NOT NULL CHECK (gate_hash ~ '^[0-9a-f]{64}$'),
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT agent_approvals_reason_required CHECK (
        decision = 'approved'
        OR (reason IS NOT NULL AND length(btrim(reason)) >= 12)
    )
);

CREATE TABLE agent_patch_log (
    -- one approval can append at most once; run_ref is the CAS key
    run_id UUID PRIMARY KEY REFERENCES agent_approvals (run_id) ON DELETE CASCADE,
    patch_sha256 TEXT NOT NULL CHECK (patch_sha256 ~ '^[0-9a-f]{64}$'),
    run_ref TEXT NOT NULL UNIQUE,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

_DOWNGRADE_SQL = """
DROP TABLE IF EXISTS agent_patch_log;
DROP TABLE IF EXISTS agent_approvals;
DROP TABLE IF EXISTS agent_approval_artifacts;
"""


def upgrade() -> None:
    op.execute(_UPGRADE_SQL)


def downgrade() -> None:
    op.execute(_DOWNGRADE_SQL)