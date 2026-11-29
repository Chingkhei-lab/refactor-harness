"""The full reference gate in CI, without a model or a workflow-scope token.

The faster arrangement is the three-job matrix in
`docs/results/ci-references-workflow.patch`. Until a token with `workflow` scope can
publish that file, the existing CI `pytest` step is the only remote runner that can
execute the check. This test is skipped outside CI so a developer's normal test run
stays short; CI sets `CI=true` and runs every task's good and wrong reference through
the real toolbox, guardrails, gate and target suite.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "harness" / "targets"
ORACLE = ROOT / ".harness" / "oracle"


@pytest.mark.skipif(
    os.environ.get("CI") not in {"1", "true"},
    reason="the reference suites are slow; run this in CI or invoke the script directly",
)
def test_every_task_reference_is_verified_without_a_model() -> None:
    # .harness is ignored, but the pinned trees are committed under harness/targets
    # so a clean checkout can run the same check. The evaluator uses the .harness
    # paths; only the CI test needs to seed them.
    for name in ("mccabe", "pycodestyle"):
        destination = ORACLE / name
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(FIXTURES / name, destination)

    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "agent_references.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=7200,
    )
    assert completed.returncode == 0, (
        "reference check failed:\n" + completed.stdout[-8000:] + completed.stderr[-8000:]
    )
