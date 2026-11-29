#!/usr/bin/env python
"""Seed one clearly-labelled synthetic waiting candidate for the review UI demo.

This is not an evaluation run and makes no model call. It exists so a clean
checkout can see the review screen without wiring the evaluation runner. The
task id starts with ``DEMO`` and the report carries ``synthetic: true``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent.handover import Handover  # noqa: E402
from engine.approvals import ReviewService  # noqa: E402

PATCH = """--- a/demo.py
+++ b/demo.py
@@ -1,3 +1,3 @@
 def greet(name: str) -> str:
-    return "hello " + name
+    return f"hello {name}"
 """


def main() -> None:
    url = os.environ.get("DATABASE_URL", "postgresql://app:app@localhost:5433/app")
    service = ReviewService(url)
    run_id = service.create_run(task_id="DEMO-review-synthetic", provider="demo", model="demo")
    Handover(
        run_id=str(run_id),
        task="DEMO-review-synthetic",
        target="demo.py",
        model="demo (synthetic)",
        outcome="finished",
        taxonomy="mechanical",
        patch_text=PATCH,
        gate={"passed": True, "category": "pass"},
        instruction=(
            "Replace the string concatenation with an f-string. "
            "This is a demo instruction."
        ),
        transcript="synthetic demo transcript; not model output",
        tool_output="synthetic demo tool output",
        turns=(
            {"turn": 0, "prompt_tokens": 1200, "completion_tokens": 40, "latency_ms": 900},
            {"turn": 1, "prompt_tokens": 1800, "completion_tokens": 55, "latency_ms": 1100},
        ),
        harness_report="synthetic demo: 34 identical, 0 different",
        candidate_incomplete=False,
    ).publish(service)
    print(f"seeded synthetic waiting review: {run_id}")
    print("open http://127.0.0.1:8765/")


if __name__ == "__main__":
    main()