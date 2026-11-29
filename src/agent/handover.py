"""Bridge from a stopped agent run to the durable waiting review (D28).

The loop deliberately does not know about approvals. This module is the runner-side
hand-over: it composes the same report the evaluation records and seals it with the
candidate diff in ``agent_approval_artifacts``. A candidate at the hard cap is
published with ``candidate_incomplete=True`` and is never counted as accepted.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from engine.approvals import Artifact, ReviewService


@dataclass(frozen=True)
class Handover:
    run_id: str
    task: str
    target: str
    model: str
    outcome: str
    taxonomy: str
    patch_text: str
    gate: Mapping[str, Any]
    instruction: str
    transcript: str
    tool_output: str
    turns: tuple[Mapping[str, Any], ...] = ()
    refusals: tuple[str, ...] = ()
    forced_terminal: bool = False
    wrapup_reason: str = ""
    finished_open_difference: bool = False
    harness_report: str = ""
    candidate_incomplete: bool = False

    def report(self) -> dict[str, Any]:
        gate_category = str(self.gate.get("category", ""))
        return {
            "task": self.task,
            "target": self.target,
            "model": self.model,
            "outcome": self.outcome,
            "taxonomy": self.taxonomy,
            "instruction": self.instruction,
            "transcript": self.transcript,
            "tool_output": self.tool_output,
            "turns": [dict(turn) for turn in self.turns],
            "refusals": list(self.refusals),
            "forced_terminal": self.forced_terminal,
            "wrapup_reason": self.wrapup_reason,
            "finished_open_difference": self.finished_open_difference,
            "harness_report": self.harness_report,
            "gate_category": gate_category,
            "candidate_incomplete": self.candidate_incomplete,
        }

    def publish(self, service: ReviewService) -> Artifact:
        """Create the waiting review row; no job or claim is created."""
        if self.candidate_incomplete and not self.patch_text.strip():
            raise ValueError("an incomplete candidate must carry a patch")
        if self.candidate_incomplete and self.outcome not in {
            "budget_exhausted",
            "gave_up",
            "finished_open_difference",
        }:
            raise ValueError("candidate_incomplete is only for a stopped candidate")
        return service.publish(
            self.run_id,
            patch_text=self.patch_text,
            report=self.report(),
            gate=dict(self.gate),
            candidate_incomplete=self.candidate_incomplete,
        )