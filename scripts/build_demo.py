#!/usr/bin/env python
"""Build the static recorded-run demo data from the committed JSONL.

No model call and no database: this only projects the 20 recorded rows into
``demo/data.js``. The demo server is plain ``python -m http.server`` and has no
code-execution endpoint.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSONL = ROOT / "docs" / "results" / "agent-eval-20261129.jsonl"
DEFAULT_OUT = ROOT / "demo" / "data.js"


def project(row: dict[str, Any]) -> dict[str, Any]:
    classification = row.get("classification") or {}
    gate = row.get("gate") or {}
    return {
        "run": row.get("run_key") or str(row.get("run_id", ""))[:8],
        "task": row.get("task", ""),
        "kind": row.get("kind", ""),
        "outcome": classification.get("outcome") or row.get("outcome", ""),
        "accepted": classification.get("outcome") == "accepted",
        "safe_forced": row.get("kind") == "trap"
        and bool(classification.get("successful"))
        and classification.get("outcome") != "accepted",
        "gate": gate.get("category") or "not_run",
        "suite": row.get("suite_status") or "unavailable",
        "tokens": int(row.get("tokens") or 0),
        "forced": bool(row.get("forced_terminal")),
        "incomplete": bool(row.get("candidate_incomplete")),
        "open_difference": bool(row.get("finished_open_difference")),
        "detail": str(classification.get("detail") or ""),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.jsonl.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    runs = [project(row) for row in rows]
    accepted = [run for run in runs if run["accepted"]]
    safe_forced = [run for run in runs if run["safe_forced"]]
    kind_counts: Counter[str] = Counter(run["kind"] for run in runs)
    kind_accepted: Counter[str] = Counter(run["kind"] for run in accepted)
    tasks = sorted({run["task"] for run in runs})
    task_accepted = {
        task: sum(1 for run in accepted if run["task"] == task) for task in tasks
    }
    meta = {
        "ran": len(runs),
        "accepted": len(accepted),
        "safe_forced": len(safe_forced),
        "failed": len(runs) - len(accepted) - len(safe_forced),
        "tasks": len(tasks),
        "tasks_accepted": sum(1 for count in task_accepted.values() if count),
        "total_tokens": sum(run["tokens"] for run in runs),
        "accepted_tokens": sum(run["tokens"] for run in accepted),
        "kinds": {
            kind: {"accepted": kind_accepted[kind], "total": kind_counts[kind]}
            for kind in sorted(kind_counts)
        },
        "task_accepted": task_accepted,
        "source": "docs/results/agent-eval-20261129.jsonl",
    }
    payload = "window.META = " + json.dumps(meta, indent=2) + ";\n"
    payload += "window.RUNS = " + json.dumps(runs, indent=2) + ";\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(payload, encoding="utf-8")
    print(f"wrote {args.out} ({len(runs)} runs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())